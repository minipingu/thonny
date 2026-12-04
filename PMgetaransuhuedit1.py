from machine import Pin, I2C
import time
import machine
import onewire
import ds18x20
import ubinascii
import math
import adxl345
from umqtt.simple import MQTTClient
import network
import ujson as json
from lcd_api import LcdApi
from i2c_lcd import I2cLcd

# ------------------------------
# KONFIGURASI
# ------------------------------
WIFI_SSID = "BBPVP_BEKASI_IDB"
WIFI_PASS = "bbpvp2025"
THINGSBOARD_HOST = "demo.thingsboard.io"
ACCESS_TOKEN = "GcNQddqFbnbhUhzdfY2U"

SAMPLE_RATE = 200
N = 128
TEMP_THRESHOLD = 70.0
RMS_THRESHOLD = 5.0
PEAK_THRESHOLD = 10.0
TARGET_FREQS = [5, 10, 20, 30, 40, 50, 60, 100]
SMOOTH_ALPHA = 0.2

# ------------------------------
# WI-FI
# ------------------------------
def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        print("🔌 Menghubungkan ke Wi-Fi...")
        wlan.connect(WIFI_SSID, WIFI_PASS)
        retry = 0
        while not wlan.isconnected() and retry < 20:
            print(".", end="")
            time.sleep(0.5)
            retry += 1
    if wlan.isconnected():
        print("\n✅ Wi-Fi terhubung:", wlan.ifconfig())
    else:
        print("\n❌ Wi-Fi gagal terhubung.")
    return wlan

wlan = connect_wifi()

# ------------------------------
# I2C
# ------------------------------
i2c_sensor = I2C(1, scl=Pin(3), sda=Pin(2), freq=400000)
i2c_lcd = I2C(0, scl=Pin(1), sda=Pin(0), freq=400000)

# ------------------------------
# ADXL345
# ------------------------------
sensor = adxl345.ADXL345(i2c_sensor)
print("✅ ADXL345 siap")

# ------------------------------
# LCD
# ------------------------------
I2C_ADDRS = [0x27, 0x3F]
lcd = None
for addr in I2C_ADDRS:
    try:
        lcd = I2cLcd(i2c_lcd, addr, 2, 16)
        print(f"✅ LCD ditemukan di alamat 0x{addr:02X}")
        break
    except Exception:
        pass
if not lcd:
    raise RuntimeError("❌ Tidak ada LCD terdeteksi")
lcd.putstr("WiFi Connecting...")

# ------------------------------
# DS18B20
# ------------------------------
datapin = Pin(4)
ow = onewire.OneWire(datapin)
ds = ds18x20.DS18X20(ow)
roms = ds.scan()
if not roms:
    raise RuntimeError("❌ Tidak ada sensor DS18B20")
print("✅ Sensor DS18B20 terdeteksi:", roms)
lcd.clear()
lcd.putstr("Sensor OK")

# ------------------------------
# BUZZER
# ------------------------------
BUZZER_PIN = 5
buzzer = Pin(BUZZER_PIN, Pin.OUT)
buzzer.value(0)

# ------------------------------
# MQTT
# ------------------------------
def connect_mqtt():
    client = MQTTClient(
        client_id="pico_w",
        server=THINGSBOARD_HOST,
        user=ACCESS_TOKEN,
        password="",
        port=1883
    )
    try:
        client.connect()
        print("✅ MQTT terhubung ke ThingsBoard")
        lcd.move_to(0, 1)
        lcd.putstr("MQTT Connected ")
        return client
    except Exception as e:
        print("❌ Gagal konek MQTT:", e)
        lcd.move_to(0, 1)
        lcd.putstr("MQTT Failed    ")
        return None

client = connect_mqtt()

# ------------------------------
# Fungsi RMS & Peak
# ------------------------------
def calc_rms_peak(samples):
    mean_val = sum(samples)/len(samples)
    centered = [x - mean_val for x in samples]
    rms = (sum([x**2 for x in centered])/len(centered))**0.5
    peak = max([abs(x) for x in centered])
    return rms, peak, centered

# ------------------------------
# Fungsi Goertzel
# ------------------------------
def goertzel(samples, sample_rate, target_freq):
    N = len(samples)
    k = int(0.5 + (N * target_freq) / sample_rate)
    omega = 2.0 * math.pi * k / N
    coeff = 2.0 * math.cos(omega)
    s_prev = 0.0
    s_prev2 = 0.0
    for sample in samples:
        s = sample + coeff * s_prev - s_prev2
        s_prev2 = s_prev
        s_prev = s
    power = s_prev2**2 + s_prev**2 - coeff * s_prev * s_prev2
    return power**0.5

# ------------------------------
# Variabel smoothing
# ------------------------------
last_dom_freq = 0.0
last_dom_amp = 0.0
last_rms_total = 0.0
last_peak_total = 0.0

