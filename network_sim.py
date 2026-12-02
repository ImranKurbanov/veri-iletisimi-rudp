import random
import socket
import threading

LISTEN_IP = "127.0.0.1"
LISTEN_PORT = 8888
RECEIVER_ADDR = ("127.0.0.1", 9999)

# Ağ Koşulları (Final testlerinde buradan kolayca değiştireceğiz)
LOSS_RATE = 0.15  # %15 Paket Kaybı
CORRUPT_RATE = 0.10  # %10 Veri Bozulması
BASE_LATENCY = 0.05  # 50 ms ortalama tek yön gecikme (RTT ~100 ms)
JITTER = 0.02  # ±20 ms gecikme dalgalanması (30 ms - 70 ms arası)


def corrupt_packet(data: bytes) -> bytes:
  """Paketin son byte'ını XOR 0xFF ile bozar."""
  ba = bytearray(data)
  if len(ba) > 0:
    ba[-1] ^= 0xFF
  return bytes(ba)


def delayed_send(sock, data, target_addr, log_msg):
  """Paketi belirlenen gecikme süresi sonunda hedefe iletir."""
  try:
    sock.sendto(data, target_addr)
    if log_msg:
      print(log_msg)
  except Exception:
    pass


def start_simulator():
  sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  sock.bind((LISTEN_IP, LISTEN_PORT))

  sender_addr = None

  print(f"[*] Ağ Simülatörü {LISTEN_IP}:{LISTEN_PORT} -> {RECEIVER_ADDR}")
  print(
      f"[*] Ayarlar: %{int(LOSS_RATE*100)} Kayıp | %{int(CORRUPT_RATE*100)}"
      f" Bozulma | Latency: {int(BASE_LATENCY*1000)}±{int(JITTER*1000)} ms\n"
  )

  while True:
    try:
      data, addr = sock.recvfrom(4096)
    except ConnectionResetError:
      continue

    # Paket ALICI'dan (receiver.py) geliyorsa -> ACK/NACK'tir, göndericiye geri yolla
    if addr == RECEIVER_ADDR:
      if sender_addr:
        delay = max(0.0, BASE_LATENCY + random.uniform(-JITTER, JITTER))
        threading.Timer(
            delay, delayed_send, args=(sock, data, sender_addr, None)
        ).start()
      continue

    # Paket GÖNDERİCİ'den geliyorsa -> Adresi kaydet ve ağ koşullarını uygula
    sender_addr = addr
    roll = random.random()

    if roll < LOSS_RATE:
      print("[X] SİMÜLATÖR: Paket yolda KAYBOLDU (Dropped)!")
      continue

    delay = max(0.0, BASE_LATENCY + random.uniform(-JITTER, JITTER))
    delay_ms = int(delay * 1000)

    if roll < LOSS_RATE + CORRUPT_RATE:
      corrupted = corrupt_packet(data)
      msg = f"[~] SİMÜLATÖR: Paket BOZULDU ve {delay_ms} ms gecikmeyle iletildi."
      threading.Timer(
          delay, delayed_send, args=(sock, corrupted, RECEIVER_ADDR, msg)
      ).start()
    else:
      msg = f"[->] SİMÜLATÖR: Paket sağlam ({delay_ms} ms gecikme)."
      threading.Timer(
          delay, delayed_send, args=(sock, data, RECEIVER_ADDR, msg)
      ).start()


if __name__ == "__main__":
  start_simulator()