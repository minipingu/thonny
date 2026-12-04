import network
import time
import gc
import machine
import urequests
import _thread
from machine import Pin, I2C, PWM
import dht

WIFI_SSID = "apasih"
WIFI_PASS = "1234567890"

THINGSPEAK_API_KEY = "WAOFBE6IYPXQO76P"
THINGSPEAK_URL = "http://api.thingspeak.com/update"

TELEGRAM_TOKEN = "9290773909:AAHWOhhUCm45ewgBsy7Mh-mudVYsbw92NzM"
TELEGRAM_CHAT_ID = "1386490464"

BATAS_SUHU = 32.0              # °C
BATAS_HUM = 70.0               # %

INTERVAL_TELEGRAM = 300         # detik, notifikasi Telegram berkala
INTERVAL_THINGSPEAK = 20       # detik (ThingSpeak gratis minimal 15 detik)
KIRIM_SAAT_BERUBAH = True      # True = kirim langsung saat status berubah
BATAS_TANPA_KONEKSI = 420      # detik, restart otomatis jika tidak ada kiriman berhasil

TEKS_JALAN = "Monitoring Suhu & Kelembapan by SMPM NB8 BBPVP BEKASI 2026"
PAKAI_CORE_KEDUA = True       # False untuk Wokwi, True boleh dicoba di Pico W asli
JEDA_GESER = 300              # milidetik, makin kecil makin cepat

sensor = dht.DHT22(Pin(17, Pin.IN, Pin.PULL_UP))
led_hijau = Pin(14, Pin.OUT)
led_merah = Pin(15, Pin.OUT)
i2c = I2C(0, sda=Pin(20), scl=Pin(21), freq=100000)

buzzer = PWM(Pin(13))
buzzer.freq(2000)
buzzer.duty_u16(0)

def buzzer_on():
    buzzer.freq(2000)
    buzzer.duty_u16(32768)

def buzzer_off():
    buzzer.duty_u16(0)

class LCD:
    def __init__(self, i2c, addr=0x27):
        self.i2c = i2c
        self.addr = addr
        self.bl = 0x08
        self.buf = bytearray(68)    # 1 perintah + 16 huruf, 4 byte per data
        time.sleep_ms(50)
        for _ in range(3):
            self._send4(0x30, 0)
            time.sleep_ms(5)
        self._send4(0x20, 0)
        self.cmd(0x28)
        self.cmd(0x0C)
        self.cmd(0x06)
        self.clear()

    def _write(self, b):
        for _ in range(3):
            try:
                self.i2c.writeto(self.addr, bytes([b | self.bl]))
                return
            except OSError:
                time.sleep_ms(5)
        self.i2c.writeto(self.addr, bytes([b | self.bl]))

    def _send4(self, n, rs):
        b = (n & 0xF0) | rs
        self._write(b | 0x04)
        time.sleep_us(50)
        self._write(b & ~0x04)
        time.sleep_us(50)

    def _send(self, v, rs):
        self._send4(v, rs)
        self._send4(v << 4, rs)

    def cmd(self, c):
        self._send(c, 0)
        if c < 4:
            time.sleep_ms(2)

    def clear(self):
        self.cmd(0x01)

    def tulis(self, teks, baris):
        # satu baris dikirim sekaligus dalam SATU transaksi I2C (jauh lebih ringan)
        teks = (teks + " " * 16)[:16]
        buf = self.buf
        i = 0
        for k in range(17):
            if k == 0:
                v, rs = 0x80 | (0x40 if baris else 0x00), 0
            else:
                v, rs = ord(teks[k - 1]) & 0xFF, 1
            for n in (v & 0xF0, (v << 4) & 0xF0):
                b = n | rs | self.bl
                buf[i] = b | 0x04
                buf[i + 1] = b
                i += 2
        self.i2c.writeto(self.addr, buf)

time.sleep(3)    # jeda awal agar daya, LCD, dan DHT22 stabil saat dicolok adaptor