# ------------------------------
# Cek koneksi Wi-Fi & MQTT
# ------------------------------
def check_connections():
    global wlan, client
    if not wlan.isconnected():
        print("⚠️ Wi-Fi putus, mencoba reconnect...")
        lcd.move_to(0, 1)
        lcd.putstr("WiFi Reconnect..")
        wlan = connect_wifi()
        time.sleep(2)
    if client is None:
        print("⚠️ MQTT tidak aktif, reconnect...")
        client = connect_mqtt()
        time.sleep(2)

# ------------------------------
# LOOP UTAMA
# ------------------------------
try:
    lcd.clear()
    lcd.putstr("T:--.- RMSv:--.-")
    lcd.move_to(0, 1)
    lcd.putstr("Status: NORMAL  ")

    while True:
        check_connections()

        # Ambil sampel getaran
        samples_x, samples_y, samples_z = [], [], []
        t0 = time.ticks_ms()
        for _ in range(N):
            x, y, z = sensor.readXYZ()
            samples_x.append(x)
            samples_y.append(y)
            samples_z.append(z)
            time.sleep(1.0 / SAMPLE_RATE)
        t1 = time.ticks_ms()

        # RMS & Peak
        rms_x, peak_x, cx = calc_rms_peak(samples_x)
        rms_y, peak_y, cy = calc_rms_peak(samples_y)
        rms_z, peak_z, cz = calc_rms_peak(samples_z)
        rms_total = (rms_x**2 + rms_y**2 + rms_z**2)**0.5
        peak_total = max(peak_x, peak_y, peak_z)

        # Smoothing
        rms_total = SMOOTH_ALPHA*rms_total + (1-SMOOTH_ALPHA)*last_rms_total
        peak_total = SMOOTH_ALPHA*peak_total + (1-SMOOTH_ALPHA)*last_peak_total
        last_rms_total = rms_total
        last_peak_total = peak_total

        # Magnitude gabungan
        mag_total = [math.sqrt(cx[i]**2 + cy[i]**2 + cz[i]**2) for i in range(N)]

        # Frekuensi dominan
        dom_freq = 0
        dom_amp = 0
        for f in TARGET_FREQS:
            amp = goertzel(mag_total, SAMPLE_RATE, f)
            if amp > dom_amp:
                dom_amp = amp
                dom_freq = f

        dom_freq = SMOOTH_ALPHA*dom_freq + (1-SMOOTH_ALPHA)*last_dom_freq
        dom_amp = SMOOTH_ALPHA*dom_amp + (1-SMOOTH_ALPHA)*last_dom_amp
        last_dom_freq = dom_freq
        last_dom_amp = dom_amp

        # Baca suhu
        ds.convert_temp()
        time.sleep_ms(188)
        suhu = None
        for rom in roms:
            suhu = ds.read_temp(rom)
        if suhu is None:
            lcd.move_to(0,0)
            lcd.putstr("Error read temp")
            suhu = 0.0

        lcd.move_to(0, 0)
        lcd.putstr("T:{:4.1f}C RMSv:{:3.1f}".format(suhu, rms_total))

        # Telemetry payload
        telemetry_payload = {
            "rms_x": round(rms_x,3),
            "rms_y": round(rms_y,3),
            "rms_z": round(rms_z,3),
            "rms_total": round(rms_total,3),
            "peak_x": round(peak_x,3),
            "peak_y": round(peak_y,3),
            "peak_z": round(peak_z,3),
            "peak_total": round(peak_total,3),
            "dominant_freq": round(dom_freq,2),
            "dominant_amp": round(dom_amp,3),
            "temperature": round(suhu,2)
        }

        # Kirim ke ThingsBoard
        try:
            client.publish("v1/devices/me/telemetry", json.dumps(telemetry_payload))
            print("Data terkirim:", telemetry_payload)
        except Exception as e:
            print("⚠️ Gagal kirim MQTT:", e)
            client = None
            continue

        # ALERT atau ALARM
        vib_alert = rms_total > RMS_THRESHOLD or peak_total > PEAK_THRESHOLD
        temp_alert = suhu > TEMP_THRESHOLD
        alert_msg = "NORMAL"

        if vib_alert:
            buzzer.value(1)
            time.sleep(0.2)
            buzzer.value(0)
            lcd.move_to(0,1)
            lcd.putstr("GETAR ABNORMAL  ")
            alert_msg = "GETARAN ABNORMAL!"

        if temp_alert:
            buzzer.value(1)
            time.sleep(0.2)
            buzzer.value(0)
            lcd.move_to(0,1)
            lcd.putstr("SUHU TINGGI   ")
            alert_msg = "SUHU TINGGI!"
        elif not vib_alert:
            lcd.move_to(0,1)
            lcd.putstr("Status: NORMAL  ")
            buzzer.value(0)

        # Kirim status alert
        attr_payload = {
            "alert_status": vib_alert or temp_alert,
            "alert_message": alert_msg
        }
        try:
            client.publish("v1/devices/me/attributes", json.dumps(attr_payload))
        except Exception as e:
            print("⚠️ Gagal kirim atribut:", e)
            client = None

        time.sleep(0.05)

except KeyboardInterrupt:
    lcd.clear()
    lcd.putstr("Program Stop")

finally:
    if client:
        client.disconnect()
    lcd.clear()
    lcd.putstr("MQTT Closed")
