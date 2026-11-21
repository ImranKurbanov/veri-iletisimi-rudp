import socket
from protocol import TYPE_ACK, TYPE_DATA, TYPE_NACK, pack_packet, unpack_packet

HOST = "127.0.0.1"
PORT = 9999


def start_receiver():
  # SOCK_DGRAM -> UDP protokolü
  sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  sock.bind((HOST, PORT))
  print(f"[*] RUDP Alıcı {HOST}:{PORT} adresinde dinleniyor...")

  seen_sequences = set()  # Aynı paketi iki kez işlememek için (deduplication)

  try:
    while True:
      raw_data, client_addr = sock.recvfrom(4096)
      is_valid, pkt_type, seq_num, payload = unpack_packet(raw_data)

      if not is_valid:
        print(f"[!] Bozuk paket algılandı (CRC Hatası) -> NACK gönderiliyor.")
        nack_pkt = pack_packet(TYPE_NACK, seq_num if seq_num is not None else 0)
        sock.sendto(nack_pkt, client_addr)
        continue

      if pkt_type == TYPE_DATA:
        if seq_num not in seen_sequences:
          seen_sequences.add(seq_num)
          print(f"[+] Paket #{seq_num} alındı ({client_addr}): {payload.decode('utf-8')}")
        else:
          print(f"[i] Paket #{seq_num} zaten alınmıştı (tekrar), ACK yenileniyor.")

        # Sağlam ulaştığına dair ACK gönder
        ack_pkt = pack_packet(TYPE_ACK, seq_num)
        sock.sendto(ack_pkt, client_addr)

  except KeyboardInterrupt:
    print("\n[!] Alıcı kapatılıyor...")
  finally:
    sock.close()


if __name__ == "__main__":
  start_receiver()