lcd = None
try:
    perangkat = i2c.scan()
    print("Perangkat I2C:", [hex(a) for a in perangkat])
    alamat_lcd = None
    if 0x27 in perangkat:
        alamat_lcd = 0x27
    elif 0x3F in perangkat:
        alamat_lcd = 0x3F
    if alamat_lcd:
        lcd = LCD(i2c, alamat_lcd)
    else:
        print("LCD tidak terdeteksi, program jalan tanpa LCD")
except OSError as e:
    lcd = None
    print("Gagal inisialisasi LCD, program jalan tanpa LCD:", e)

# ============ LCD DI CORE 1 (inti kedua Pico) ============
# Hanya core 1 yang menulis ke LCD. Program utama cukup mengubah baris_bawah.
baris_bawah = "Memulai..."
lcd_aktif = True

# potongan teks disiapkan sekali di awal agar core 1 hemat memori
_isi = " " * 16 + TEKS_JALAN
FRAME = [(_isi + " " * 16)[i:i + 16] for i in range(len(_isi))]

posisi = 0
tampil_bawah = None

def geser_sekali():
    global posisi, tampil_bawah
    if lcd is None:
        return
    try:
        lcd.tulis(FRAME[posisi], 0)
        if baris_bawah != tampil_bawah:    # baris bawah hanya ditulis jika berubah
            lcd.tulis(baris_bawah, 1)
            tampil_bawah = baris_bawah
    except OSError:
        tampil_bawah = None
        print("LCD error sesaat")
    posisi = (posisi + 1) % len(FRAME)

def tugas_lcd():
    while lcd_aktif:
        geser_sekali()
        time.sleep_ms(JEDA_GESER)

