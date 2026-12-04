from machine import Pin, PWM
from time import sleep

# LED pada GPIO15
led = PWM(Pin(15))

# Frekuensi PWM
led.freq(1000)

while True:
    
    # TERANG
    for duty in range(0, 65535, 500):
        led.duty_u16(duty)
        sleep(0.01)

    # Redup
    for duty in range(65535, -1, -500):
        led.duty_u16(duty)
        sleep(0.01)