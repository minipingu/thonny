from machine import Pin
from time import sleep, ticks_ms, ticks_diff

# Inisialisasi pin
led_pins = [15, 14, 13, 12]
leds = [Pin(pin, Pin.OUT) for pin in led_pins]
button = Pin(16, Pin.IN, Pin.PULL_DOWN)

is_running = False
last_press_time = 0

def button_handler(pin: Pin) -> None:
    """Mengubah state toggle saat tombol ditekan (dengan debounce 250ms)."""
    global is_running, last_press_time
    now = ticks_ms()
    if ticks_diff(now, last_press_time) > 250:
        is_running = not is_running
        last_press_time = now

# Pasang interrupt pada transisi LOW -> HIGH
button.irq(trigger=Pin.IRQ_RISING, handler=button_handler)

while True:
    if is_running:
        for led in leds:
            if not is_running:
                break
            led.value(1)
            sleep(0.3)
            led.value(0)
    else:
        # Matikan seluruh LED saat toggle OFF
        for led in leds:
            led.value(0)
        sleep(0.05)