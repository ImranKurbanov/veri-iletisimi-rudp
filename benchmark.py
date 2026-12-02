import csv
import json
import random
import socket
import threading
import time
from protocol import TYPE_ACK, TYPE_DATA, TYPE_NACK, pack_packet, unpack_packet

# Test Parametreleri
PACKET_COUNT = 50  # Her senaryo için gönderilecek paket sayısı
LOSS_RATES = [0.0, 0.05, 0.10, 0.20, 0.30]
CORRUPT_RATE = 0.05  # %5 sabit veri bozulması
BASE_LATENCY = 0.02  # 20 ms tek yön gecikme (RTT ~40 ms)
JITTER = 0.005  # ±5 ms dalgalanma
TIMEOUT = 0.25  # 250 ms zaman aşımı (hızlı test için)
MAX_RETRIES = 6
WINDOW_SIZE = 6

SIM_PORT = 18888
RCV_PORT = 19999


def make_payload(seq):
  return json.dumps({"s": "S1", "seq": seq, "t": 24.5, "h": 50.0}).encode(
      "utf-8"
  )


def corrupt(data: bytes) -> bytes:
  ba = bytearray(data)
  if ba:
    ba[-1] ^= 0xFF
  return bytes(ba)


class MiniReceiver(threading.Thread):

  def __init__(self, send_ack=True):
    super().__init__(daemon=True)
    self.send_ack = send_ack
    self.seen = set()
    self.running = True
    self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    self.sock.bind(("127.0.0.1", RCV_PORT))
    self.sock.settimeout(0.1)

  def run(self):
    while self.running:
      try:
        data, addr = self.sock.recvfrom(4096)
      except (socket.timeout, ConnectionResetError, OSError):
        continue

      is_valid, pkt_type, seq_num, _ = unpack_packet(data)
      if not is_valid:
        if self.send_ack and seq_num is not None:
          nack = pack_packet(TYPE_NACK, seq_num, b"")
          self.sock.sendto(nack, addr)
      elif pkt_type == TYPE_DATA:
        self.seen.add(seq_num)
        if self.send_ack:
          ack = pack_packet(TYPE_ACK, seq_num, b"")
          self.sock.sendto(ack, addr)

  def stop(self):
    self.running = False
    self.join(timeout=0.5)
    self.sock.close()


class MiniSimulator(threading.Thread):

  def __init__(self, loss_rate):
    super().__init__(daemon=True)
    self.loss_rate = loss_rate
    self.running = True
    self.sender_addr = None
    self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    self.sock.bind(("127.0.0.1", SIM_PORT))
    self.sock.settimeout(0.1)

  def _delayed_send(self, data, target):
    if self.running:
      try:
        self.sock.sendto(data, target)
      except OSError:
        pass

  def run(self):
    rcv_addr = ("127.0.0.1", RCV_PORT)
    while self.running:
      try:
        data, addr = self.sock.recvfrom(4096)
      except (socket.timeout, ConnectionResetError, OSError):
        continue

      if addr == rcv_addr:
        if self.sender_addr:
          delay = max(0.0, BASE_LATENCY + random.uniform(-JITTER, JITTER))
          threading.Timer(
              delay, self._delayed_send, args=(data, self.sender_addr)
          ).start()
        continue

      self.sender_addr = addr
      roll = random.random()
      if roll < self.loss_rate:
        continue

      delay = max(0.0, BASE_LATENCY + random.uniform(-JITTER, JITTER))
      out_data = (
          corrupt(data) if roll < self.loss_rate + CORRUPT_RATE else data
      )
      threading.Timer(
          delay, self._delayed_send, args=(out_data, rcv_addr)
      ).start()

  def stop(self):
    self.running = False
    self.join(timeout=0.5)
    self.sock.close()


def run_raw_udp(loss_rate):
  rcv = MiniReceiver(send_ack=False)
  sim = MiniSimulator(loss_rate)
  rcv.start()
  sim.start()
  time.sleep(0.05)

  sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  start = time.time()
  for seq in range(1, PACKET_COUNT + 1):
    pkt = pack_packet(TYPE_DATA, seq, make_payload(seq))
    sock.sendto(pkt, ("127.0.0.1", SIM_PORT))
    time.sleep(0.002)

  # Yoldaki son paketlerin ulaşması için kısa bekleme
  time.sleep(BASE_LATENCY * 2 + 0.05)
  elapsed = time.time() - start

  delivered = len(rcv.seen)
  sock.close()
  sim.stop()
  rcv.stop()
  return delivered, elapsed, PACKET_COUNT


