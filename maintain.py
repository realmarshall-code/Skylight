"""Check docs and create a versioned draft without touching a running installation."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

import release
import routine
from probe import VERSION

ROOT = Path(__file__).resolve().parent
DOCS = """README.md AGENTS.md CHANGELOG.md CONTRIBUTING.md SECURITY.md
docs/START.md docs/ARCHITECTURE.md docs/API.md docs/OPERATIONS.md docs/HARDWARE.md
examples/plan.json .gitignore maintain.py""".split()
FILES = release.FILES + DOCS + [n for n in ("LICENSE", "NOTICE") if (ROOT/n).is_file()]


def require(condition, why):
    if not condition:
        raise ValueError(why)


def check():
    for name in FILES:
        path = ROOT / name
        require(path.is_file() and not path.is_symlink() and path.stat().st_size, name)
        if name.endswith(".md"):
            body = path.read_text(encoding="utf-8")
            require("*** Add File:" not in body and body.count("```") % 2 == 0, name)
            for link in re.findall(r"\]\(([^)]+)\)", body):
                if link.startswith(("https://", "http://", "#")):
                    continue
                dest = (path.parent / link.split("#")[0]).resolve()
                require(dest.is_relative_to(ROOT) and dest.relative_to(ROOT).as_posix() in FILES,
                        f"Missing package link in {name} -> {link}")
    for name, token in [("README.md", "SkyLight v"), ("index.html", ">v"),
                        ("compose.yaml", "image: skylight:"), ("CHANGELOG.md", "## v")]:
        require(token + VERSION in (ROOT/name).read_text(encoding="utf-8"), name)
    plan = json.loads((ROOT/"examples/plan.json").read_bytes())
    routine.validate(plan)
    for day, scheme in [(1, "Blue"), (4, "Blue"), (5, "Evening")]:
        n = routine.night(plan, routine.date(2027, 7, day))
        require(n["scheme"] == scheme and n["brightness"] == plan["library"][scheme]["brightness"],
                "Example plan selection")
    subprocess.run([sys.executable, "-B", "-m", "unittest"], cwd=ROOT, check=True)
    print(f"SkyLight {VERSION} documentation, links, version and sample plan passed.")


def next_patch():
    require(ROOT.name == "v"+VERSION, "Run next from the matching version folder.")
    check()
    major, minor, patch = map(int, VERSION.split("."))
    new = f"{major}.{minor}.{patch+1}"
    old = re.search(r'previous = .* / "v(\d+\.\d+\.\d+)"', (ROOT/"release.py").read_text(encoding="utf-8"))
    require(old, "Review predecessor configuration.")
    dest = ROOT.with_name("v"+new)
    dest.mkdir()
    extras = ["private/export.py", "private/PUBLISH.md"] if (ROOT/"private/export.py").exists() else []
    for name in FILES + extras:
        src, out = ROOT/name, dest/name
        out.parent.mkdir(exist_ok=True)
        if name == "CHANGELOG.md":
            body = src.read_text(encoding="utf-8").replace("# Release notes",
                f"# Release notes\n\n## v{new}\n\nDraft. Document changes and checks before publishing.", 1)
        elif name in ("release.py", "probe.py", "test_app.py", "index.html", "README.md", "compose.yaml"):
            body = src.read_text(encoding="utf-8").replace(VERSION, new).replace(old.group(1), VERSION)
            body = body.replace("skylight-"+VERSION.replace(".", ""), "skylight-"+new.replace(".", ""))
        else:
            out.write_bytes(src.read_bytes())
            continue
        out.write_text(body, encoding="utf-8", newline="\n")
    subprocess.run([sys.executable, "-B", "maintain.py", "check"], cwd=dest, check=True)
    print("Draft created at", dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "next"])
    args = parser.parse_args()
    (check if args.action == "check" else next_patch)()
