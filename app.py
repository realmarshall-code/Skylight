"""SkyLight LAN dashboard and local lifecycle manager."""
import controls
import patterns
import routine
import secrets
import json
import logging
import os
import socket

import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from logging.handlers import RotatingFileHandler
from pathlib import Path

import probe

ROOT = Path(__file__).resolve().parent
CONTROL = Path(os.getenv("CONTROL", ROOT / "control"))
DATA = Path(os.getenv("DATA", ROOT / "data"))
HOST = os.getenv("BIND", "127.0.0.1")
PORT = 8088
LOG = logging.getLogger("skylight")


def config():
    cfg = json.loads((CONTROL / "settings.json").read_text())
    if (cfg["mode"] not in ("simulation", "live", "standby")
            or type(cfg["interval"]) is not int or not 15 <= cfg["interval"] <= 300
            or not isinstance(cfg["revision"], str)):
        raise ValueError("Invalid configuration")
    return cfg


def sample(name, mode, sock):
    ip, expected = probe.DEVICES[name]
    if mode == "simulation":
        return dict(state="simulated", power=name == "LowerRun", brightness=80,
                    color="3600 K" if name == "LowerRun" else "RGB 70 / 255 / 87")
    result = probe.check(sock, ip, expected)
    if not result["passed"]:
        if "data" in result["scan"] and not result["identity_ok"]:
            return dict(state="identity mismatch")
        return dict(state="unverified" if result["status_ok"] else "unreachable")
    status = result["devStatus"]["data"]
    rgb = status.get("color")
    kelvin = status.get("colorTemInKelvin")
    color = "Unknown"
    if type(kelvin) is int and 1000 <= kelvin <= 10000:
        color = f"{kelvin} K"
    elif kelvin == 0 and isinstance(rgb, dict) and all(
            type(rgb.get(k)) is int and 0 <= rgb[k] <= 255 for k in "rgb"):
        color = "RGB " + " / ".join(str(rgb[k]) for k in "rgb")
    return dict(state="verified", power=bool(status["onOff"]),
                brightness=status["brightness"], color=color,
                attempts=[result[k]["attempt"] for k in probe.REQUESTS])