def run_stop_and_wait(loss_rate):
  rcv = MiniReceiver(send_ack=True)
  sim = MiniSimulator(loss_rate)
  rcv.start()
  sim.start()
  time.sleep(0.05)

  sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  sock.settimeout(TIMEOUT)
  total_sent = 0
  start = time.time()

  for seq in range(1, PACKET_COUNT + 1):
    pkt = pack_packet(TYPE_DATA, seq, make_payload(seq))
    for _ in range(MAX_RETRIES):
      sock.sendto(pkt, ("127.0.0.1", SIM_PORT))
      total_sent += 1
      try:
        while True:
          resp, _ = sock.recvfrom(4096)
          is_valid, pkt_type, r_seq, _ = unpack_packet(resp)
          if is_valid and r_seq == seq:
            if pkt_type == TYPE_ACK:
              break
            elif pkt_type == TYPE_NACK:
              raise socket.timeout
        break
      except (socket.timeout, ConnectionResetError):
        continue

  elapsed = time.time() - start
  delivered = len(rcv.seen)
  sock.close()
  sim.stop()
  rcv.stop()
  return delivered, elapsed, total_sent


def run_sliding_window(loss_rate):
  rcv = MiniReceiver(send_ack=True)
  sim = MiniSimulator(loss_rate)
  rcv.start()
  sim.start()
  time.sleep(0.05)

  sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  sock.settimeout(0.01)

  base = 1
  next_seq = 1
  window = {}
  total_sent = 0
  start = time.time()

  while base <= PACKET_COUNT:
    while next_seq < base + WINDOW_SIZE and next_seq <= PACKET_COUNT:
      pkt = pack_packet(TYPE_DATA, next_seq, make_payload(next_seq))
      sock.sendto(pkt, ("127.0.0.1", SIM_PORT))
      window[next_seq] = {
          "pkt": pkt,
          "t": time.time(),
          "retries": 1,
          "done": False,
      }
      total_sent += 1
      next_seq += 1

    try:
      resp, _ = sock.recvfrom(4096)
      is_valid, pkt_type, r_seq, _ = unpack_packet(resp)
      if is_valid and r_seq in window and not window[r_seq]["done"]:
        if pkt_type == TYPE_ACK:
          window[r_seq]["done"] = True
        elif pkt_type == TYPE_NACK:
          if window[r_seq]["retries"] < MAX_RETRIES:
            window[r_seq]["retries"] += 1
            window[r_seq]["t"] = time.time()
            sock.sendto(window[r_seq]["pkt"], ("127.0.0.1", SIM_PORT))
            total_sent += 1
          else:
            window[r_seq]["done"] = True
    except (socket.timeout, ConnectionResetError):
      pass

    now = time.time()
    for seq, entry in list(window.items()):
      if not entry["done"] and (now - entry["t"] >= TIMEOUT):
        if entry["retries"] < MAX_RETRIES:
          entry["retries"] += 1
          entry["t"] = now
          sock.sendto(entry["pkt"], ("127.0.0.1", SIM_PORT))
          total_sent += 1
        else:
          entry["done"] = True

    while base in window and window[base]["done"]:
      del window[base]
      base += 1

  elapsed = time.time() - start
  delivered = len(rcv.seen)
  sock.close()
  sim.stop()
  rcv.stop()
  return delivered, elapsed, total_sent


def main():
  print(
      f"[*] Benchmark Başlatılıyor ({PACKET_COUNT} paket / senaryo, %5 bozulma,"
      f" {int(BASE_LATENCY*1000)} ms gecikme)...\n"
  )
  print(
      f"{'Kayıp':<7} | {'Protokol':<18} | {'Teslimat':<12} | {'Süre (sn)':<10} |"
      f" {'Hız (pkt/s)':<12} | {'Toplam Gönderim'}"
  )
  print("-" * 82)

  rows = []
  for loss in LOSS_RATES:
    for name, func in [
        ("Saf UDP", run_raw_udp),
        ("RUDP Stop-and-Wait", run_stop_and_wait),
        ("RUDP Sliding Win", run_sliding_window),
    ]:
      delivered, elapsed, sent = func(loss)
      rate = (delivered / PACKET_COUNT) * 100
      speed = delivered / elapsed if elapsed > 0 else 0
      print(
          f"%{int(loss*100):<6} | {name:<18} | %{rate:<11.1f} | {elapsed:<10.2f}"
          f" | {speed:<12.1f} | {sent}"
      )
      rows.append({
          "loss_pct": int(loss * 100),
          "protocol": name,
          "delivery_pct": round(rate, 1),
          "time_sec": round(elapsed, 2),
          "throughput_pps": round(speed, 1),
          "total_sent": sent,
      })
    print("-" * 82)

  with open("benchmark_results.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

  print("\n[✓] Sonuçlar 'benchmark_results.csv' dosyasına kaydedildi.")


if __name__ == "__main__":
  main()