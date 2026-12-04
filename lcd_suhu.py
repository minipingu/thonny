import time
from machine import I2C, Pin
import ds18x20
import onewire


class I2cLcd:
    """Driver LCD 16x2 I2C (PCF8574) mandiri."""

    def __init__(self, i2c: I2C, i2c_addr: int = 0x27):
        self.i2c: I2C = i2c
        self.i2c_addr: int = i2c_addr
        self.backlight: int = 0x08

        time.sleep_ms(50)
        for cmd in (0x03, 0x03, 0x03, 0x02):
            self._write_nibble(cmd << 4)
            time.sleep_ms(5)

        self.command(0x28)  # 2 baris, matriks 5x8
        self.command(0x0C)  # Display ON
        self.clear()
        self.command(0x06)  # Auto increment

    def _write_nibble(self, nibble: int) -> None:
        byte = (nibble & 0xF0) | self.backlight
        self.i2c.writeto(self.i2c_addr, bytes([byte | 0x04, byte & ~0x04]))

    def _write_byte(self, val: int, mode: int) -> None:
        high = (val & 0xF0) | self.backlight | mode
        low = ((val << 4) & 0xF0) | self.backlight | mode
        self.i2c.writeto(
            self.i2c_addr,
            bytes([high | 0x04, high & ~0x04, low | 0x04, low & ~0x04]),
        )

    def command(self, cmd: int) -> None:
        self._write_byte(cmd, 0)
        if cmd <= 2:
            time.sleep_ms(2)

    def clear(self) -> None:
        self.command(0x01)
        time.sleep_ms(2)

    def move_to(self, col: int, row: int) -> None:
        addr = col + (0x40 if row > 0 else 0)
        self.command(0x80 | addr)

    def putstr(self, text: str) -> None:
        for char in text:
            self._write_byte(ord(char), 1)


def main() -> None:
    # GP0 = SDA, GP1 = SCL
    i2c = I2C(0, sda=Pin(0), scl=Pin(1), freq=100000)
    lcd = I2cLcd(i2c, i2c_addr=0x27)

    # GP16 = Pin Data DS18B20
    ds_sensor = ds18x20.DS18X20(onewire.OneWire(Pin(16)))

    lcd.move_to(0, 0)
    lcd.putstr("Pico Inisialisasi")
    time.sleep(1)
    lcd.clear()

    while True:
        roms = ds_sensor.scan()
        if not roms:
            lcd.move_to(0, 0)
            lcd.putstr("Status: ERROR   ")
            lcd.move_to(0, 1)
            lcd.putstr("Sensor Terputus ")
            print("[ERROR] Sensor DS18B20 tidak terdeteksi!")
            time.sleep(1)
            continue

        ds_sensor.convert_temp()
        time.sleep_ms(750)

        temp_c: float = ds_sensor.read_temp(roms[0])

        lcd.move_to(0, 0)
        lcd.putstr("Monitoring Suhu ")
        lcd.move_to(0, 1)
        lcd.putstr(f"Suhu: {temp_c:.1f}{chr(0xDF)}C    ")

        print(f"Suhu: {temp_c:.2f} °C")
        time.sleep(1)


if __name__ == "__main__":
    main()