def tunggu(detik):
    if PAKAI_CORE_KEDUA:
        time.sleep(detik)
    else:
        for _ in range(detik * 1000 // JEDA_GESER):
            geser_sekali()
            time.sleep_ms(JEDA_GESER)

if lcd is not None and PAKAI_CORE_KEDUA:
    _thread.start_new_thread(tugas_lcd, ())

wlan = network.WLAN(network.STA_IF)

def konek_wifi():
    global baris_bawah
    wlan.active(True)
    if wlan.isconnected():
        return True
    for percobaan in range(1, 4):
        print("Menghubungkan WiFi, percobaan", percobaan)
        baris_bawah = "Konek WiFi... {}".format(percobaan)
        wlan.connect(WIFI_SSID, WIFI_PASS)
        for _ in range(20):
            if wlan.isconnected():
                print("WiFi tersambung")
                return True
            tunggu(1)
        print("Belum tersambung, kode status:", wlan.status())
        wlan.disconnect()
        wlan.active(False)
        time.sleep(1)
        wlan.active(True)
    return False

def reset_wifi():
    print("Reset WiFi...")
    try:
        wlan.disconnect()
    except Exception:
        pass
    wlan.active(False)
    time.sleep(1)
    return konek_wifi()

if konek_wifi():
    print("WiFi OK, IP:", wlan.ifconfig()[0])
else:
    print("WiFi GAGAL")

def http_get(url, percobaan=2):
    for i in range(percobaan):
        gc.collect()
        try:
            r = urequests.get(url, timeout=10)
            kode = r.status_code
            isi = r.text
            r.close()
            return kode, isi
        except Exception as e:
            print("Gagal HTTP (percobaan {}): {}".format(i + 1, e))
            gc.collect()
            time.sleep(1)
            if i >= 1:
                reset_wifi()
    return None, None

def kirim_thingspeak(suhu, hum, status):
    lampu = 1 if status == "ABNORMAL" else 0    # angka untuk Lamp Indicator
    url = "{}?api_key={}&field1={}&field2={}&field3={}&field4={}&status={}".format(
        THINGSPEAK_URL, THINGSPEAK_API_KEY, suhu, hum, status, lampu, status)
    kode, isi = http_get(url)
    print("ThingSpeak:", kode, isi)
    return kode == 200 and isi != "0"

AMAN = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.~"

def urlencode(teks):
    hasil = ""
    for b in teks.encode("utf-8"):
        c = chr(b)
        if c in AMAN:
            hasil += c
        else:
            hasil += "%{:02X}".format(b)
    return hasil

def kirim_telegram(pesan):
    url = "https://api.telegram.org/bot{}/sendMessage?chat_id={}&text={}".format(
        TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, urlencode(pesan))
    kode, isi = http_get(url)
    print("Telegram:", kode)
    return kode == 200

def pesan_normal(suhu, hum):
    return ("✅ KONDISI NORMAL\n"
            "Suhu: {:.1f} °C (batas {:.0f} °C)\n"
            "Kelembapan: {:.1f} % (batas {:.0f} %)\n"
            "Suhu dan kelembapan di bawah ambang batas.").format(
                suhu, BATAS_SUHU, hum, BATAS_HUM)

def pesan_alarm(suhu, hum):
    detail = ""
    if suhu >= BATAS_SUHU:
        detail += "Suhu melewati batas.\n"
    if hum >= BATAS_HUM:
        detail += "Kelembapan melewati batas.\n"
    return ("🚨 KONDISI ABNORMAL\n"
            "Suhu: {:.1f} °C (batas {:.0f} °C)\n"
            "Kelembapan: {:.1f} % (batas {:.0f} %)\n").format(
                suhu, BATAS_SUHU, hum, BATAS_HUM) + detail + "LED merah dan buzzer aktif."

# ================== LOOP UTAMA ==================
def jalankan():
    global baris_bawah
    tg_terakhir = None            # None = kirim Telegram segera saat program mulai
    ts_terakhir = time.ticks_add(time.ticks_ms(), -INTERVAL_THINGSPEAK * 1000)
    status_tg = None              # status terakhir yang berhasil dikirim ke Telegram
    sukses_terakhir = time.ticks_ms()

    while True:
        try:
            sensor.measure()
            suhu = sensor.temperature()
            hum = sensor.humidity()
        except OSError:
            print("Gagal baca DHT22")
            tunggu(2)
            continue

        # Logika ambang batas
        if suhu < BATAS_SUHU and hum < BATAS_HUM:
            led_hijau.value(1)
            led_merah.value(0)
            buzzer_off()
            status = "NORMAL"
        else:
            led_hijau.value(0)
            led_merah.value(1)
            buzzer_on()
            status = "ABNORMAL"

        # LCD: baris bawah suhu dan kelembapan (baris atas diurus core 1)
        baris_bawah = ("S:{:.1f}{}C H:{:.1f}%".format(suhu, chr(223), hum))
        print("Suhu: {:.1f} C | Hum: {:.1f} % | Status: {}".format(suhu, hum, status))

        # Pastikan WiFi tersambung
        if not wlan.isconnected():
            konek_wifi()

        now = time.ticks_ms()

        if wlan.isconnected():
            # Telegram: tiap INTERVAL_TELEGRAM detik, dan saat status berubah
            jatuh_tempo = (tg_terakhir is None or
                           time.ticks_diff(now, tg_terakhir) >= INTERVAL_TELEGRAM * 1000)
            berubah = KIRIM_SAAT_BERUBAH and status_tg is not None and status != status_tg
            if jatuh_tempo or berubah:
                tg_terakhir = time.ticks_ms()
                pesan = pesan_normal(suhu, hum) if status == "NORMAL" else pesan_alarm(suhu, hum)
                if kirim_telegram(pesan):
                    status_tg = status
                    sukses_terakhir = time.ticks_ms()

            # ThingSpeak
            if time.ticks_diff(time.ticks_ms(), ts_terakhir) >= INTERVAL_THINGSPEAK * 1000:
                ts_terakhir = time.ticks_ms()
                if kirim_thingspeak(suhu, hum, status):
                    sukses_terakhir = time.ticks_ms()

        # Restart otomatis jika terlalu lama tanpa pengiriman berhasil
        if time.ticks_diff(time.ticks_ms(), sukses_terakhir) > BATAS_TANPA_KONEKSI * 1000:
            print("Tidak ada koneksi berhasil terlalu lama, restart...")
            buzzer_off()
            time.sleep(1)
            machine.reset()

        tunggu(2)

try:
    jalankan()
except Exception as e:
    # KeyboardInterrupt (tombol Stop di Thonny) tidak tertangkap di sini
    print("Error tak terduga:", e)
    buzzer_off()
    time.sleep(5)
    machine.reset()
finally:
    lcd_aktif = False    # hentikan core 1 saat program dihentikan