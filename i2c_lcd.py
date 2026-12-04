from lcd_api import LcdApi
from machine import I2C
import time

class I2cLcd(LcdApi):
    MASK_RS = 0x01
    MASK_RW = 0x02
    MASK_E = 0x04
    MASK_BACKLIGHT = 0x08

    def __init__(self, i2c, i2c_addr, num_lines, num_columns):
        self.i2c = i2c
        self.i2c_addr = i2c_addr
        self.num_lines = num_lines
        self.num_columns = num_columns
        self.backlight = self.MASK_BACKLIGHT
        self._init_lcd()
        super().__init__(num_lines, num_columns)

    def _write_byte(self, data):
        self.i2c.writeto(self.i2c_addr, bytes([data | self.backlight]))

    def _pulse_enable(self, data):
        self._write_byte(data | self.MASK_E)
        time.sleep_us(500)
        self._write_byte(data & ~self.MASK_E)
        time.sleep_us(100)

    def _send(self, data, mode):
        high = data & 0xF0
        low = (data << 4) & 0xF0
        self._write_4bits(high | mode)
        self._write_4bits(low | mode)

    def _write_4bits(self, data):
        self._write_byte(data)
        self._pulse_enable(data)

    def _init_lcd(self):
        time.sleep_ms(20)
        self._write_4bits(0x30)
        time.sleep_ms(5)
        self._write_4bits(0x30)
        time.sleep_us(200)
        self._write_4bits(0x30)
        self._write_4bits(0x20)  # 4-bit mode
        self.hal_write_command(0x28)
        self.hal_write_command(0x0C)
        self.hal_write_command(0x06)
        self.hal_write_command(0x01)
        time.sleep_ms(2)

    def hal_write_command(self, cmd):
        self._send(cmd, 0)

    def hal_write_data(self, data):
        self._send(data, self.MASK_RS)
