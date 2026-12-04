from machine import Pin
from time import sleep, ticks_ms, ticks_diff

# Inisialisasi LED
led_pins = [15, 14, 13, 12]
leds = [Pin(pin, Pin.OUT) for pin in led_pins]

# Inisialisasi Tombol
btn_on = Pin(16, Pin.IN, Pin.PULL_DOWN)   # GP16 -> 3V3 (Start)
btn_off = Pin(17, Pin.IN, Pin.PULL_UP)    # GP17 -> GND (Stop)

is_running = False
last_press_on = 0
last_press_off = 0

def on_handler(pin: Pin) -> None:
    """Mengaktifkan running LED."""
    global is_running, last_press_on
    now = ticks_ms()
    if ticks_diff(now, last_press_on) > 200:
        is_running = True
        last_press_on = now

def off_handler(pin: Pin) -> None:
    """Mematikan running LED dan mereset status."""
    global is_running, last_press_off
    now = ticks_ms()
    if ticks_diff(now, last_press_off) > 200:
        is_running = False
        last_press_off = now

# Pasang interrupt handler
btn_on.irq(trigger=Pin.IRQ_RISING, handler=on_handler)
btn_off.irq(trigger=Pin.IRQ_FALLING, handler=off_handler)

while True:
    if is_running:
        for led in leds:
            if not is_running:
                break
            led.value(1)
            sleep(0.3)
            led.value(0)
    else:
        # Pastikan seluruh LED mati ketika dihentikan
        for led in leds:
            led.value(0)
        sleep(0.05)