import spidev, time, requests, threading, serial
from gpiozero import DigitalInputDevice

site = input("Website address: ").strip().rstrip("/")
key = input("API_KEY password: ").strip()

spi = spidev.SpiDev()
spi.open(0, 0)
spi.max_speed_hz = 1000000
spi.mode = 0

# Vibration sensor DO on GPIO16 (pin 36). Count every signal change.
changes = 0
def shake():
    global changes
    changes += 1

vib = DigitalInputDevice(16, pull_up=None, active_state=True)
vib.when_activated = shake
vib.when_deactivated = shake

# TDS value comes from the Arduino Nano over USB
tds, tds_time = None, 0
def read_nano():
    global tds, tds_time
    while True:
        try:
            with serial.Serial("/dev/ttyUSB0", 9600, timeout=2) as nano:
                while True:
                    line = nano.readline().decode(errors="ignore").strip()
                    if line.isdigit():
                        tds, tds_time = int(line), time.time()
        except (serial.SerialException, OSError):
            time.sleep(2)  # Nano unplugged, try again

threading.Thread(target=read_nano, daemon=True).start()

while True:
    high, low = spi.readbytes(2)
    value = (high << 8) | low
    temp = "sensor not connected" if value & 0x4 else (value >> 3) * 0.25
    vibration = f"Detected ({changes})" if changes else "None"
    changes = 0
    water = tds if time.time() - tds_time < 5 else None
    try:
        r = requests.post(site + "/update",
                          json={"temperature": temp, "vibration": vibration, "tds": water},
                          headers={"X-Key": key}, timeout=90)
        print(temp, "Vibration:", vibration, "TDS:", water, "Sent:", r.status_code)
    except requests.RequestException as e:
        print(e)
    time.sleep(1)
