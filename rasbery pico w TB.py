import network
import time
import onewire
import ds18x20
import urequests
from machine import Pin


# =========================================================
# KONFIGURASI WIFI
# =========================================================

WIFI_SSID = "iot_bbpvp"
WIFI_PASSWORD = "Guntur01!"


# =========================================================
# KONFIGURASI THINGSBOARD
# =========================================================

# Alamat server ThingsBoard
THINGSBOARD_HOST = "https://eu.thingsboard.cloud"
# Access Token device ThingsBoard
THINGSBOARD_TOKEN = "KJ32DeCaYlmBj8NuU1s2"

# Endpoint HTTP telemetry ThingsBoard
THINGSBOARD_URL = (
    THINGSBOARD_HOST
    + "/api/v1/"
    + THINGSBOARD_TOKEN
    + "/telemetry"
)


# =========================================================
# KONFIGURASI DS18B20
# =========================================================

DS18B20_PIN = 15

ds_pin = Pin(DS18B20_PIN)

ds_sensor = ds18x20.DS18X20(
    onewire.OneWire(ds_pin)
)

roms = ds_sensor.scan()

print("DS18B20 terdeteksi:", roms)


if not roms:
    print("ERROR: DS18B20 tidak terdeteksi!")

    while True:
        time.sleep(1)


# =========================================================
# CONNECT WIFI
# =========================================================

def connect_wifi():

    wlan = network.WLAN(network.STA_IF)

    wlan.active(True)

    if not wlan.isconnected():

        print("Menghubungkan ke WiFi...")

        wlan.connect(
            WIFI_SSID,
            WIFI_PASSWORD
        )

        timeout = 20

        while not wlan.isconnected() and timeout > 0:

            print(".", end="")

            time.sleep(1)

            timeout -= 1

        print()

    if wlan.isconnected():

        print("WiFi berhasil terhubung!")

        print(
            "IP Address:",
            wlan.ifconfig()[0]
        )

    else:

        print("Gagal terhubung ke WiFi!")


    return wlan


# =========================================================
# BACA SUHU DS18B20
# =========================================================

def read_temperature():

    # Mulai konversi suhu
    ds_sensor.convert_temp()

    # Tunggu proses konversi
    time.sleep_ms(750)

    # Baca sensor pertama
    temperature = ds_sensor.read_temp(
        roms[0]
    )

    return temperature


# =========================================================
# KIRIM DATA KE THINGSBOARD
# =========================================================

def send_to_thingsboard(temperature):

    # Data telemetry
    payload = {
        "temperature": temperature
    }

    print("Mengirim data:")
    print(payload)

    try:

        response = urequests.post(
            THINGSBOARD_URL,
            json=payload
        )

        print(
            "HTTP Status:",
            response.status_code
        )

        print(
            "Response:",
            response.text
        )

        response.close()

        return True

    except Exception as e:

        print(
            "Gagal mengirim data:",
            e
        )

        return False


# =========================================================
# PROGRAM UTAMA
# =========================================================

print()
print("==============================")
print("PICO W DS18B20 THINGSBOARD")
print("HTTP REST API")
print("==============================")
print()


# Connect WiFi
wlan = connect_wifi()


# Loop utama
while True:

    try:

        # Pastikan WiFi masih terhubung
        if not wlan.isconnected():

            print("WiFi terputus!")

            wlan = connect_wifi()


        # Baca suhu
        temperature = read_temperature()

        print(
            "Suhu:",
            temperature,
            "°C"
        )


        # Kirim ke ThingsBoard
        send_to_thingsboard(
            temperature
        )


        print(
            "Menunggu 10 detik..."
        )

        print("------------------------------")


        # Interval pengiriman
        time.sleep(10)


    except Exception as e:

        print(
            "ERROR:",
            e
        )

        time.sleep(5)
