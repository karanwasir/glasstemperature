import os, time
from flask import Flask, request, jsonify

app = Flask(__name__)
ONLINE = bool(os.environ.get("RENDER"))  # public site is view only

KEYS = ["running", "mode", "glasses", "per_minute", "heater_temp", "setpoint",
        "tds", "water_used", "motor_temp", "vibration"]
data = {k: None for k in KEYS}
last_update = 0
control = None  # set by pi.py

PAGE = """
<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Automatic Glass Filling and Sealing Machine</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;background:#eef2f4;color:#14232d}
header{background:#123c4a;color:#fff;padding:1em;text-align:center}
h1{font-size:1.4rem;margin:0}
main{display:grid;gap:1em;padding:1em;max-width:900px;margin:auto;
 grid-template-columns:repeat(auto-fit,minmax(260px,1fr))}
section{background:#fff;border-radius:8px;padding:1em;border-top:5px solid #2b7a8c}
h2{font-size:1.1rem;margin:0 0 .5em}
p{display:flex;justify-content:space-between;margin:.5em 0}
b{font-size:1.3rem}
button,input{font-size:1rem;padding:.6em 1em;margin:.2em;border-radius:6px;border:1px solid #889}
button{cursor:pointer;color:#fff;border:0;background:#2b7a8c}
button:disabled{opacity:.4;cursor:default}
.go{background:#1d7f3c}.halt{background:#b3261e}
input{width:6em}
</style>
<header><h1>Automatic Glass Filling and Sealing Machine</h1><div id="link">Connecting...</div></header>
<main>
<section><h2>Machine status</h2>
<p>Status <b id="running">--</b></p><p>Mode <b id="mode">--</b></p>
<button class="go" onclick="send('start')">Start</button>
<button class="halt" onclick="send('stop')">Stop</button><br>
<button onclick="send('mode','Auto')">Auto</button>
<button onclick="send('mode','Manual')">Manual</button>
<div id="note"></div></section>
<section><h2>Production</h2>
<p>Glasses packed <b id="glasses">--</b></p>
<p>Glasses per minute <b id="per_minute">--</b></p></section>
<section><h2>Heater</h2>
<p>Temperature (°C) <b id="heater_temp">--</b></p>
<p>Set temperature (°C) <b id="setpoint">--</b></p>
<input id="sp" type="number" min="0" max="250" placeholder="°C">
<button onclick="send('setpoint',sp.value)">Set</button></section>
<section><h2>Water</h2>
<p>TDS (ppm) <b id="tds">--</b></p>
<p>Water used (L) <b id="water_used">--</b></p></section>
<section><h2>Motor</h2>
<p>Temperature (°C) <b id="motor_temp">--</b></p>
<p>Vibration (mm/s) <b id="vibration">--</b></p></section>
</main>
<script>
const ONLINE = __ONLINE__;
if (ONLINE) {
  document.querySelectorAll('button,input').forEach(e => e.disabled = true);
  note.textContent = 'View only. Controls work on the local network.';
}
async function send(action, value) {
  const pin = prompt('Enter control PIN');
  if (!pin) return;
  const r = await fetch('/control', {method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({action, value, pin})});
  if (!r.ok) alert(await r.text());
}
async function refresh() {
  try {
    const d = await (await fetch('/data')).json();
    link.textContent = d.live ? 'Pi connected' : 'Pi offline';
    for (const k in d.values) {
      const el = document.getElementById(k);
      if (!el) continue;
      let v = d.live ? d.values[k] : null;
      if (k === 'running' && v !== null) v = v ? 'Running' : 'Stopped';
      el.textContent = v === null ? '--' : v;
    }
  } catch (e) { link.textContent = 'No connection'; }
}
setInterval(refresh, 2000);
</script>
"""

@app.route("/")
def home():
    return PAGE.replace("__ONLINE__", "true" if ONLINE else "false")

@app.route("/data")
def get_data():
    return jsonify(values=data, live=time.time() - last_update < 20)

@app.route("/update", methods=["POST"])
def update():
    global last_update
    key = os.environ.get("API_KEY")
    if not key or request.headers.get("X-Key") != key:
        return "Forbidden", 403
    new = request.get_json()
         if "temperature" in new:
        new["heater_temp"] = new["temperature"]
    data.update({k: new[k] for k in KEYS if k in new})
    last_update = time.time()
    return "OK"

@app.route("/control", methods=["POST"])
def do_control():
    if ONLINE or control is None:
        return "Controls work only on the local network", 403
    return control(request.get_json())
