# 🌡️ Sistem Monitoring Suhu & Kelembapan (MicroPython)

Dokumentasi lengkap untuk skrip monitoring suhu dan kelembapan berbasis **DHT11**, **LCD I2C**, **LED & Buzzer**, **ThingSpeak**, dan **Telegram Bot** menggunakan MicroPython. Skrip ini dirancang khusus untuk mikrokontroler berbasis **RP2040** dengan dukungan WiFi (seperti **Raspberry Pi Pico W**), memanfaatkan pembacaan register USB `SIE_STATUS` (`0x50110050`) untuk mendeteksi sumber daya adaptor vs. komputer.

---

## 📑 Daftar Isi

- [1. Gambaran Umum Sistem](#1-gambaran-umum-sistem)
- [2. Perangkat Keras & Pinout](#2-perangkat-keras--pinout)
- [3. Referensi Mendetail Variabel Konfigurasi](#3-referensi-mendetail-variabel-konfigurasi)
  - [3.1 Variabel Koneksi WiFi](#31-variabel-koneksi-wifi)
  - [3.2 Variabel ThingSpeak](#32-variabel-thingspeak)
  - [3.3 Variabel Telegram Bot](#33-variabel-telegram-bot)
  - [3.4 Variabel Ambang Batas & Alarm](#34-variabel-ambang-batas--alarm)
  - [3.5 Variabel Interval, Perubahan Status & Watchdog](#35-variabel-interval-perubahan-status--watchdog)
  - [3.6 Variabel Teks Berjalan (Running Text) LCD](#36-variabel-teks-berjalan-running-text-lcd)
- [4. Variabel Internal & Objek Perangkat Keras](#4-variabel-internal--objek-perangkat-keras)
- [5. Alur Kerja Program](#5-alur-kerja-program)
- [6. Catatan Keamanan & Pemeliharaan](#6-catatan-keamanan--pemeliharaan)

---

## 1. Gambaran Umum Sistem

Program ini membaca data **suhu ($^\circ\text{C}$)** dan **kelembapan ($\%$)** secara berkala dari sensor **DHT11**, menampilkan hasilnya pada **LCD karakter 16x2 (I2C)**, mengontrol **LED hijau/merah + buzzer** berdasarkan ambang batas yang ditentukan, serta mengirim data telemetri ke **ThingSpeak** dan notifikasi real-time ke **Telegram**. 

Untuk keandalan jangka panjang (*24/7 operation*), program dilengkapi mekanisme pemulihan jaringan otomatis (*WiFi reset*) dan *software watchdog* yang akan melakukan *restart* perangkat apabila tidak ada pengiriman data yang berhasil melebihi batas waktu tertentu atau jika terjadi *exception* tak terduga.

---

## 2. Perangkat Keras & Pinout

| Komponen | Pin / Antarmuka | Konfigurasi & Keterangan |
| :--- | :--- | :--- |
| **Sensor DHT11** | `GPIO 17` | `Pin.IN, Pin.PULL_UP` — Membaca suhu dan kelembapan udara |
| **LED Hijau** | `GPIO 14` | `Pin.OUT` — Menyala (`1`) saat status `NORMAL` |
| **LED Merah** | `GPIO 15` | `Pin.OUT` — Menyala (`1`) saat status `ABNORMAL` |
| **Buzzer (PWM)** | `GPIO 13` | `PWM`, frekuensi `2000 Hz` — Aktif (`duty_u16 = 32768`) saat `ABNORMAL`, mati (`0`) saat `NORMAL` |
| **LCD I2C (16x2)** | `I2C(0)` | `SDA = GPIO 20`, `SCL = GPIO 21`, `100 kHz` — Otomatis mendeteksi alamat `0x27` atau `0x3F` |

---

## 3. Referensi Mendetail Variabel Konfigurasi

Seluruh variabel di bagian atas kode berfungsi sebagai pusat pengaturan sebelum skrip dijalankan pada papan mikrokontroler.

### 3.1 Variabel Koneksi WiFi

| Nama Variabel | Tipe Data | Nilai Bawaan | Penjelasan Mendetail |
| :--- | :--- | :--- | :--- |
| `WIFI_SSID` | `str` | `"apasih"` | Nama jaringan WiFi (SSID) yang akan dihubungkan. **Catatan:** Modul WiFi pada Pico W hanya mendukung pita frekuensi **2,4 GHz** (tidak mendukung 5 GHz). |
| `WIFI_PASS` | `str` | `"1234567890"` | Kata sandi (*password*) untuk jaringan WiFi pada `WIFI_SSID`. Isi dengan string kosong `""` jika jaringan tidak menggunakan kata sandi. |

---

### 3.2 Variabel ThingSpeak

| Nama Variabel | Tipe Data | Nilai Bawaan | Penjelasan Mendetail |
| :--- | :--- | :--- | :--- |
| `THINGSPEAK_API_KEY` | `str` | `"MI9AVI3GOYHNAQXI"` | *Write API Key* milik *channel* ThingSpeak tujuan untuk mengunggah data pembacaan sensor. |
| `THINGSPEAK_URL` | `str` | `"http://api.thingspeak.com/update"` | *Endpoint* HTTP untuk memperbarui data *channel* ThingSpeak. Pada fungsi `kirim_thingspeak()`, data dikirim melalui parameter query:<br>• `field1`: Nilai suhu ($^\circ\text{C}$)<br>• `field2`: Nilai kelembapan ($\%$)<br>• `field3`: Teks status (`"NORMAL"` / `"ABNORMAL"`)<br>• `field4`: Indikator numerik lampu (`1` untuk `ABNORMAL`, `0` untuk `NORMAL`)<br>• `status`: Status teks |

---

### 3.3 Variabel Telegram Bot

| Nama Variabel | Tipe Data | Nilai Bawaan | Penjelasan Mendetail |
| :--- | :--- | :--- | :--- |
| `TELEGRAM_TOKEN` | `str` | `"9290773909:AAHWOhhUCm45ewgBsy7Mh-mudVYsbw92NzM"` | Token autentikasi bot yang diperoleh dari `@BotFather` di Telegram. |
| `TELEGRAM_CHAT_ID` | `str` | `"1386490464"` | ID tujuan (chat pribadi, grup, atau channel) tempat bot mengirimkan pesan notifikasi. |

---

### 3.4 Variabel Ambang Batas & Alarm

| Nama Variabel | Tipe Data | Nilai Bawaan | Penjelasan Mendetail |
| :--- | :--- | :--- | :--- |
| `BATAS_SUHU` | `float` | `32.0` | Ambang batas suhu dalam derajat Celsius ($^\circ\text{C}$). Kondisi dianggap **tidak normal** (`ABNORMAL`) jika `suhu >= BATAS_SUHU` (syarat kondisi `NORMAL` adalah `suhu < BATAS_SUHU` **dan** `hum < BATAS_HUM`). |
| `BATAS_HUM` | `float` | `70.0` | Ambang batas kelembapan udara relatif dalam persen ($\%$). Jika `hum >= BATAS_HUM`, sistem beralih ke status `ABNORMAL`, menyalakan LED merah, dan mengaktifkan buzzer. |

---

### 3.5 Variabel Interval, Perubahan Status & Watchdog

| Nama Variabel | Tipe Data | Nilai Bawaan | Penjelasan Mendetail |
| :--- | :--- | :--- | :--- |
| `INTERVAL_TELEGRAM` | `int` | `300` | Jeda waktu pengiriman laporan berkala ke Telegram dalam satuan **detik** (`300` detik = 5 menit). |
| `INTERVAL_THINGSPEAK` | `int` | `20` | Jeda waktu pengiriman data telemetri ke ThingSpeak dalam satuan **detik**. Akun gratis ThingSpeak memiliki batas pembaruan minimal **15 detik** per *update*, sehingga nilai `20` detik aman dari penolakan *rate limit*. |
| `KIRIM_SAAT_BERUBAH` | `bool` | `True` | • `True`: Pesan Telegram dikirim segera saat status berubah antara `NORMAL` dan `ABNORMAL` (setelah setidaknya satu status awal berhasil dikirim), tanpa menunggu `INTERVAL_TELEGRAM` selesai.<br>• `False`: Pengiriman notifikasi hanya mengikuti jadwal `INTERVAL_TELEGRAM`. |
| `BATAS_TANPA_KONEKSI` | `int` | `420` | Batas waktu maksimum dalam satuan **detik** (`420` detik = 7 menit) tanpa adanya pengiriman data yang sukses (baik ke Telegram maupun ThingSpeak). Jika terlampaui, buzzer dimatikan dan papan di-*restart* otomatis via `machine.reset()`. |

---

### 3.6 Variabel Teks Berjalan (Running Text) LCD

| Nama Variabel | Tipe Data | Nilai Bawaan | Penjelasan Mendetail |
| :--- | :--- | :--- | :--- |
| `TEKS_JALAN` | `str` | `"Monitoring Suhu dan Kelembapan SMPM NB8 BBPVP BEKASI 2026"` | Teks *banner* pembuka yang digeser secara horizontal pada baris pertama (`baris = 0`) LCD sebelum memasuki tampilan pembacaan sensor. |
| `JEDA_GESER` | `int` | `300` | Waktu tunda antar langkah pergeseran karakter pada teks berjalan dalam satuan **milidetik** (`ms`). Semakin kecil nilainya, semakin cepat teks bergerak. |
| `ULANG_TEKS` | `int` | `1` | Jumlah pengulangan siklus penuh `TEKS_JALAN` yang ditampilkan saat perangkat pertama kali menyala (*boot*). |
| `HANYA_ADAPTOR` | `bool` | `True` | Mengatur kapan *running text* ditampilkan berdasarkan sumber daya USB:<br>• `True`: `teks_pembuka()` **hanya** berjalan jika perangkat ditenagai adaptor/charger dan **tidak** terhubung ke host komputer (dideteksi melalui bit ke-16 register USB `SIE_STATUS` di alamat `0x50110050`).<br>• `False`: `teks_pembuka()` selalu berjalan baik saat memakai adaptor maupun tersambung ke komputer. |

---

## 4. Variabel Internal & Objek Perangkat Keras

Selain variabel konfigurasi di atas, skrip menggunakan objek dan variabel pelacak status berikut:

* **Objek Perangkat Keras:**
  * `sensor`: Instans `dht.DHT11` pada `GPIO 17`.
  * `led_hijau` & `led_merah`: Objek `machine.Pin` keluaran untuk indikator visual lokal.
  * `i2c`: Objek `machine.I2C(0)` untuk komunikasi dengan modul LCD.
  * `buzzer`: Objek `machine.PWM` pada `GPIO 13` untuk alarm suara.
  * `lcd`: Instans kelas `LCD` (atau bernilai `None` jika perangkat I2C tidak ditemukan, sehingga program tetap berjalan tanpa LCD).
  * `wlan`: Objek `network.WLAN(network.STA_IF)` untuk manajemen antarmuka WiFi station.
* **Utilitas HTTP & Encoding:**
  * `AMAN`: String berisi daftar karakter URL aman yang tidak perlu di-*percent-encode* oleh fungsi `urlencode()`.
* **Pelacak Waktu & Status di dalam `jalankan()`:**
  * `tg_terakhir`: Penanda waktu (`ticks_ms`) pengiriman Telegram terakhir. Diinisialisasi `None` agar sistem langsung mengirim laporan awal begitu program dimulai.
  * `ts_terakhir`: Penanda waktu (`ticks_ms`) pengiriman ThingSpeak terakhir. Diinisialisasi mundur sebesar `INTERVAL_THINGSPEAK` detik agar langsung mengirim pada iterasi pertama.
  * `status_tg`: Menyimpan status (`"NORMAL"` atau `"ABNORMAL"`) yang terakhir kali sukses dikirim ke Telegram sebagai pembanding untuk fitur `KIRIM_SAAT_BERUBAH`.
  * `sukses_terakhir`: Penanda waktu (`ticks_ms`) keberhasilan pengiriman HTTP terakhir (Telegram atau ThingSpeak) sebagai acuan *watchdog* `BATAS_TANPA_KONEKSI`.

---

## 5. Alur Kerja Program

1. **Inisialisasi & Stabilisasi Daya:** Memberi jeda awal `3` detik (`time.sleep(3)`) agar tegangan sensor DHT11 dan modul LCD stabil, lalu memindai bus I2C pada alamat `0x27` dan `0x3F`.
2. **Teks Pembuka Kondisional:** Mengecek register USB RP2040; apabila memenuhi kondisi `HANYA_ADAPTOR`, menampilkan `TEKS_JALAN` sebanyak `ULANG_TEKS` kali.
3. **Koneksi WiFi Awal:** Mencoba menghubungkan ke `WIFI_SSID` maksimal 3 kali percobaan (masing-masing menunggu hingga 20 detik).
4. **Loop Monitoring Utama (`jalankan()`):**
   * Membaca suhu dan kelembapan dari DHT11 (bila gagal membaca/terjadi `OSError`, menunggu 2 detik dan mengulang siklus).
   * Mengevaluasi kondisi terhadap `BATAS_SUHU` dan `BATAS_HUM` untuk menentukan status (`NORMAL` vs. `ABNORMAL`) serta mengendalikan LED dan buzzer.
   * Memperbarui tampilan suhu dan kelembapan pada LCD baris 0 dan baris 1, serta mencetak status ke *serial monitor*.
   * Memastikan koneksi WiFi aktif, lalu mengirimkan data ke **Telegram** (berdasarkan interval atau perubahan status) dan **ThingSpeak** (berdasarkan `INTERVAL_THINGSPEAK`).
   * Mengevaluasi *watchdog* `BATAS_TANPA_KONEKSI`; jika melewati batas tanpa kiriman sukses, perangkat melakukan `machine.reset()`.
   * Memberi jeda `2` detik sebelum siklus pembacaan berikutnya.

---

## 6. Catatan Keamanan & Pemeliharaan

* **Keamanan Kredensial:** Nilai `WIFI_PASS`, `THINGSPEAK_API_KEY`, dan `TELEGRAM_TOKEN` saat ini tertulis langsung (*hardcoded*) di dalam skrip. Jika kode ini diunggah ke repositori GitHub publik, pastikan Anda mengganti token/kunci tersebut atau memindahkannya ke file terpisah (misalnya `secrets.py` yang dimasukkan ke dalam `.gitignore`).
* **Pemulihan Kesalahan (*Fault Tolerance*):** Fungsi `http_get()` dilengkapi mekanisme pengulangan otomatis dan pembersihan memori (`gc.collect()`), serta akan me-*reset* modul WiFi jika permintaan HTTP gagal berulang kali. Selain itu, blok `try...except Exception` di bagian akhir kode memastikan perangkat otomatis melakukan *restart* setelah 5 detik apabila terjadi *error* tak terduga.
