import json
import random
import socket
import time
from protocol import TYPE_ACK, TYPE_DATA, TYPE_NACK, pack_packet, unpack_packet

TARGET_IP = "127.0.0.1"
TARGET_PORT = 8888  # network_sim.py portu (direkt test için 9999)

TOTAL_PACKETS = 20  # Gönderilecek toplam paket sayısı
WINDOW_SIZE = 4  # Aynı anda yolda olabilecek maksimum paket sayısı
TIMEOUT = 1.0  # Saniye
MAX_RETRIES = 5


def create_sensor_payload(seq_num):
  data = {
      "sensor_id": "S1",
      "seq": seq_num,
      "temp": round(random.uniform(20.0, 30.0), 2),
      "humidity": round(random.uniform(40.0, 60.0), 2),
  }
  return json.dumps(data).encode("utf-8")


def start_sliding_window_sender():
  sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  # Döngünün takılmaması için kısa soket zaman aşımı (non-blocking benzeri)
  sock.settimeout(0.05)

  base = 1  # Henüz onaylanmamış en eski paket
  next_seq = 1  # Sıradaki yeni paket

  # Penceredeki paketlerin durumu:
  # seq_num -> {"packet": bytes, "sent_time": float, "retries": int, "acked": bool, "failed": bool}
  window = {}

  start_time = time.time()
  total_sent = 0
  acked_count = 0
  failed_count = 0

  print(
      f"[*] Sliding Window (Selective Repeat) Başlatıldı | Pencere:"
      f" {WINDOW_SIZE} | Toplam: {TOTAL_PACKETS} paket\n"
  )

  while base <= TOTAL_PACKETS:
    # 1. Pencere müsaitse yeni paketleri gönder
    while next_seq < base + WINDOW_SIZE and next_seq <= TOTAL_PACKETS:
      payload = create_sensor_payload(next_seq)
      packet = pack_packet(TYPE_DATA, next_seq, payload)
      sock.sendto(packet, (TARGET_IP, TARGET_PORT))

      window[next_seq] = {
          "packet": packet,
          "sent_time": time.time(),
          "retries": 1,
          "acked": False,
          "failed": False,
      }
      total_sent += 1
      print(
          f"[>] Paket #{next_seq} gönderildi (Deneme 1) | Pencere:"
          f" [{base}..{min(base + WINDOW_SIZE - 1, TOTAL_PACKETS)}]"
      )
      next_seq += 1

    # 2. Gelen ACK / NACK yanıtlarını dinle
    try:
      resp_data, _ = sock.recvfrom(4096)
      is_valid, pkt_type, seq_num, _ = unpack_packet(resp_data)

      if is_valid and seq_num in window:
        entry = window[seq_num]

        if pkt_type == TYPE_ACK and not entry["acked"]:
          entry["acked"] = True
          acked_count += 1
          print(f"[✓] Paket #{seq_num} için ACK alındı!")

        elif pkt_type == TYPE_NACK and not entry["acked"]:
          if entry["retries"] < MAX_RETRIES:
            entry["retries"] += 1
            entry["sent_time"] = time.time()
            sock.sendto(entry["packet"], (TARGET_IP, TARGET_PORT))
            total_sent += 1
            print(
                f"[!] Paket #{seq_num} bozuk (NACK) -> Tekrar gönderiliyor"
                f" (Deneme {entry['retries']})..."
            )
          else:
            entry["failed"] = True
            failed_count += 1
            print(f"[X] Paket #{seq_num} {MAX_RETRIES} denemede iletilemedi.")

    except socket.timeout:
      pass
    except ConnectionResetError:
      pass

    # 3. Penceredeki paketlerin Timeout (zaman aşımı) kontrolünü yap
    now = time.time()
    for seq_num, entry in list(window.items()):
      if not entry["acked"] and not entry["failed"]:
        if now - entry["sent_time"] >= TIMEOUT:
          if entry["retries"] < MAX_RETRIES:
            entry["retries"] += 1
            entry["sent_time"] = now
            sock.sendto(entry["packet"], (TARGET_IP, TARGET_PORT))
            total_sent += 1
            print(
                f"[!] Paket #{seq_num} zaman aşımı (Timeout) -> Tekrar"
                f" gönderiliyor (Deneme {entry['retries']})..."
            )
          else:
            entry["failed"] = True
            failed_count += 1
            print(f"[X] Paket #{seq_num} {MAX_RETRIES} denemede iletilemedi.")

    # 4. En baştaki (base) paket onaylandıysa veya başarısız olduysa pencereyi kaydır
    while base in window and (
        window[base]["acked"] or window[base]["failed"]
    ):
      del window[base]
      base += 1

  elapsed = time.time() - start_time
  print("\n--- SLIDING WINDOW TEST ÖZETİ ---")
  print(f"Toplam Süre       : {elapsed:.2f} sn")
  print(
      f"Başarılı (ACK)    : {acked_count}/{TOTAL_PACKETS}"
      f" (%{acked_count/TOTAL_PACKETS*100:.1f})"
  )
  print(f"Başarısız         : {failed_count}")
  print(f"Toplam Gönderim   : {total_sent} (tekrarlar dahil)")
  sock.close()


if __name__ == "__main__":
  start_sliding_window_sender()