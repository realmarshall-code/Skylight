import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.error
from unittest.mock import patch

import app
import controls
import probe
import release


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.root.joinpath("v1.0.8").mkdir()
        self.path = release.prepare(self.root / "v1.0.8", "simulation")
        self.cfg = json.loads(self.path.read_bytes())
        self.monitor = app.Monitor(self.cfg)

    def test_group(self):
        self.assertEqual(self.monitor.snapshot()["group"], "Unknown")
        for name in self.monitor.rows:
            self.monitor.rows[name] = app.sample(name, "simulation", None)
        self.assertEqual(self.monitor.snapshot()["group"], "Mixed")
        self.monitor.rows["UpperRun"]["checked"] = 1
        self.assertEqual(self.monitor.snapshot()["group"], "Partial")
        self.assertEqual(self.monitor.snapshot()["devices"]["UpperRun"]["state"], "stale")

    def test_identity(self):
        with patch("probe.check", return_value=dict(passed=False, scan={"data": {}}, identity_ok=False)):
            self.assertEqual(app.sample("LowerRun", "live", None), {"state": "identity mismatch"})

    def test_http(self):
        with app.Server(("127.0.0.1", 0), app.Handler) as server, patch("app.config", return_value=self.cfg):
            server.monitor = self.monitor
            url = "http://127.0.0.1:" + str(server.server_port)
            th = threading.Thread(target=server.serve_forever)
            th.start()

            def post(data, origin=url, host=None):
                headers = {"Origin": origin, "Content-Type": "application/json", "X-SkyLight": "apply"}
                if host:
                    headers["Host"] = host
                req = urllib.request.Request(url + "/api/apply", data=json.dumps(data).encode(), headers=headers)
                with release.HTTP.open(req) as response:
                    return json.load(response)
            try:
                self.assertTrue(release.get(url, "/health")["ok"])
                for route in ("/", "/ui.js", "/studio.js", "/style.css"):
                    with release.HTTP.open(url + route) as result:
                        self.assertGreater(len(result.read()), 500)
                self.assertEqual(release.get(url, "/api/status")["mode"], "simulation")
                data = dict(target="all", action="power", value=1, revision=self.cfg["revision"])
                for modified, args, code in [
                        (data, {"origin": "http://example.org"}, 403),
                        (data, {"host": "example.org"}, 403),
                        (dict(data, revision="old"), {}, 409),
                        (dict(data, target="other"), {}, 400)]:
                    with self.assertRaises(urllib.error.HTTPError) as err:
                        post(modified, **args)
                    self.assertEqual(err.exception.code, code)
                with patch("controls.packet", side_effect=AssertionError):
                    for action, value in [("power", 1), ("brightness", 45), ("white", 3600), ("rgb", [255, 5, 1])]:
                        self.assertEqual(post(dict(data, action=action, value=value)),
                                         dict(LowerRun="Simulated", UpperRun="Simulated"))
                    with self.assertRaises(urllib.error.HTTPError): post(dict(data, target="UpperRun", value=0))
                    self.monitor.poll()
                    status = release.get(url, "/api/status")
                    self.assertEqual(status["group"], "All on")
                    self.assertEqual(status["devices"]["UpperRun"]["color"], "RGB 255 / 5 / 1")
            finally:
                server.shutdown()
                th.join()

    def test_network(self):
        for ip in ("198.51.100.56", "198.51.100.254"):
            self.assertTrue(controls.allowed(ip, "198.51.100.50"))
        for ip in ("203.0.113.1", "203.0.113.172", "127.0.0.1", "192.0.2.5"):
            self.assertFalse(controls.allowed(ip, "198.51.100.50"))

    def test_limits(self):
        for action, value in [("power", True), ("brightness", 0), ("brightness", 101),
                              ("white", 2699), ("white", 6501), ("rgb", [1, 256, 0]),
                              ("rgb", [1, 2]), ("raw", 0)]:
            with self.assertRaises(ValueError):
                controls.validate(dict(target="all", action=action, value=value, revision="a"))

    def test_packets(self):
        for name, value, cmd, data in [
                ("power", 0, "turn", {"value": 0}),
                ("brightness", 75, "brightness", {"value": 75}),
                ("white", 3500, "colorwc", dict(color=dict(r=0,g=0,b=0), colorTemInKelvin=3500)),
                ("rgb", [1,2,3], "colorwc", dict(color=dict(r=1,g=2,b=3), colorTemInKelvin=0))]:
            self.assertEqual(json.loads(controls.packet(name, value)), {"msg": dict(cmd=cmd, data=data)})

    def test_partial_live_mock(self):
        self.monitor.cfg["mode"] = "live"
        ip, identity = probe.DEVICES["LowerRun"]
        with patch("controls.socket.socket") as factory, patch("probe.query", side_effect=[
                {"data":dict(ip=ip, device=identity, sku="H805A")}, {"data":{}}]), \
                patch("app.sample", return_value=dict(state="verified",power=False)), \
                patch("app.config",return_value=self.cfg), patch("controls.time.sleep"):
            results = self.monitor.apply(dict(action="power", value=1, target="all"))
            self.assertIn("differs",results["LowerRun"])
            self.assertIn("Skipped",results["UpperRun"])
            factory.return_value.__enter__.return_value.sendto.assert_called_once_with(
                controls.packet("power", 1), (ip, 4003))

    def test_revert(self):
        (self.root / "v1.0.7").mkdir()
        previous = release.prepare(self.root / "v1.0.7", "live")
        old = self.path.read_bytes(), previous.read_bytes()
        with patch("release.verify", side_effect=RuntimeError), patch("release.time.sleep"), self.assertRaises(RuntimeError):
            release.switch(self.path, "live")
        self.assertEqual((self.path.read_bytes(), previous.read_bytes()), old)

    def test_stage(self):
        files = {"test": b"same"}
        release.stage(self.root, files)
        release.stage(self.root, files)
        with self.assertRaises(RuntimeError):
            release.stage(self.root, {"test": b"changed"})
        self.assertEqual((self.root / "test").read_bytes(), b"same")

