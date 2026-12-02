import json
import queue
import socket
import threading
import tkinter as tk
from tkinter import scrolledtext
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt
from protocol import TYPE_ACK, TYPE_DATA, TYPE_NACK, pack_packet, unpack_packet

LISTEN_IP = "127.0.0.1"
LISTEN_PORT = 9999


class RUDPDashboard:

  def __init__(self, root):
    self.root = root
    self.root.title("RUDP-IoT Canlı Telemetri ve Protokol İzleme Paneli")
    self.root.geometry("1080x720")
    self.root.configure(bg="#F4F6F9")

    # Durum değişkenleri
    self.event_queue = queue.Queue()
    self.seen_sequences = set()
    self.stats = {"valid": 0, "corrupt": 0, "duplicate": 0}
    self.seq_history = []
    self.temp_history = []
    self.hum_history = []
    self.running = True

    self._build_ui()
    self._start_receiver_thread()
    self._poll_queue()

    self.root.protocol("WM_DELETE_WINDOW", self._on_close)

  def _build_ui(self):
    # Üst Başlık Çubuğu
    header = tk.Frame(self.root, bg="#1B365D", height=55)
    header.pack(fill=tk.X)

    tk.Label(
        header,
        text="RUDP-IoT  |  Canlı Telemetri ve Protokol İzleme Paneli",
        font=("Segoe UI", 14, "bold"),
        bg="#1B365D",
        fg="white",
    ).pack(side=tk.LEFT, padx=18, pady=12)

    tk.Button(
        header,
        text="Testi Sıfırla",
        font=("Segoe UI", 10, "bold"),
        bg="#C0392B",
        fg="white",
        activebackground="#A93226",
        activeforeground="white",
        relief=tk.FLAT,
        padx=14,
        pady=4,
        command=self._reset_stats,
    ).pack(side=tk.RIGHT, padx=18, pady=10)

    # Bilgi Kartları (KPI)
    kpi_frame = tk.Frame(self.root, bg="#F4F6F9")
    kpi_frame.pack(fill=tk.X, padx=15, pady=(12, 6))

    self.lbl_valid = self._create_kpi_card(
        kpi_frame, "Sağlam Paket (ACK)", "0", "#27AE60"
    )
    self.lbl_corrupt = self._create_kpi_card(
        kpi_frame, "Bozuk Paket (NACK / CRC)", "0", "#C0392B"
    )
    self.lbl_dup = self._create_kpi_card(
        kpi_frame, "Mükerrer (Tekrar)", "0", "#E67E22"
    )
    self.lbl_sensor = self._create_kpi_card(
        kpi_frame, "Son Sensör Verisi", "-- °C  |  -- %", "#2980B9"
    )

    # Canlı Grafikler Alanı
    chart_frame = tk.Frame(self.root, bg="#F4F6F9")
    chart_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=6)

    self.fig, (self.ax1, self.ax2) = plt.subplots(1, 2, figsize=(10.2, 3.6), dpi=95)
    self.fig.patch.set_facecolor("#F4F6F9")
    self.canvas = FigureCanvasTkAgg(self.fig, master=chart_frame)
    self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
    self._redraw_charts()

    # Alt Canlı Log Paneli
    log_frame = tk.LabelFrame(
        self.root,
        text="Canlı Paket Akış Günlüğü (Port 9999)",
        font=("Segoe UI", 10, "bold"),
        bg="#F4F6F9",
        fg="#1B365D",
    )
    log_frame.pack(fill=tk.BOTH, expand=False, padx=15, pady=(4, 12))

    self.log_box = scrolledtext.ScrolledText(
        log_frame,
        height=9,
        font=("Consolas", 9),
        bg="#1E1E1E",
        fg="#E0E0E0",
        insertbackground="white",
        state=tk.DISABLED,
    )
    self.log_box.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
    self._append_log(
        f"[*] Dashboard Alıcı {LISTEN_IP}:{LISTEN_PORT} portunda dinleniyor..."
    )

  def _create_kpi_card(self, parent, title, initial_val, accent_color):
    card = tk.Frame(
        parent, bg="white", highlightbackground="#D5D8DC", highlightthickness=1
    )
    card.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6)

    tk.Frame(card, bg=accent_color, height=4).pack(fill=tk.X)
    tk.Label(
        card, text=title, font=("Segoe UI", 9, "bold"), bg="white", fg="#5D6D7E"
    ).pack(pady=(8, 2))
    val_lbl = tk.Label(
        card,
        text=initial_val,
        font=("Segoe UI", 16, "bold"),
        bg="white",
        fg=accent_color,
    )
    val_lbl.pack(pady=(0, 10))
    return val_lbl

  def _start_receiver_thread(self):
    self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    self.sock.bind((LISTEN_IP, LISTEN_PORT))
    self.sock.settimeout(0.2)

    t = threading.Thread(target=self._receiver_loop, daemon=True)
    t.start()

  def _receiver_loop(self):
    while self.running:
      try:
        raw_data, addr = self.sock.recvfrom(4096)
      except (socket.timeout, ConnectionResetError, OSError):
        continue

      is_valid, pkt_type, seq_num, payload = unpack_packet(raw_data)

      if not is_valid:
        if seq_num is not None:
          nack = pack_packet(TYPE_NACK, seq_num, b"")
          self.sock.sendto(nack, addr)
        self.event_queue.put(("corrupt", seq_num, None))
      elif pkt_type == TYPE_DATA:
        ack = pack_packet(TYPE_ACK, seq_num, b"")
        self.sock.sendto(ack, addr)

        if seq_num in self.seen_sequences:
          self.event_queue.put(("duplicate", seq_num, None))
        else:
          self.seen_sequences.add(seq_num)
          try:
            sensor_data = json.loads(payload.decode("utf-8"))
          except Exception:
            sensor_data = {}
          self.event_queue.put(("valid", seq_num, sensor_data))

  def _poll_queue(self):
    updated = False
    while not self.event_queue.empty():
      evt_type, seq_num, data = self.event_queue.get()
      updated = True

      if evt_type == "valid":
        self.stats["valid"] += 1
        temp = data.get("temp", 0)
        hum = data.get("humidity", 0)
        self.seq_history.append(seq_num)
        self.temp_history.append(temp)
        self.hum_history.append(hum)
        self.lbl_sensor.config(text=f"{temp:.1f} °C  |  %{hum:.1f}")
        self._append_log(
            f"[+] Paket #{seq_num} SAĞLAM (ACK) -> Sıcaklık: {temp}°C, Nem: %{hum}"
        )

      elif evt_type == "corrupt":
        self.stats["corrupt"] += 1
        self._append_log(
            f"[!] Paket #{seq_num} BOZUK (CRC Hatası) -> NACK gönderildi!"
        )

      elif evt_type == "duplicate":
        self.stats["duplicate"] += 1
        self._append_log(
            f"[i] Paket #{seq_num} MÜKERRER (Tekrar) -> ACK yenilendi."
        )

    if updated:
      self.lbl_valid.config(text=str(self.stats["valid"]))
      self.lbl_corrupt.config(text=str(self.stats["corrupt"]))
      self.lbl_dup.config(text=str(self.stats["duplicate"]))
      self._redraw_charts()

    if self.running:
      self.root.after(150, self._poll_queue)

  def _redraw_charts(self):
    # Sol Grafik: Canlı Sensör Verisi
    self.ax1.clear()
    self.ax1.set_title("Canlı Sensör Telemetrisi", fontsize=10, fontweight="bold")
    self.ax1.set_xlabel("Paket Sıra No", fontsize=8)
    self.ax1.set_ylabel("Değer", fontsize=8)
    if self.seq_history:
      # Sıra numarasına göre sırala (sırasız gelen paketlerde zikzak olmasın)
      ordered = sorted(
          zip(self.seq_history, self.temp_history, self.hum_history),
          key=lambda x: x[0],
      )[-25:]
      seqs, temps, hums = zip(*ordered)
      self.ax1.plot(
          seqs, temps, marker="o", color="#C0392B", label="Sıcaklık (°C)"
      )
      self.ax1.plot(seqs, hums, marker="s", color="#2980B9", label="Nem (%)")
      self.ax1.legend(loc="upper right", fontsize=8)

    # Sağ Grafik: Paket Durumu Dağılımı
    self.ax2.clear()
    self.ax2.set_title("Paket Durumu Özeti", fontsize=10, fontweight="bold")
    labels = ["Sağlam\n(ACK)", "Bozuk\n(NACK)", "Mükerrer\n(Tekrar)"]
    values = [
        self.stats["valid"],
        self.stats["corrupt"],
        self.stats["duplicate"],
    ]
    bars = self.ax2.bar(labels, values, color=["#27AE60", "#C0392B", "#E67E22"], width=0.5)
    for bar in bars:
      h = bar.get_height()
      self.ax2.annotate(
          f"{int(h)}",
          xy=(bar.get_x() + bar.get_width() / 2, h),
          xytext=(0, 3),
          textcoords="offset points",
          ha="center",
          fontsize=9,
          fontweight="bold",
      )
    self.ax2.set_ylim(0, max(values + [5]) * 1.2)
    self.ax2.grid(axis="y", linestyle="--", alpha=0.4)

    self.fig.tight_layout(pad=1.5)
    self.canvas.draw_idle()

  def _append_log(self, msg):
    self.log_box.config(state=tk.NORMAL)
    self.log_box.insert(tk.END, msg + "\n")
    self.log_box.see(tk.END)
    self.log_box.config(state=tk.DISABLED)

  def _reset_stats(self):
    self.seen_sequences.clear()
    self.stats = {"valid": 0, "corrupt": 0, "duplicate": 0}
    self.seq_history.clear()
    self.temp_history.clear()
    self.hum_history.clear()
    self.lbl_valid.config(text="0")
    self.lbl_corrupt.config(text="0")
    self.lbl_dup.config(text="0")
    self.lbl_sensor.config(text="-- °C  |  -- %")
    self.log_box.config(state=tk.NORMAL)
    self.log_box.delete("1.0", tk.END)
    self.log_box.config(state=tk.DISABLED)
    self._append_log("[*] Panel sıfırlandı. Yeni test bekleniyor...")
    self._redraw_charts()

  def _on_close(self):
    self.running = False
    try:
      self.sock.close()
    except Exception:
      pass
    self.root.destroy()


if __name__ == "__main__":
  root = tk.Tk()
  app = RUDPDashboard(root)
  root.mainloop()