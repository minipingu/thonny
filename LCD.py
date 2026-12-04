from machine import Pin, I2C
from time import sleep

# Konfigurasi I2C
i2c = I2C(
    0,
    sda=Pin(0),
    scl=Pin(1),
    freq=100000
)

# Alamat LCD
LCD_ADDR = 0x27

# Mode LCD
LCD_BACKLIGHT = 0x08
ENABLE = 0x04
RS = 0x01


# Fungsi mengirim data ke LCD
def lcd_write(data):
    i2c.writeto(LCD_ADDR, bytes([data]))


# Fungsi mengirim enable pulse
def lcd_toggle(data):
    lcd_write(data | ENABLE)
    sleep(0.001)

    lcd_write(data & ~ENABLE)
    sleep(0.001)


# Mengirim 4 bit data
def lcd_write_four_bits(data):
    lcd_write(data | LCD_BACKLIGHT)
    lcd_toggle(data | LCD_BACKLIGHT)


# Mengirim perintah LCD
def lcd_command(command):

    high = command & 0xF0
    low = (command << 4) & 0xF0

    lcd_write_four_bits(high)
    lcd_write_four_bits(low)


# Mengirim karakter
def lcd_data(data):

    high = (data & 0xF0) | RS
    low = ((data << 4) & 0xF0) | RS

    lcd_write_four_bits(high)
    lcd_write_four_bits(low)


# Inisialisasi LCD
def lcd_init():

    sleep(0.05)

    lcd_command(0x33)
    lcd_command(0x32)

    # LCD 2 baris
    lcd_command(0x28)

    # Display ON
    lcd_command(0x0C)

    # Clear LCD
    lcd_command(0x01)

    # Entry mode
    lcd_command(0x06)

    sleep(0.05)


# Menampilkan teks
def lcd_putstr(text):

    for char in text:
        lcd_data(ord(char))


# Pindah posisi kursor
def lcd_move_to(col, row):

    if row == 0:
        address = 0x80 + col
    else:
        address = 0xC0 + col

    lcd_command(address)


# Bersihkan LCD
def lcd_clear():

    lcd_command(0x01)
    sleep(0.002)


# ==========================
# PROGRAM UTAMA
# ==========================

# Scan I2C
devices = i2c.scan()

print("I2C devices:", devices)

# Inisialisasi LCD
lcd_init()

# Tampilkan tulisan
lcd_move_to(0, 0)
lcd_putstr("Smart Manufacture")

lcd_move_to(0, 1)
lcd_putstr("NB5 belajar")

sleep(2)

lcd_clear()

lcd_move_to(0, 0)
lcd_putstr("Raspberry Pi")

lcd_move_to(0, 1)
lcd_putstr("Pico W")

while True:
    sleep(1)