class Monitor:
    def __init__(self, cfg, store=None):
        self.base = cfg
        self.cfg = cfg.copy()
        self.store = store
        self.settings = dict(plan=routine.defaults(), enabled=False, last="", outcome="No scheduled actions yet")
        if store and store.exists():
            self.settings = json.loads(store.read_bytes())
            routine.validate(self.settings["plan"])
            if self.settings.get("deployment") == cfg["revision"]:
                self.cfg["mode"] = self.settings["mode"]
                self.cfg["revision"] = self.settings["revision"]
            else:
                self.settings["enabled"] = False
                self.settings["outcome"] = "Schedule paused after deployment"
        self.settings["plan"] = routine.migrate(self.settings["plan"])
        self.minute = routine.now().isoformat(timespec="minutes")
        if os.getenv("SIM_ONLY") == "1":
            self.cfg["mode"] = "simulation"
        self.wake = threading.Event()
        self.rows = {n: dict(state="waiting") for n in probe.DEVICES}
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.io = threading.Lock()
        self.tick = time.monotonic()
        self.trial = None
        self.request = ""
        self.roof_patterns = {}
        self.pending_effect = None

    def trial_status(self):
        trial = self.trial
        if not trial:
            return None
        return dict(phase=trial["phase"],remaining=max(0,round(trial["at"]-time.monotonic())))

    def trial_step(self):
        trial = self.trial
        if not trial or time.monotonic() < trial["at"]:
            return
        if trial["phase"]=="Waiting":
            self.trial = dict(phase="Displaying",at=time.monotonic()+90)
            try:
                self.apply(dict(action="pattern",value=trial["value"]))
                self.trial["at"] = time.monotonic()+90
            except Exception:
                self.restore_white()
                raise
        else:
            self.restore_white()

    def restore_white(self):
        self.trial = dict(phase="Restoring white",at=time.monotonic())
        plan = self.settings["plan"]
        default = plan["library"][plan["defaultScheme"]]
        if default["effect"]=="white":
            plan = default
        result = []
        try:
            for action,value in [("power",1),("white",6500),("white",plan["kelvin"]),("brightness",plan["brightness"])]:
                if self.stop.is_set():
                    break
                response = self.apply(dict(action=action,value=value))
                result.extend(response.values())
            self.request = "Default white requested · check visually"
            if any(s not in ("Reported match","Simulated") for s in result):
                self.request += " · incomplete response"
        finally:
            self.trial = None

    def save(self, **changes):
        updated = dict(self.settings, deployment=self.base["revision"], mode=self.cfg["mode"],
                       revision=self.cfg["revision"])
        updated.update(changes)
        if self.store:
            tmp = self.store.with_suffix(".tmp")
            tmp.write_text(json.dumps(updated))
            tmp.replace(self.store)
        self.settings = updated

    def edit(self, data, resume=False):
        mode = data.get("mode", self.cfg["mode"])
        if mode not in ("live","simulation") or (mode == "live" and os.getenv("SIM_ONLY") == "1"):
            raise ValueError
        plan = data.get("plan", self.settings["plan"])
        plan = routine.migrate(plan)
        enabled = data.get("enabled", self.settings["enabled"])
        if type(enabled) is not bool:
            raise ValueError
        changed = mode != self.cfg["mode"]
        if changed:
            enabled = False
        if enabled and mode=="live" and not resume and not self.settings["enabled"]:
            names = [plan["defaultScheme"]]+[e["scheme"] for e in plan["events"] if e["enabled"]]
            if any(not self.allowed(routine.resolve(plan,name)) for name in names):
                raise ValueError("Effect requires a visual check")
        revision = secrets.token_hex(12)
        with self.lock:
            self.save(plan=plan, enabled=enabled, revision=revision, mode=mode,
                      outcome="Mode changed · schedule paused" if changed else self.settings["outcome"])
            self.cfg = dict(self.cfg, mode=mode, revision=revision)
            self.minute = routine.now().isoformat(timespec="minutes")
            if changed:
                self.request = ""
                self.roof_patterns = {}
                self.pending_effect = None
                self.rows = {n: dict(state="waiting") for n in probe.DEVICES}
                self.wake.set()

    def allowed(self, n):
        return (not n or not n["design"] or self.cfg["mode"]=="simulation" or
                n["design"]["effect"] in self.settings.get("verified_effects",[])+["christmas"])

    def execute(self, n, label):
        if not self.allowed(n):
            self.save(outcome=label+" skipped · effect needs visual confirmation")
            return
        results = []
        for command,value in routine.commands(n,"on" if n else "off"):
            if self.stop.is_set():
                break
            replies = self.apply(dict(target="all",action=command,value=value))
            results.append(command+" · "+", ".join(k+" "+v for k,v in replies.items()))
        self.save(outcome=label+" · "+" / ".join(results))

    def resume(self, stamp=None):
        n = routine.current(self.settings["plan"], stamp or routine.now())
        if not self.allowed(n):
            raise ValueError("Unverified effect")
        self.edit(dict(enabled=True),resume=True)
        self.execute(n,"Resumed · "+(n["scheme"] if n else "Off"))

    def scheduled(self, stamp):
        minute = stamp.isoformat(timespec="minutes")
        if minute == self.minute:
            return
        self.minute = minute
        if not self.settings["enabled"] or minute <= self.settings["last"]:
            return
        for when, action, n in routine.timeline(self.settings["plan"],stamp):
            if when != minute:
                continue
            self.save(last=minute, outcome="Started " + minute)
            self.execute(n if action=="on" else None,minute+" · "+action)

    def snapshot(self):
        with self.lock:
            settings, cfg = self.settings, self.cfg
            rows = {n: row.copy() for n, row in self.rows.items()}
        for row in rows.values():
            if time.time() - row.get("checked", time.time()) > self.cfg["interval"] + 35:
                row["state"] = "stale"
        valid = [r for r in rows.values() if r["state"] in ("verified", "simulated")]
        power = {r["power"] for r in valid}
        group = ("Unknown" if not valid else "Partial" if len(valid) < len(rows)
                 else "Mixed" if len(power) > 1 else "All on" if True in power else "All off")
        stamp = routine.now()
        next_at, action, n = next(x for x in routine.timeline(settings["plan"],stamp)
                                  if x[0] > stamp.isoformat(timespec="minutes"))
        due = routine.current(settings["plan"],stamp)
        return dict(due=due["scheme"] if due else None,canResume=self.allowed(due),version=probe.VERSION, revision=cfg["revision"], mode=cfg["mode"], interval=cfg["interval"],
                    trial=self.trial_status(), requested=self.request, roofPatterns=self.roof_patterns.copy(), pending=self.pending_effect,
                    verified=settings.get("verified_effects",[]), today=routine.night(settings["plan"],stamp.date()), plan=settings["plan"],
                    enabled=settings["enabled"], outcome=settings["outcome"],
                    upcoming=dict(at=next_at, action=action, name=n["name"]),
                    devices=rows, group=group, available=len(valid))

    def run(self):
        due = 0
        while not self.stop.is_set():
            with self.io:
                if self.stop.is_set():
                    return
                try:
                    self.trial_step()
                    self.scheduled(routine.now())
                except Exception:
                    LOG.exception("Scheduled action failed")
                if self.wake.is_set() or time.monotonic() >= due:
                    self.wake.clear()
                    self.poll()
                    due = time.monotonic()+self.cfg["interval"]
                self.tick = time.monotonic()
            self.wake.wait(1)

    def poll(self):
        sock = None
        try:
            if self.cfg["mode"] == "live":
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sock.bind(("", 4002))
            for name in self.rows:
                if self.stop.is_set():
                    break
                if sock is None and self.rows[name]["state"] == "simulated":
                    row = self.rows[name].copy()
                else:
                    row = sample(name, self.cfg["mode"], sock)
                LOG.info("%s %s attempts=%s", name, row["state"], row.get("attempts"))
                with self.lock:
                    self.rows[name] = dict(row, checked=time.time())
        except Exception:
            LOG.exception("Polling failed")
            with self.lock:
                self.rows = {n: dict(state="poll error") for n in probe.DEVICES}
        finally:
            if sock:
                sock.close()

    def apply(self, data):
        targets = list(probe.DEVICES)
        results = {}
        for name in targets:
            try:
                row, message = controls.apply_one(name, data["action"], data["value"],
                                                 self, sample, lambda: config() == self.base)
            except (OSError, ValueError, KeyError):
                LOG.exception("Control failure %s", name)
                row, message = dict(state="poll error"), "Communication error · check status"
            with self.lock:
                self.rows[name] = dict(row, checked=time.time())
            results[name] = message
            LOG.info("%s %s %s %s", self.cfg["mode"], name, data["action"], message)
        if data["action"]=="pattern":
            self.roof_patterns = {k:data["value"] for k,v in results.items()
                                  if v.startswith(("Sent","Simulated"))}
            self.request = ("Simulated " if self.cfg["mode"]=="simulation" else "Requested ") + patterns.caption(data["value"])
            self.request += " · " + " / ".join(k+" "+v for k,v in results.items())
            self.pending_effect = None
            if self.cfg["mode"]=="live" and all(v.startswith("Sent") for v in results.values()):
                if data["value"]["effect"]!="christmas":
                    self.pending_effect = data["value"]["effect"]
        elif data["action"] in ("power","white","rgb"):
            self.request = ""
            self.roof_patterns = {}
        return results


