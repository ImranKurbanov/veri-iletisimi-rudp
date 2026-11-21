import random
import socket

SIM_HOST = "127.0.0.1"
SIM_PORT = 8888  # Gönderici artık buraya (8888) paket atacak
RECEIVER_ADDR = ("127.0.0.1", 9999)  # Simülatör paketleri gerçek alıcıya (9999) iletecek

LOSS_RATE = 0.25  # %25 ihtimalle paketi yolda kaybet (Drop)
CORRUPT_RATE = 0.20  # %20 ihtimalle paketin 1 byte'ını boz (Bit Flip)


def start_simulator():
  sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  sock.bind((SIM_HOST, SIM_PORT))
  print(f"[*] Ağ Simülatörü {SIM_HOST}:{SIM_PORT} -> {RECEIVER_ADDR} arasında çalışıyor...")
  print(f"[*] Ayarlar: %{int(LOSS_RATE*100)} Paket Kaybı | %{int(CORRUPT_RATE*100)} Veri Bozulması\n")

  last_sender_addr = None

  try:
    while True:
      try:
        data, addr = sock.recvfrom(4096)
      except ConnectionResetError:
        continue

      # Paket alıcıdan (9999) geliyorsa doğrudan göndericiye geri ilet (ACK/NACK)
      if addr == RECEIVER_ADDR:
        if last_sender_addr:
          sock.sendto(data, last_sender_addr)
        continue

      # Paket göndericiden geliyorsa adresini kaydet
      last_sender_addr = addr

      # 1. Yapay Paket Kaybı (Drop)
      if random.random() < LOSS_RATE:
        print("[X] SİMÜLATÖR: Paket yolda KAYBOLDU (Dropped)!")
        continue

      # 2. Yapay Veri Bozulması (Bit Flip)
      if random.random() < CORRUPT_RATE:
        corrupted = bytearray(data)
        corrupted[-1] ^= 0xFF  # Son byte'ı boz
        data = bytes(corrupted)
        print("[~] SİMÜLATÖR: Paket yolda BOZULDU (Corrupted)!")
      else:
        print("[->] SİMÜLATÖR: Paket sağlam iletildi.")

      sock.sendto(data, RECEIVER_ADDR)

  except KeyboardInterrupt:
    print("\n[!] Simülatör kapatılıyor...")
  finally:
    sock.close()


if __name__ == "__main__":
  start_simulator()