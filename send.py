import spidev, time, requests, threading, serial
from gpiozero import DigitalInputDevice, DistanceSensor, OutputDevice
import app as web

TDS_FACTOR = 1.0  # meter reading / sensor reading
DETECT_CM = 8     # a glass closer than this is counted

site = input("Website address: ").strip().rstrip("/")
key = input("API_KEY password: ").strip()
PIN = input("Choose a control PIN: ").strip()
if not PIN:
    raise SystemExit("A PIN is required")

# Relays: IN1=Start (GPIO17), IN2=Stop (GPIO27), IN3=Auto (GPIO22)
ON_HIGH = False  # same setting that worked in relay_test.py
start_relay, stop_relay, auto_relay = [
    OutputDevice(p, active_high=ON_HIGH, initial_value=False) for p in (17, 27, 22)]
web.data.update(running=False, mode="Manual")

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
                        tds, tds_time = round(int(line) * TDS_FACTOR), time.time()
        except (serial.SerialException, OSError):
            time.sleep(2)  # Nano unplugged, try again

threading.Thread(target=read_nano, daemon=True).start()

# Ultrasonic sensor: Trig on GPIO5, Echo (through resistors) on GPIO6
total, times = 0, []
def count_glasses():
    global total
    sensor = DistanceSensor(echo=6, trigger=5, max_distance=1)
    present, hits = False, 0
    while True:
        cm = sensor.distance * 100
        changed = cm > DETECT_CM + 2 if present else cm < DETECT_CM
        hits = hits + 1 if changed else 0
        if hits >= 3:  # 3 matching readings in a row
            present, hits = not present, 0
            if present:
                total += 1
                times.append(time.time())
        time.sleep(0.1)

threading.Thread(target=count_glasses, daemon=True).start()

def pulse(relay):  # like pressing a push button
    relay.on()
    time.sleep(0.5)
    relay.off()

def control(msg):
    if msg.get("pin") != PIN:
        time.sleep(2)
        return "Wrong PIN", 403
    action, value = msg.get("action"), msg.get("value")
    if action == "start":
        pulse(start_relay)
        web.data["running"] = True
    elif action == "stop":
        pulse(stop_relay)
        web.data["running"] = False
    elif action == "mode" and value in ("Auto", "Manual"):
        auto_relay.value = value == "Auto"
        web.data["mode"] = value
    else:
        return "Not available yet", 400
    return "OK"

web.control = control
threading.Thread(target=web.app.run, kwargs={"host": "0.0.0.0", "port": 5000},
                 daemon=True).start()

while True:
    high, low = spi.readbytes(2)
    value = (high << 8) | low
    temp = "sensor not connected" if value & 0x4 else (value >> 3) * 0.25
    vibration = f"Detected ({changes})" if changes else "None"
    changes = 0
    water = tds if time.time() - tds_time < 5 else None
    per_minute = len([t for t in times if time.time() - t < 60])
    reading = {"heater_temp": None if value & 0x4 else temp,
               "vibration": vibration, "tds": water,
               "glasses": total, "per_minute": per_minute}
    web.data.update(reading)
    web.last_update = time.time()
    try:
        r = requests.post(site + "/update", json=web.data,
                          headers={"X-Key": key}, timeout=90)
        print(temp, "Vibration:", vibration, "TDS:", water, "Glasses:", total, "Sent:", r.status_code)
    except requests.RequestException as e:
        print(e)
    time.sleep(1)
