import spidev, time, requests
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

while True:
    high, low = spi.readbytes(2)
    value = (high << 8) | low
    temp = "sensor not connected" if value & 0x4 else (value >> 3) * 0.25
    vibration = f"Detected ({changes})" if changes else "None"
    changes = 0
    try:
        r = requests.post(site + "/update",
                          json={"temperature": temp, "vibration": vibration},
                          headers={"X-Key": key}, timeout=90)
        print(temp, "Vibration:", vibration, "Sent:", r.status_code)
    except requests.RequestException as e:
        print(e)
    time.sleep(5)
