"""SkyLight read-only LAN diagnostic. No lighting writes."""
import json
import socket
import sys
import time
from datetime import datetime, timezone

VERSION = "1.0.8"
DEVICES = {
    "LowerRun": ("203.0.113.172", "02:00:00:00:00:00:00:01"),
    "UpperRun": ("203.0.113.171", "02:00:00:00:00:00:00:02"),
}
REQUESTS = {
    "scan": (4001, {"account_topic": "reserve"}),
    "devStatus": (4003, {}),
}


def query(sock, ip, command):
    port, data = REQUESTS[command]
    packet = json.dumps({"msg": {"cmd": command, "data": data}}).encode()
    for attempt in range(1, 4):
        sock.sendto(packet, (ip, port))
        deadline = time.monotonic() + 2.5
        while (remaining := deadline - time.monotonic()) > 0:
            sock.settimeout(remaining)
            try:
                raw, source = sock.recvfrom(65535)
            except (socket.timeout, ConnectionResetError):
                break
            if source[0] != ip:
                continue
            try:
                msg = json.loads(raw)["msg"]
                if msg["cmd"] == command and isinstance(msg["data"], dict):
                    return dict(data=msg["data"], attempt=attempt, source_port=source[1])
            except (ValueError, KeyError, TypeError, RecursionError):
                continue
    return {"error": "timeout after 3 attempts"}


def check(sock, ip, expected):
    result = {"ip": ip, "passed": False}
    for cmd in REQUESTS:
        try:
            result[cmd] = query(sock, ip, cmd)
        except OSError as exc:
            result[cmd] = {"error": str(exc)}
    scan = result["scan"].get("data", {})
    status = result["devStatus"].get("data", {})
    result["identity_ok"] = (scan.get("sku") == "H805A"
                             and scan.get("device") == expected
                             and scan.get("ip") == ip)
    result["status_ok"] = (type(status.get("onOff")) is int
                           and status["onOff"] in (0, 1)
                           and type(status.get("brightness")) is int
                           and 0 <= status["brightness"] <= 100)
    result["passed"] = result["identity_ok"] and result["status_ok"]
    return result


def main():
    report = dict(version=VERSION, utc=datetime.now(timezone.utc).isoformat(), devices={})
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(("", 4002))
            for name, target in DEVICES.items():
                report["devices"][name] = check(sock, *target)
    except OSError as exc:
        report["socket_error"] = str(exc)
    print(json.dumps(report, indent=2))
    return 2 if "socket_error" in report else int(
        not all(item["passed"] for item in report["devices"].values()))


if __name__ == "__main__":
    sys.exit(main())

