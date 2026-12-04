from machine import Pin 
from time import sleep
import time

#inisialisasi pin

led_pins = [15,14,13,12]
leds = [Pin(pin, Pin.OUT) for pin in led_pins]
button = Pin(16,Pin.IN, Pin.PULL_DOWN)

while True:
    if button.value() == 1:
        # Tombol ditekan: running LED
        for led in leds:
            led.value(1)
            sleep(0.3)
            led.value(0)
    else:
        # Tombol dilepas: matikan semua LED
        for led in leds:
            led.value(0)
        sleep(0.05)