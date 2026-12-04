import network
import time
import gc
import urequests
from machine import Pin, I2C, PWM
import dht

# ================== KONFIGURASI ==================
WIFI_SSID = "apasih"
WIFI_PASS = "1234567890"

THINGSPEAK_API_KEY = "WAOFBE6IYPXQO76P"
THINGSPEAK_URL = "http://api.thingspeak.com/update"

TELEGRAM_TOKEN = "9207450194:AAGEeA6BnaaylO2xqO-NsQL8ocjYsE8TKmw"
TELEGRAM_CHAT_ID = "1195411353"

BATAS_SUHU = 32.0              # °C
BATAS_HUM = 70.0               # %
INTERVAL_KIRIM = 20            # detik, interval kirim ke ThingSpeak
INTERVAL_ULANG = 300           # detik, pengingat saat alarm masih aktif
JEDA_COBA_ULANG = 10           # detik, jeda sebelum mengulang Telegram yang gagal

# ================== PIN ==================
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

# ================== DRIVER LCD I2C 16x2 ==================
class LCD:
    def __init__(self, i2c, addr=0x27):
        self.i2c = i2c
        self.addr = addr
        self.bl = 0x08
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
        self.cmd(0x80 | (0x40 if baris else 0x00))
        teks = (teks + " " * 16)[:16]
        for ch in teks:
            self._send(ord(ch), 1)

# ================== INISIALISASI LCD (AMAN) ==================
lcd = None
try:
    time.sleep(1)
    perangkat = i2c.scan()
    print("Perangkat I2C:", [hex(a) for a in perangkat])
    if 0x27 in perangkat:
        alamat_lcd = 0x27
    elif 0x3F in perangkat:
        alamat_lcd = 0x3F
    else:
        alamat_lcd = None
        print("LCD tidak terdeteksi, program jalan tanpa LCD")
    if alamat_lcd:
        lcd = LCD(i2c, alamat_lcd)
except OSError as e:
    lcd = None
    print("Gagal inisialisasi LCD, program jalan tanpa LCD:", e)

def lcd_tulis(teks, baris):
    if lcd is None:
        return
    try:
        lcd.tulis(teks, baris)
    except OSError:
        print("LCD error sesaat")

# ================== WIFI ==================
wlan = network.WLAN(network.STA_IF)

def konek_wifi():
    wlan.active(True)
    if not wlan.isconnected():
        lcd_tulis("Menghubungkan...", 0)
        lcd_tulis("WiFi", 1)
        wlan.connect(WIFI_SSID, WIFI_PASS)
        t = 0
        while not wlan.isconnected() and t < 20:
            time.sleep(1)
            t += 1
    return wlan.isconnected()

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

# ================== HTTP GET DENGAN RETRY ==================
def http_get(url, percobaan=3):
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
            time.sleep(2)
            if i >= 1:
                reset_wifi()
    return None, None

# ================== THINGSPEAK ==================
def kirim_thingspeak(suhu, hum, status):
    url = "{}?api_key={}&field1={}&field2={}&field3={}".format(
        THINGSPEAK_URL, THINGSPEAK_API_KEY, suhu, hum, status)
    kode, isi = http_get(url)
    print("ThingSpeak:", kode, isi)
    return kode == 200

# ================== TELEGRAM ==================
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

def pesan_alarm(suhu, hum, ulang=False):
    judul = "🔔 PENGINGAT: MASIH DI ATAS AMBANG" if ulang else "🚨 PERINGATAN: MELEWATI AMBANG BATAS"
    detail = ""
    if suhu >= BATAS_SUHU:
        detail += "Suhu melewati batas.\n"
    if hum >= BATAS_HUM:
        detail += "Kelembapan melewati batas.\n"
    return (judul + "\n"
            "Suhu: {:.1f} °C (batas {:.0f} °C)\n"
            "Kelembapan: {:.1f} % (batas {:.0f} %)\n").format(
                suhu, BATAS_SUHU, hum, BATAS_HUM) + detail + "LED merah dan buzzer aktif."

# ================== LOOP UTAMA ==================
time.sleep(2)    # beri waktu DHT22 stabil sebelum pembacaan pertama

terakhir_kirim = time.time() - INTERVAL_KIRIM
status_notif = None        # status terakhir yang berhasil dinotifikasi
terakhir_notif = 0
terakhir_coba_tg = 0

while True:
    try:
        sensor.measure()
        suhu = sensor.temperature()
        hum = sensor.humidity()
    except OSError:
        print("Gagal baca DHT22")
        time.sleep(2)
        continue

    # Logika ambang batas
    if suhu < BATAS_SUHU and hum < BATAS_HUM:
        led_hijau.value(1)
        led_merah.value(0)
        buzzer_off()
        status = 0
    else:
        led_hijau.value(0)
        led_merah.value(1)
        buzzer_on()
        status = 1

    # LCD
    lcd_tulis("Suhu: {:.1f} {}C".format(suhu, chr(223)), 0)
    lcd_tulis("Hum : {:.1f} %".format(hum), 1)
    print("Suhu: {:.1f} C | Hum: {:.1f} % | Status: {}".format(suhu, hum, status))

    # Pastikan WiFi tersambung
    if not wlan.isconnected():
        konek_wifi()

    sekarang = time.time()

    # Notifikasi Telegram
    if wlan.isconnected() and sekarang - terakhir_coba_tg >= JEDA_COBA_ULANG:
        if status != status_notif:
            pesan = pesan_normal(suhu, hum) if status == 0 else pesan_alarm(suhu, hum)
            terakhir_coba_tg = time.time()
            if kirim_telegram(pesan):
                status_notif = status
                terakhir_notif = time.time()
        elif status == 1 and sekarang - terakhir_notif >= INTERVAL_ULANG:
            terakhir_coba_tg = time.time()
            if kirim_telegram(pesan_alarm(suhu, hum, ulang=True)):
                terakhir_notif = time.time()

    # ThingSpeak
    if wlan.isconnected() and time.time() - terakhir_kirim >= INTERVAL_KIRIM:
        terakhir_kirim = time.time()
        kirim_thingspeak(suhu, hum, status)

    time.sleep(2)