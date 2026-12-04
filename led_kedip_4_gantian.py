from machine import Pin 
from time import sleep

led_pins = [15,14,13,12]
leds = [Pin(pin, Pin.OUT) for pin in led_pins]

while True:
    for led in leds:
        led.value(1)
        sleep(0.3)
        led.value(0)