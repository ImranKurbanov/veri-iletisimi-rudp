import json
import random
import socket
import time
from protocol import TYPE_ACK, TYPE_DATA, TYPE_NACK, pack_packet, unpack_packet

TARGET_HOST = "127.0.0.1"
TARGET_PORT = 8888
TIMEOUT = 1.0  # ACK gelmezse 1 saniye bekle, sonra tekrar gönder
MAX_RETRIES = 5


def start_sender():
  sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  sock.settimeout(TIMEOUT)

  for seq_num in range(1, 6):  # 5 adet örnek sensör verisi gönder
    sensor_data = {
        "sensor_id": "S1",
        "temp": round(random.uniform(20.0, 28.0), 2),
        "humidity": random.randint(40, 60),
    }
    payload = json.dumps(sensor_data).encode("utf-8")
    packet = pack_packet(TYPE_DATA, seq_num, payload)

    retries = 0
    while retries < MAX_RETRIES:
      print(f"[>] Paket #{seq_num} gönderiliyor (Deneme {retries + 1})...")
      sock.sendto(packet, (TARGET_HOST, TARGET_PORT))

      try:
        resp_data, _ = sock.recvfrom(4096)
        is_valid, resp_type, resp_seq, _ = unpack_packet(resp_data)

        if is_valid and resp_type == TYPE_ACK and resp_seq == seq_num:
          print(f"[✓] Paket #{seq_num} için ACK alındı!\n")
          break
        elif is_valid and resp_type == TYPE_NACK:
          print(f"[!] Paket #{seq_num} bozuk gitmiş (NACK), tekrar gönderiliyor...")
          retries += 1
      except (socket.timeout, ConnectionResetError):
        print(f"[!] Alıcıya ulaşılamadı veya zaman aşımı! Paket #{seq_num} tekrar gönderiliyor...")
        retries += 1
    else:
      print(f"[X] Paket #{seq_num} {MAX_RETRIES} denemede iletilemedi.\n")

    time.sleep(0.5)

  sock.close()


if __name__ == "__main__":
  start_sender()