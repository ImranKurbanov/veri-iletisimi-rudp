# RUDP-IoT: Güvenilir UDP (Reliable UDP) Protokolü ve Canlı Telemetri Sistemi

UDP üzerinde uygulama katmanında **veri bütünlüğü (CRC-32)**, **güvenilir iletim (Stop-and-Wait & Selective Repeat ARQ)** ve **gerçek zamanlı ağ simülasyonu** sağlayan özel bir haberleşme protokolü projesidir.

---

## Temel Özellikler

* **Özel 11-Byte Protokol Başlığı (`!BIHI`):** Paket tipi, sıra numarası, yük uzunluğu ve CRC-32 sağlama toplamını ikili (binary) formatta taşır.
* **Hata Algılama ve Kurtarma:** CRC-32 doğrulaması ile bozulan paketler tespit edilip `NACK` ile anında, kaybolan paketler ise `Timeout` mekanizmasıyla yeniden istenir.
* **Selective Repeat (Sliding Window) ARQ:** Aynı anda birden fazla paketi yola çıkararak Stop-and-Wait yöntemine göre **5 kata kadar** daha yüksek aktarım hızı sunar.
* **Gürültülü Ağ Simülatörü (`network_sim.py`):** Paket kaybı, bit bozulması (XOR), gecikme (Latency) ve gecikme dalgalanması (Jitter) senaryolarını `threading.Timer` ile paralel olarak simüle eder.
* **Otomatik Benchmark & Akademik Grafikler:** Saf UDP, Stop-and-Wait ve Sliding Window yöntemlerini %0–%30 paket kaybı altında kıyaslar ve 300 DPI grafikler üretir.
* **Canlı İzleme Paneli (`dashboard.py`):** `Tkinter` ve `Matplotlib` ile gelen sensör verilerini (sıcaklık/nem) ve ACK/NACK/Duplicate istatistiklerini anlık görselleştirir.

---

## Protokol Paket Yapısı (11 Byte Header)

| Alan | Format (`struct`) | Boyut | Açıklama |
| :--- | :---: | :---: | :--- |
| **Type** | `B` (unsigned char) | 1 Byte | Paket tipi (`DATA`, `ACK`, `NACK`) |
| **SeqNum** | `I` (unsigned int) | 4 Byte | Paket sıra numarası |
| **Length** | `H` (unsigned short) | 2 Byte | Payload (veri) uzunluğu |
| **CRC-32** | `I` (unsigned int) | 4 Byte | Veri bütünlüğü kontrol kodu |
| **Payload** | Değişken | `Length` Byte | UTF-8 JSON sensör telemetrisi |

---

## Proje Dosya Yapısı

```text
veri-iletisimi-rudp/
├── protocol.py                  # 11-byte paketleme/çözme ve CRC-32 doğrulama
├── receiver.py                  # Terminal tabanlı RUDP alıcı (ACK/NACK + tekilleştirme)
├── sender.py                    # Stop-and-Wait ARQ gönderici
├── sender_sw.py                 # Selective Repeat (Sliding Window) ARQ gönderici
├── network_sim.py               # Kayıp, bozulma, gecikme ve jitter simülatörü
├── benchmark.py                 # 3 protokolün otomatik performans karşılaştırması
├── plot_results.py              # CSV verisinden 300 DPI grafik üretici
├── dashboard.py                 # Canlı Tkinter + Matplotlib izleme paneli
├── benchmark_results.csv        # Benchmark ham test verileri
├── grafik1_teslimat_orani.png   # Teslimat oranı karşılaştırma grafiği
├── grafik2_aktarim_suresi.png   # Aktarım süresi karşılaştırma grafiği
└── grafik3_toplam_gonderim.png  # Tekrar gönderim maliyeti grafiği
```

---

## Kurulum ve Çalıştırma

### 1. Gereksinimler
Python 3.10+ ve grafik/panel modülleri için:
```bash
pip install matplotlib numpy
```

### 2. Canlı Demo (Dashboard ile)
Üç ayrı terminalde sırayla çalıştırın:
```bash
# Terminal 1: Canlı İzleme Paneli (Port 9999)
python dashboard.py

# Terminal 2: Gürültülü Ağ Simülatörü (Port 8888 -> 9999)
python network_sim.py

# Terminal 3: Selective Repeat Gönderici
python sender_sw.py
```
*(Terminal tabanlı test için `dashboard.py` yerine `python receiver.py` çalıştırılabilir.)*

### 3. Benchmark ve Grafik Üretimi
```bash
python benchmark.py
python plot_results.py
```

---

## Performans Test Sonuçları

**Test Koşulları:** Her senaryoda 50 paket, %5 sabit veri bozulması, 20 ms (±5 ms jitter) tek yön gecikme, Sliding Window boyutu `W = 6`.

| Kayıp Oranı | Protokol | Teslimat Oranı | Süre (sn) | Hız (pkt/s) | Toplam Gönderim |
| :---: | :--- | :---: | :---: | :---: | :---: |
| **%0** | Saf UDP | %96.0 | 0.22 | 214.7 | 50 |
| **%0** | RUDP Stop-and-Wait | %100.0 | 3.04 | 16.4 | 55 |
| **%0** | RUDP Sliding Window | %100.0 | 0.58 | 86.2 | 52 |
| **%5** | Saf UDP | %86.0 | 0.22 | 195.2 | 50 |
| **%5** | RUDP Stop-and-Wait | %100.0 | 3.79 | 13.2 | 56 |
| **%5** | RUDP Sliding Window | %100.0 | 1.75 | 28.5 | 58 |
| **%10** | Saf UDP | %84.0 | 0.22 | 190.5 | 50 |
| **%10** | RUDP Stop-and-Wait | %100.0 | 4.30 | 11.6 | 61 |
| **%10** | RUDP Sliding Window | %100.0 | 1.38 | 36.3 | 56 |
| **%20** | Saf UDP | %70.0 | 0.22 | 155.6 | 50 |
| **%20** | RUDP Stop-and-Wait | %100.0 | 6.21 | 8.0 | 68 |
| **%20** | RUDP Sliding Window | %100.0 | 2.82 | 17.7 | 75 |
| **%30** | Saf UDP | %74.0 | 0.23 | 162.6 | 50 |
| **%30** | RUDP Stop-and-Wait | %100.0 | 9.06 | 5.5 | 78 |
| **%30** | RUDP Sliding Window | %100.0 | 3.51 | 14.2 | 78 |

### Karşılaştırma Grafikleri

![Teslimat Oranı](grafik1_teslimat_orani.png)
![Aktarım Süresi](grafik2_aktarim_suresi.png)
![Güvenilirlik Maliyeti](grafik3_toplam_gonderim.png)