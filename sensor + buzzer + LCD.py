from machine import Pin, PWM, I2C
import onewire
import ds18x20
import time
from i2c_lcd import I2cLcd

# =========================
# ===== SETUP SENSOR ======
# =========================
dat = Pin(2)
ow = onewire.OneWire(dat)
ds = ds18x20.DS18X20(ow)

roms = ds.scan()

# =========================
# ===== SETUP BUZZER ======
# =========================
buzzer = PWM(Pin(16))
buzzer.freq(1000)
buzzer.duty_u16(0)

# =========================
# ===== SETUP LCD I2C =====
# =========================
i2c = I2C(0, scl=Pin(1), sda=Pin(0), freq=400000)

# Scan alamat I2C
devices = i2c.scan()
print("I2C ditemukan:", devices)

if not devices:
    raise Exception("LCD tidak ditemukan!")

I2C_ADDR = devices[0]  # otomatis ambil alamat pertama
lcd = I2cLcd(i2c, I2C_ADDR, 2, 16)

lcd.clear()
lcd.putstr("System Ready")
time.sleep(2)
lcd.clear()

# =========================
# ===== SIREN FUNCTION ====
# =========================
def bip_bip(buzzer):
    for _ in range(2):  # 2 kali bunyi
        buzzer.freq(1000)
        buzzer.duty_u16(40000)  # bunyi
        time.sleep(0.2)

        buzzer.duty_u16(0)      # mati
        time.sleep(0.2)

# =========================
# ===== MAIN PROGRAM ======
# =========================
BATAS_SUHU = 50  # suhu aman

if not roms:
    print("Sensor tidak ditemukan!")
    lcd.putstr("Sensor ERROR")
else:
    print("Sensor ditemukan:", roms)

    while True:
        ds.convert_temp()
        time.sleep_ms(750)

        for rom in roms:
            suhu = ds.read_temp(rom)

            if suhu is None:
                print("Gagal baca suhu")
                lcd.move_to(0, 0)
                lcd.putstr("Error baca     ")
                continue

            print("Suhu:", suhu, "C")

            # Tampilkan suhu
            lcd.move_to(0, 0)
            lcd.putstr("Suhu: {:.2f}C ".format(suhu))

            # Logika alarm
            if suhu > BATAS_SUHU:
                lcd.move_to(0, 1)
                lcd.putstr("ALARM ON       ")
                print("⚠️ Suhu tinggi!")
                bip_bip(buzzer)
            else:
                lcd.move_to(0, 1)
                lcd.putstr("Normal         ")
                buzzer.duty_u16(0)

        time.sleep(1)