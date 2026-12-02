import csv
import matplotlib.pyplot as plt
import numpy as np

CSV_FILE = "benchmark_results.csv"


def load_data():
  data = {
      "Saf UDP": {"loss": [], "delivery": [], "time": [], "sent": []},
      "RUDP Stop-and-Wait": {
          "loss": [],
          "delivery": [],
          "time": [],
          "sent": [],
      },
      "RUDP Sliding Win": {"loss": [], "delivery": [], "time": [], "sent": []},
  }
  with open(CSV_FILE, mode="r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
      proto = row["protocol"]
      if proto in data:
        data[proto]["loss"].append(int(row["loss_pct"]))
        data[proto]["delivery"].append(float(row["delivery_pct"]))
        data[proto]["time"].append(float(row["time_sec"]))
        data[proto]["sent"].append(int(row["total_sent"]))
  return data


def plot_all():
  data = load_data()
  losses = data["Saf UDP"]["loss"]
  x = np.arange(len(losses))
  loss_labels = [f"%{l}" for l in losses]

  # Akademik renk paleti
  colors = {
      "Saf UDP": "#C0392B",  # Kırmızı
      "RUDP Stop-and-Wait": "#2980B9",  # Mavi
      "RUDP Sliding Win": "#27AE60",  # Yeşil
  }

  plt.rcParams["font.family"] = "DejaVu Serif"

  # ---------------------------------------------------------
  # GRAFİK 1: Paket Kaybına Göre Teslimat Oranı (%)
  # ---------------------------------------------------------
  fig, ax = plt.subplots(figsize=(8, 4.8), dpi=300)
  ax.plot(
      losses,
      data["Saf UDP"]["delivery"],
      marker="o",
      linewidth=2.2,
      color=colors["Saf UDP"],
      label="Saf UDP",
  )
  ax.plot(
      losses,
      data["RUDP Stop-and-Wait"]["delivery"],
      marker="s",
      linewidth=2.2,
      linestyle="--",
      color=colors["RUDP Stop-and-Wait"],
      label="RUDP (Stop-and-Wait)",
  )
  ax.plot(
      losses,
      data["RUDP Sliding Win"]["delivery"],
      marker="^",
      linewidth=2.2,
      color=colors["RUDP Sliding Win"],
      label="RUDP (Sliding Window, W=6)",
  )

  for lx, ly in zip(losses, data["Saf UDP"]["delivery"]):
    ax.annotate(
        f"%{ly:.0f}",
        (lx, ly),
        textcoords="offset points",
        xytext=(0, -14),
        ha="center",
        fontsize=9,
        color=colors["Saf UDP"],
        fontweight="bold",
    )

  ax.set_title(
      "Ağ Paket Kaybına Göre Teslimat Oranı Karşılaştırması",
      fontsize=12,
      fontweight="bold",
      pad=12,
  )
  ax.set_xlabel("Yapay Paket Kaybı Oranı (%)", fontsize=10, fontweight="bold")
  ax.set_ylabel("Başarılı Teslimat Oranı (%)", fontsize=10, fontweight="bold")
  ax.set_xticks(losses)
  ax.set_xticklabels(loss_labels)
  ax.set_ylim(55, 106)
  ax.grid(True, linestyle="--", alpha=0.45)
  ax.legend(loc="lower left", frameon=True)
  plt.tight_layout()
  plt.savefig("grafik1_teslimat_orani.png", dpi=300)
  plt.close()

  # ---------------------------------------------------------
  # GRAFİK 2: Toplam Tamamlanma Süresi (sn)
  # ---------------------------------------------------------
  fig, ax = plt.subplots(figsize=(8.5, 4.8), dpi=300)
  width = 0.26

  b1 = ax.bar(
      x - width,
      data["Saf UDP"]["time"],
      width,
      label="Saf UDP",
      color=colors["Saf UDP"],
  )
  b2 = ax.bar(
      x,
      data["RUDP Stop-and-Wait"]["time"],
      width,
      label="RUDP (Stop-and-Wait)",
      color=colors["RUDP Stop-and-Wait"],
  )
  b3 = ax.bar(
      x + width,
      data["RUDP Sliding Win"]["time"],
      width,
      label="RUDP (Sliding Window, W=6)",
      color=colors["RUDP Sliding Win"],
  )

  for bars in (b1, b2, b3):
    for bar in bars:
      h = bar.get_height()
      ax.annotate(
          f"{h:.2f}",
          xy=(bar.get_x() + bar.get_width() / 2, h),
          xytext=(0, 3),
          textcoords="offset points",
          ha="center",
          va="bottom",
          fontsize=8,
      )

  ax.set_title(
      "50 Paketlik Aktarım Süresi: Saf UDP vs. Stop-and-Wait vs. Sliding"
      " Window",
      fontsize=11.5,
      fontweight="bold",
      pad=12,
  )
  ax.set_xlabel("Yapay Paket Kaybı Oranı (%)", fontsize=10, fontweight="bold")
  ax.set_ylabel("Toplam Tamamlanma Süresi (sn)", fontsize=10, fontweight="bold")
  ax.set_xticks(x)
  ax.set_xticklabels(loss_labels)
  ax.set_ylim(0, max(data["RUDP Stop-and-Wait"]["time"]) * 1.15)
  ax.grid(axis="y", linestyle="--", alpha=0.45)
  ax.legend(loc="upper left", frameon=True)
  plt.tight_layout()
  plt.savefig("grafik2_aktarim_suresi.png", dpi=300)
  plt.close()

  # ---------------------------------------------------------
  # GRAFİK 3: Toplam Paket Gönderimi (Tekrarlar Dahil)
  # ---------------------------------------------------------
  fig, ax = plt.subplots(figsize=(8, 4.8), dpi=300)
  ax.plot(
      losses,
      data["Saf UDP"]["sent"],
      marker="o",
      linewidth=2.0,
      linestyle=":",
      color=colors["Saf UDP"],
      label="Saf UDP (Tekrarsız)",
  )
  ax.plot(
      losses,
      data["RUDP Stop-and-Wait"]["sent"],
      marker="s",
      linewidth=2.2,
      color=colors["RUDP Stop-and-Wait"],
      label="RUDP (Stop-and-Wait)",
  )
  ax.plot(
      losses,
      data["RUDP Sliding Win"]["sent"],
      marker="^",
      linewidth=2.2,
      color=colors["RUDP Sliding Win"],
      label="RUDP (Sliding Window, W=6)",
  )

  ax.set_title(
      "Güvenilirlik Maliyeti: Toplam Gönderilen Paket Sayısı (50 Veri Paketi"
      " İçin)",
      fontsize=11.5,
      fontweight="bold",
      pad=12,
  )
  ax.set_xlabel("Yapay Paket Kaybı Oranı (%)", fontsize=10, fontweight="bold")
  ax.set_ylabel("Toplam Gönderim (Tekrarlar Dahil)", fontsize=10, fontweight="bold")
  ax.set_xticks(losses)
  ax.set_xticklabels(loss_labels)
  ax.set_ylim(45, max(data["RUDP Stop-and-Wait"]["sent"]) + 10)
  ax.grid(True, linestyle="--", alpha=0.45)
  ax.legend(loc="upper left", frameon=True)
  plt.tight_layout()
  plt.savefig("grafik3_toplam_gonderim.png", dpi=300)
  plt.close()

  print("[✓] 3 grafik başarıyla oluşturuldu:")
  print("    - grafik1_teslimat_orani.png")
  print("    - grafik2_aktarim_suresi.png")
  print("    - grafik3_toplam_gonderim.png")


if __name__ == "__main__":
  plot_all()