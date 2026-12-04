from machine import Pin, PWM
import onewire
import ds18x20
import time

# DS18B20
dat = Pin(4)
ow = onewire.OneWire(dat)
ds = ds18x20.DS18X20(ow)

# BUZZER
buzzer = PWM(Pin(22))
buzzer.freq(1000)
buzzer.duty_u16(0)

roms = ds.scan()

if not roms:
    print("Sensor tidak ditemukan!")
else:
    print("Sensor ditemukan:", roms)

    BATAS_SUHU = 50 

    while True:
        ds.convert_temp()
        time.sleep_ms(750)

        for rom in roms:
            suhu = ds.read_temp(rom)
            print("Suhu:", suhu, "°C")

            if suhu > BATAS_SUHU:
                print("⚠️ Suhu tinggi! Buzzer ON")
                buzzer.duty_u16(30000)
            else:
                buzzer.duty_u16(0)

        time.sleep(2)