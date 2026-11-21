import struct
import zlib

# Paket Tipleri
TYPE_DATA = 1  # Sensör verisi
TYPE_ACK = 2  # Paket sağlam ulaştı onayı
TYPE_NACK = 3  # Paket bozuk/eksik, tekrar gönder talebi

# Header Formatı (Network Byte Order / Big-Endian):
# ! -> Ağ standardı (Big-Endian)
# B -> Packet Type (1 Byte)
# I -> Sequence Number (4 Byte)
# H -> Payload Length (2 Byte)
# I -> CRC-32 Checksum (4 Byte)
# Toplam: 11 Byte
HEADER_FORMAT = "!BIHI"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)


def pack_packet(packet_type: int, seq_num: int, payload: bytes = b"") -> bytes:
  """Veriyi özel RUDP çerçevesine (frame) dönüştürür ve CRC-32 ekler."""
  payload_len = len(payload)

  # CRC'yi hem başlık bilgisi hem de veri üzerinden hesaplıyoruz (tam koruma)
  temp_header = struct.pack("!BIH", packet_type, seq_num, payload_len)
  crc = zlib.crc32(temp_header + payload) & 0xFFFFFFFF

  # Nihai 11 byte'lık başlığı oluşturup veriyi sonuna ekliyoruz
  header = struct.pack(HEADER_FORMAT, packet_type, seq_num, payload_len, crc)
  return header + payload


def unpack_packet(raw_data: bytes):
  """Gelen ham byte verisini açar ve CRC-32 ile bozulma kontrolü yapar."""
  if len(raw_data) < HEADER_SIZE:
    return False, None, None, b""

  # İlk 11 byte'tan başlık bilgilerini söküyoruz
  header_bytes = raw_data[:HEADER_SIZE]
  packet_type, seq_num, payload_len, received_crc = struct.unpack(
      HEADER_FORMAT, header_bytes
  )

  # Kalan kısımdan veriyi (payload) alıyoruz
  payload = raw_data[HEADER_SIZE : HEADER_SIZE + payload_len]

  # Kendi CRC'mizi yeniden hesaplayıp gelenle karşılaştırıyoruz
  temp_header = struct.pack("!BIH", packet_type, seq_num, payload_len)
  calculated_crc = zlib.crc32(temp_header + payload) & 0xFFFFFFFF

  is_valid = received_crc == calculated_crc
  return is_valid, packet_type, seq_num, payload


# --- HIZLI TEST BLOĞU ---
if __name__ == "__main__":
  # 1. Sağlam paket testi
  ornek_veri = b'{"sensor_id": "S1", "temp": 24.5}'
  paket = pack_packet(TYPE_DATA, seq_num=1, payload=ornek_veri)
  print(f"Oluşturulan Paket Boyutu: {len(paket)} byte")

  gecerli_mi, tip, sira, veri = unpack_packet(paket)
  print(f"Test 1 (Sağlam Paket) -> Geçerli mi: {gecerli_mi} | Sıra: {sira} | Veri: {veri.decode()}")

  # 2. Yolda bozulan paket (Bit Flip) testi
  bozuk_paket = bytearray(paket)
  bozuk_paket[-1] ^= 0xFF  # Son byte'ı kasten bozuyoruz
  gecerli_mi, tip, sira, veri = unpack_packet(bytes(bozuk_paket))
  print(f"Test 2 (Bozuk Paket)  -> Geçerli mi: {gecerli_mi}")