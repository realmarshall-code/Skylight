"""One operation per Apply. Only the fixed controller registry is addressable."""
import ipaddress
import json
import socket
import time

import probe
import patterns

NETWORK = ipaddress.ip_network("198.51.100.0/24")


def allowed(peer, bind):
    return peer == bind if bind == "127.0.0.1" else ipaddress.ip_address(peer) in NETWORK


def validate(data):
    if not isinstance(data, dict) or set(data) != {"target", "action", "value", "revision"}:
        raise ValueError("Invalid fields")
    if data["target"] != "all":
        raise ValueError("Unknown target")
    value = data["value"]
    action = data["action"]
    if action == "pattern":
        patterns.validate(value)
        return
    if action == "rgb" and isinstance(value, list) and len(value) == 3 and all(
            type(v) is int and 0 <= v <= 255 for v in value):
        return
    for name, low, high in (("power", 0, 1), ("brightness", 1, 100), ("white", 2700, 6500)):
        if action == name and type(value) is int and low <= value <= high:
            return
    raise ValueError("Invalid action or value")


def packet(action, value):
    if action == "pattern":
        return patterns.packet(value)
    if action in ("power", "brightness"):
        cmd = "turn" if action == "power" else "brightness"
        data = {"value": value}
    else:
        cmd = "colorwc"
        rgb = value if action == "rgb" else [0, 0, 0]
        data = {"color": dict(zip("rgb", rgb)), "colorTemInKelvin": value if action == "white" else 0}
    return json.dumps({"msg": {"cmd": cmd, "data": data}}, separators=(",", ":")).encode()


def expected(action, value):
    if action == "pattern":
        return "color",patterns.caption(value)
    if action == "white":
        return "color", f"{value} K"
    if action == "rgb":
        return "color", "RGB " + " / ".join(map(str, value))
    return action, bool(value) if action == "power" else value


def apply_one(name, action, value, monitor, sample, current):
    key, want = expected(action, value)
    if monitor.cfg["mode"] == "simulation":
        with monitor.lock:
            row = monitor.rows[name].copy()
        if row["state"] != "simulated":
            row = sample(name, "simulation", None)
        row[key] = want
        return row, "Simulated"
    ip, identity = probe.DEVICES[name]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("", 4002))
        scan = probe.query(sock, ip, "scan").get("data", {})
        if (scan.get("ip"), scan.get("device"), scan.get("sku")) != (ip, identity, "H805A"):
            return dict(state="unverified"), "Skipped · identity not verified"
        if monitor.stop.is_set() or not current():
            return dict(state="waiting"), "Skipped · mode changed"
        sock.sendto(packet(action, value), (ip, 4003))
        if action == "pattern":
            with monitor.lock:
                row = monitor.rows[name].copy()
            row["state"] = "scene requested"
            return row, "Sent · check visually"
        time.sleep(0.65)
        row = sample(name, "live", sock)
        if row["state"] != "verified":
            return row, "Sent · status unavailable"
        return row, "Reported match" if row[key] == want else "Sent · reported value differs"

