import os
from flask import Flask, request, jsonify

app = Flask(__name__)
data = {"temperature": "waiting"}

PAGE = """
<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Machine Monitor</title>
<body style="font-family:sans-serif;text-align:center;padding:2em">
<h1>Glass Filling and Sealing Monitor</h1>
<h2 id="out">Loading...</h2>
<script>
setInterval(async () => {
  const d = await (await fetch('/data')).json();
  const unit = typeof d.temperature === 'number' ? ' °C' : '';
  document.getElementById('out').textContent = 'Temperature: ' + d.temperature + unit;
}, 2000);
</script>
"""

@app.route("/")
def home():
    return PAGE

@app.route("/data")
def get_data():
    return jsonify(data)

@app.route("/update", methods=["POST"])
def update():
    key = os.environ.get("API_KEY")
    if not key or request.headers.get("X-Key") != key:
        return "Forbidden", 403
    data.update(request.get_json())
    return "OK"
