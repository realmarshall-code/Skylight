"""SkyLight release and mode controls. No DSM credentials required."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import routine
import subprocess
import sys
import time
import urllib.request
import webbrowser
import zipfile

from probe import VERSION

ROOT = Path(__file__).resolve().parent
NAS = Path(r"\\198.51.100.50\Docker\SkyLight") / ROOT.name
FILES = "Dockerfile .dockerignore compose.yaml app.py patterns.py test_patterns.py routine.py test_routine.py probe.py controls.py release.py test_probe.py test_app.py index.html style.css ui.js studio.js".split()
URL = "http://198.51.100.50:8088"
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def atomic(path, data):
    tmp = path.with_suffix("." + secrets.token_hex(8))
    tmp.write_bytes(data)
    os.replace(tmp, path)


def stage(folder, files):
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        dest = folder / name
        if dest.exists() and dest.read_bytes() != content:
            raise RuntimeError(f"Different file {dest}. Use a new version.")
    for name, content in files.items():
        dest = folder / name
        if not dest.exists():
            with dest.open("xb") as f:
                f.write(content)
        if dest.read_bytes() != content:
            raise RuntimeError(f"Verification failed for {dest}")


def prepare(folder, mode="standby"):
    control = folder / "control"
    control.mkdir(exist_ok=True)
    path = control / "settings.json"
    if not path.exists():
        with path.open("x") as f:
            json.dump(dict(mode=mode, interval=30,
                           revision=secrets.token_hex(12)), f)
    return path


def get(url, route, key=None):
    headers = {"Authorization": "Bearer " + key} if key else {}
    with HTTP.open(urllib.request.Request(url + route, headers=headers), timeout=3) as r:
        return json.load(r)


def verify(url, cfg, key=None, seconds=60, version=VERSION):
    deadline = time.monotonic() + seconds
    while True:
        try:
            health = get(url, "/health")
            if health == dict(version=version, revision=cfg["revision"], ok=True):
                report = get(url, "/api/status", key)
                if (report["mode"] == cfg["mode"] or cfg.get("accept_ui")) and all(
                        r["state"] != "waiting" for r in report["devices"].values()):
                    print(json.dumps(report, indent=2))
                    return report
        except (OSError, ValueError, KeyError):
            pass
        if time.monotonic() > deadline:
            raise RuntimeError("Dashboard did not become ready. Check Container Manager logs.")
        time.sleep(1)


def change(path, mode, interval=None):
    old = path.read_bytes()
    cfg = json.loads(old)
    cfg.update(mode=mode, revision=secrets.token_hex(12), interval=interval or cfg["interval"])
    new = json.dumps(cfg).encode()
    atomic(path, new)
    return old, new


def switch(path, mode, interval=None):
    previous = path.parents[2] / "v1.0.7" / "control" / "settings.json"
    journal = []

    def update(file, target, delay=None):
        old, new = change(file, target, delay)
        journal.append((file, old, new))
        return json.loads(new)

    try:
        if mode == "standby":
            update(path, mode)
            print("Standby requested")
            return
        rollback = mode == "rollback"
        inactive, active = (path, previous) if rollback else (previous, path)
        key = None
        if inactive.exists() and json.loads(inactive.read_bytes())["mode"] != "standby":
            update(inactive, "standby")
            time.sleep(2)
        target_mode = "live" if rollback else mode
        cfg = update(active, target_mode, interval)
        verify(URL, cfg, key, version="1.0.7" if rollback else VERSION)
    except BaseException:
        for file, old, new in reversed(journal):
            if file.read_bytes() == new:
                atomic(file, old)
        print("Reverted unchanged settings after failed switch.")
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices="package stage local status open simulation live standby rollback backup restore".split())
    parser.add_argument("--file", type=Path)
    parser.add_argument("--interval", type=int, choices=range(15, 301), metavar="15..300")
    args = parser.parse_args()
    if args.action in ("package", "stage"):
        if ROOT.name != "v" + VERSION or "image: skylight:" + VERSION not in (ROOT/"compose.yaml").read_text():
            raise RuntimeError("Version mismatch")
        subprocess.run([sys.executable, "-B", "-m", "unittest", "-v"], cwd=ROOT, check=True)
        files = {name: (ROOT/name).read_bytes() for name in FILES}
        archive = ROOT / f"SkyLight-v{VERSION}.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for name in FILES + ["README.md"]:
                z.write(ROOT/name, ROOT.name + "/" + name)
        with zipfile.ZipFile(archive) as z:
            if z.testzip():
                raise RuntimeError("Archive verification failed")
        print(archive, hashlib.sha256(archive.read_bytes()).hexdigest())
        if args.action == "package":
            return
        stage(NAS, files)
    if args.action == "local":
        prepare(ROOT, "simulation")
        print("Local simulation at http://127.0.0.1:8088", flush=True)
        subprocess.run([sys.executable, "-B", "app.py"], cwd=ROOT, check=True, env=dict(os.environ,SIM_ONLY="1"))
        return
    path = NAS / "control" / "settings.json"
    if args.action == "stage":
        prepare(NAS)
        print("Verified", NAS)
    elif args.action in ("backup","restore"):
        state = get(URL, "/api/status")
        if state["version"] != VERSION:
            raise RuntimeError("Wrong active version")
        if args.action=="backup":
            file = args.file or ROOT / time.strftime("plan-%Y%m%d-%H%M%S.json")
            with file.open("x", encoding="utf8") as out:
                json.dump(state["plan"],out, indent=2)
            print(file)
        else:
            if not args.file or state["enabled"]:
                raise RuntimeError("Pause scheduling and supply --file PATH")
            plan = routine.migrate(json.loads(args.file.read_bytes()))
            routine.validate(plan)
            req = urllib.request.Request(URL+"/api/settings",
                data=json.dumps(dict(plan=plan,revision=state["revision"])).encode(),
                headers={"Origin": URL, "Content-Type":"application/json", "X-SkyLight":"apply"})
            with HTTP.open(req,timeout=8) as response:
                if json.load(response)["plan"] != plan:
                    raise RuntimeError("Restore verification failed")
            print("Plan restored with scheduling paused")
    elif args.action == "open":
        webbrowser.open(URL)
    elif args.action == "status":
        cfg = json.loads(path.read_bytes())
        if cfg["mode"] == "standby":
            print("v1.0.8 configured for standby")
        elif verify(URL, dict(cfg, accept_ui=True))["available"] != 2:
            sys.exit(1)
    else:
        switch(path, args.action, args.interval)


if __name__ == "__main__":
    main()

