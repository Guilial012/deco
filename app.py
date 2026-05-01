from flask import Flask, jsonify
from flask_cors import CORS
from flask_socketio import SocketIO
from zeroconf import Zeroconf, ServiceBrowser
import subprocess
import speedtest
import threading
import time
import socket

# ==========================
# INIT
# ==========================
app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# ==========================
# CONFIG
# ==========================
BASE_IP = "192.168.68."
EXTERNAL_IP = "8.8.8.8"

SCAN_INTERVAL = 15
SPEED_INTERVAL = 60

# ==========================
# STATE
# ==========================
lock = threading.Lock()

state = {
    "status": {},
    "speed": {},
    "devices": []
}

known_ips = set()
previous_devices = set()
history = []

device_cache = {}
mdns_cache = {}  # 🔥 novo

# ==========================
# VENDORS
# ==========================
VENDORS = {
    "8c-86-dd": "TP-Link",
    "7c-f6-66": "Samsung",
    "40-2f-86": "LG",
    "d4-43-8a": "Apple",
    "dc-97-e6": "Intel",
    "58-10-8c": "Xiaomi"
}

# ==========================
# mDNS LISTENER
# ==========================
class MDNSListener:
    def add_service(self, zeroconf, type_, name):
        try:
            info = zeroconf.get_service_info(type_, name)
            if info:
                ip = socket.inet_ntoa(info.addresses[0])
                clean = name.replace("._tcp.local.", "").replace("._udp.local.", "")
                mdns_cache[ip] = clean
                print(f"🌐 mDNS: {ip} → {clean}")
        except:
            pass

def start_mdns():
    zeroconf = Zeroconf()
    ServiceBrowser(zeroconf, "_services._dns-sd._udp.local.", MDNSListener())

# ==========================
# HELPERS
# ==========================
def identify_vendor(mac):
    prefix = mac.lower()[0:8]
    return next((v for k, v in VENDORS.items() if prefix.startswith(k)), "Desconhecido")

def identify_type(vendor):
    if vendor in ["Apple", "Samsung", "Xiaomi"]:
        return "Mobile"
    if vendor in ["Intel"]:
        return "PC"
    if vendor in ["TP-Link"]:
        return "Network"
    return "Unknown"

def clean_name(name):
    if not name:
        return None
    return name.replace(".local", "").replace("-", " ").title()

def get_hostname(ip):
    try:
        return clean_name(socket.gethostbyaddr(ip)[0])
    except:
        return None

def resolve_name(ip, mac):
    # 1. cache
    if mac in device_cache:
        return device_cache[mac]["name"]

    # 2. mDNS (🔥 prioridade alta)
    if ip in mdns_cache:
        name = clean_name(mdns_cache[ip])
        source = "mDNS"

    # 3. DNS reverso
    else:
        name = get_hostname(ip)
        source = "DNS"

    # 4. fallback
    if not name:
        vendor = identify_vendor(mac)
        name = f"{vendor} ({ip})"
        source = "Fallback"

    device_cache[mac] = {
        "name": name,
        "vendor": identify_vendor(mac),
        "type": identify_type(identify_vendor(mac)),
        "source": source
    }

    return name

# ==========================
# NETWORK
# ==========================
def ping(ip):
    try:
        return subprocess.run(
            ["ping", "-n", "1", "-w", "300", ip],
            stdout=subprocess.DEVNULL
        ).returncode == 0
    except:
        return False

def smart_scan():
    active = []
    targets = set(known_ips)
    targets.add(BASE_IP + "1")

    for ip in targets:
        if ping(ip):
            active.append(ip)

    return active

def full_scan():
    active = []
    for i in range(1, 255):
        ip = BASE_IP + str(i)
        if ping(ip):
            active.append(ip)
    return active

# ==========================
# DEVICES
# ==========================
def get_devices():
    devices = []

    try:
        active_ips = smart_scan() if known_ips else full_scan()

        for ip in active_ips:
            known_ips.add(ip)

        subprocess.run("arp -a", shell=True)
        output = subprocess.check_output("arp -a", shell=True).decode("latin-1")

        for line in output.split("\n"):
            if "Interface" in line or "Internet Address" in line:
                continue

            parts = line.split()

            if len(parts) >= 2:
                ip, mac = parts[0], parts[1]

                if ip in active_ips:
                    name = resolve_name(ip, mac)
                    meta = device_cache[mac]

                    devices.append({
                        "name": name,
                        "ip": ip,
                        "mac": mac,
                        "vendor": meta["vendor"],
                        "type": meta["type"],
                        "source": meta["source"],
                        "status": "Online"
                    })

    except Exception as e:
        print("Erro devices:", e)

    return devices

# ==========================
# STATUS / SPEED
# ==========================
def get_status():
    online = ping(EXTERNAL_IP)
    return {
        "online": online,
        "latency": 10 if online else 0,
        "packet_loss": 0 if online else 100
    }

def get_speed():
    try:
        st = speedtest.Speedtest()
        st.get_best_server()
        return {
            "download": round(st.download() / 1_000_000, 2),
            "upload": round(st.upload() / 1_000_000, 2),
            "ping": round(st.results.ping, 2),
            "server": f"{st.results.server['sponsor']} - {st.results.server['name']}",
            "isp": st.results.client["isp"],
            "ip": st.results.client["ip"]
        }
    except:
        return {}

# ==========================
# ALERTAS
# ==========================
def detect_changes(devices):
    global previous_devices
    current = set(d["ip"] for d in devices)

    new = current - previous_devices
    gone = previous_devices - current

    previous_devices = current
    return new, gone

def log_event(type_, ip):
    history.append({
        "time": time.strftime("%H:%M:%S"),
        "type": type_,
        "ip": ip
    })
    if len(history) > 50:
        history.pop(0)

def send_alert(type_, ip):
    log_event(type_, ip)
    socketio.emit("alert", {
        "type": type_,
        "message": f"{'Novo dispositivo' if type_=='new' else 'Saiu'}: {ip}"
    })

# ==========================
# WORKERS
# ==========================
def scanner_loop():
    while True:
        devices = get_devices()
        new, gone = detect_changes(devices)

        for ip in new:
            send_alert("new", ip)

        for ip in gone:
            send_alert("gone", ip)

        with lock:
            state["devices"] = devices
            state["status"] = get_status()

        time.sleep(SCAN_INTERVAL)

def speed_loop():
    while True:
        with lock:
            state["speed"] = get_speed()
        time.sleep(SPEED_INTERVAL)

# ==========================
# API
# ==========================
@app.route("/status")
def status():
    with lock:
        return jsonify(state["status"])

@app.route("/speed")
def speed():
    with lock:
        return jsonify(state["speed"])

@app.route("/devices")
def devices():
    with lock:
        return jsonify(state["devices"])

@app.route("/history")
def get_history():
    return jsonify(history)

# ==========================
# START
# ==========================
if __name__ == "__main__":
    threading.Thread(target=scanner_loop, daemon=True).start()
    threading.Thread(target=speed_loop, daemon=True).start()
    threading.Thread(target=start_mdns, daemon=True).start()

    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