class Server(ThreadingHTTPServer):
    def verify_request(self, request, client_address):
        request.settimeout(8)
        return controls.allowed(client_address[0], HOST)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def valid_host(self):
        host = self.server.server_address
        return self.headers.get_all("Host") == [f"{host[0]}:{host[1]}"]

    def do_POST(self):
        if (not self.valid_host() or self.path not in ("/api/apply","/api/scheme","/api/resume","/api/settings","/api/preview","/api/trial","/api/confirm")
                or self.headers.get("Origin") != "http://" + self.headers["Host"]
                or self.headers.get("Content-Type") != "application/json"
                or self.headers.get("X-SkyLight") != "apply"
                or self.headers.get("Transfer-Encoding")):
            return self.send_error(403)
        monitor = self.server.monitor
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 196608:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            if not isinstance(data,dict) or "revision" not in data:
                raise ValueError
            if self.path == "/api/apply":
                controls.validate(data)
            elif self.path == "/api/resume":
                if set(data)!={"revision","due"}: raise ValueError
            elif self.path == "/api/scheme":
                if set(data)!={"revision","name"} or data["name"] not in monitor.settings["plan"]["library"]: raise ValueError
            elif self.path == "/api/trial":
                if set(data)!={"revision","value"}:
                    raise ValueError
                if data["value"]!="cancel":
                    patterns.validate(data["value"])
            elif self.path == "/api/confirm":
                if set(data)!={"revision","effect"} or data["effect"] not in patterns.EFFECTS:
                    raise ValueError
            elif self.path == "/api/preview":
                day = routine.date.fromisoformat(data["day"])
                if not 2007 <= day.year <= 2099:
                    raise ValueError
                return self.respond(200,"application/json",json.dumps(
                    routine.night(monitor.settings["plan"],day)).encode())
            elif set(data) not in ({"revision","mode"},{"revision","enabled"},{"revision","plan"}):
                raise ValueError
        except (KeyError, ValueError, TypeError, RecursionError):
            return self.send_error(400)
        if data["revision"] != monitor.cfg["revision"] or monitor.stop.is_set():
            return self.send_error(409)
        if not monitor.io.acquire(timeout=1):
            return self.send_error(423)
        try:
            if monitor.stop.is_set() or config() != monitor.base or data["revision"] != monitor.cfg["revision"]:
                return self.send_error(409)
            if monitor.trial and self.path != "/api/trial":
                return self.send_error(423)
            if self.path == "/api/resume":
                stamp = routine.now()
                due = routine.current(monitor.settings["plan"],stamp)
                if (due["scheme"] if due else None) != data["due"]:
                    return self.send_error(409)
                try:
                    monitor.resume(stamp)
                except ValueError:
                    return self.send_error(400)
                results = monitor.snapshot()
            elif self.path == "/api/scheme":
                n = routine.resolve(monitor.settings["plan"],data["name"])
                if not monitor.allowed(n):
                    return self.send_error(400)
                monitor.execute(n,"Manual · "+data["name"])
                results = monitor.snapshot()
            elif self.path == "/api/trial":
                if data["value"] == "cancel":
                    if monitor.trial and monitor.trial["phase"]!="Waiting":
                        monitor.trial["at"] = 0
                    else:
                        monitor.trial = None
                else:
                    if monitor.trial or monitor.settings["enabled"]:
                        return self.send_error(409)
                    if monitor.cfg["mode"]=="live" and monitor.snapshot()["group"]!="All on":
                        return self.send_error(409)
                    monitor.pending_effect = None
                    monitor.trial = dict(phase="Waiting",at=time.monotonic()+45,value=data["value"])
                results = monitor.snapshot()
            elif self.path == "/api/confirm":
                if monitor.cfg["mode"]!="live" or data["effect"] != monitor.pending_effect:
                    return self.send_error(409)
                monitor.save(verified_effects=sorted(set(monitor.settings.get("verified_effects",[])+[data["effect"]])))
                monitor.pending_effect = None
                results = monitor.snapshot()
            elif self.path == "/api/settings":
                try:
                    monitor.edit(data)
                except (ValueError, TypeError, KeyError, OverflowError):
                    return self.send_error(400)
                results = monitor.snapshot()
            else:
                results = monitor.apply(data)
        finally:
            monitor.io.release()
        self.respond(200, "application/json", json.dumps(results).encode())

    def do_GET(self):
        if not self.valid_host():
            return self.send_error(403)
        monitor = self.server.monitor
        mime = "application/json"
        code = 200
        if self.path == "/health":
            ok = time.monotonic() - monitor.tick < monitor.cfg["interval"] + 65
            code = 200 if ok else 503
            body = json.dumps(dict(ok=ok, version=probe.VERSION,
                                   revision=monitor.base["revision"])).encode()
        elif self.path == "/api/status":
            body = json.dumps(monitor.snapshot()).encode()
        elif self.path in ("/", "/ui.js", "/studio.js", "/style.css"):
            mime, file = {"/": ("text/html", "index.html"),
                          "/ui.js": ("text/javascript", "ui.js"),
                          "/studio.js": ("text/javascript", "studio.js"),
                          "/style.css": ("text/css", "style.css")}[self.path]
            body = (ROOT / file).read_bytes()
        else:
            code, body = 404, b"{}"
        self.respond(code, mime, body)

    def respond(self, code, mime, body):
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)


def serve(cfg):
    monitor = Monitor(cfg, DATA / "routine.json")
    with Server((HOST, PORT), Handler) as server:
        server.monitor = monitor
        server.timeout = 0.5
        worker = threading.Thread(target=monitor.run)
        worker.start()
        try:
            while config() == cfg and worker.is_alive():
                server.handle_request()
        finally:
            monitor.stop.set()
            monitor.wake.set()
            server.server_close()
            worker.join()
            with monitor.io:
                pass


def main():
    DATA.mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                        handlers=[logging.StreamHandler(), RotatingFileHandler(
                            DATA / "events.log", maxBytes=512000, backupCount=3)])
    LOG.info("SkyLight %s", probe.VERSION)
    while True:
        try:
            cfg = config()
            if cfg["mode"] != "standby":
                LOG.info("Starting %s on %s:%s", cfg["mode"], HOST, PORT)
                serve(cfg)
        except Exception:
            LOG.exception("Service paused")
            time.sleep(4)
        time.sleep(1)


if __name__ == "__main__":
    main()
