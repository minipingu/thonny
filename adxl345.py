from machine import I2C
import time
import ustruct

# Register ADXL345
DATA_FORMAT = 0x31
BW_RATE  = 0x2C
POWER_CTL = 0x2D
INT_ENABLE = 0x2E
OFSX = 0x1E
OFSY = 0x1F
OFSZ = 0x20
DATAX0 = 0x32  # start register untuk X-axis

# Konstanta gravitasi bumi
G = 9.80665

# Sensitivitas full-resolution ±16g: 1 LSB = 3.9 mg
LSB_TO_G = 0.0039  # g per LSB

class ADXL345:
    def __init__(self, i2c):
        """
        i2c: instance I2C dari machine.I2C
        """
        self.i2c = i2c

        # Scan I2C
        devices = self.i2c.scan()
        if not devices:
            raise Exception("Tidak ada perangkat I2C ditemukan!")

        # Cari ADXL345 (Device ID = 0xE5)
        self.slvAddr = None
        for addr in devices:
            try:
                buf = self.i2c.readfrom_mem(addr, 0x00, 1)
                if buf[0] == 0xE5:
                    self.slvAddr = addr
                    break
            except:
                continue
        if self.slvAddr is None:
            raise Exception("ADXL345 tidak ditemukan di I2C bus!")
        print(f"ADXL345 ditemukan di alamat 0x{self.slvAddr:02X}")

        # Inisialisasi sensor
        self.writeByte(DATA_FORMAT, 0x0B)  # full-res ±16g
        self.writeByte(BW_RATE, 0x0A)      # 100Hz
        self.writeByte(INT_ENABLE, 0x00)   # no interrupt
        self.writeByte(OFSX, 0x00)
        self.writeByte(OFSY, 0x00)
        self.writeByte(OFSZ, 0x00)
        self.writeByte(POWER_CTL, 0x08)    # Measure mode
        time.sleep(0.1)

    def writeByte(self, addr, data):
        self.i2c.writeto_mem(self.slvAddr, addr, bytearray([data]))

    def readXYZ(self):
        # Baca 6 byte sekaligus
        buf = self.i2c.readfrom_mem(self.slvAddr, DATAX0, 6)
        x_raw, y_raw, z_raw = ustruct.unpack('<hhh', buf)

        # Konversi ke g
        x_g = x_raw * LSB_TO_G
        y_g = y_raw * LSB_TO_G
        z_g = z_raw * LSB_TO_G

        # Konversi ke m/s²
        x = x_g * G
        y = y_g * G
        z = z_g * G

        return x, y, z
