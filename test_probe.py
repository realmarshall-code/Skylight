import unittest
from unittest.mock import Mock

import probe


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.ip, self.device = probe.DEVICES["UpperRun"]
        self.sock = Mock()

    def reply(self, cmd, data, port=61234):
        import json
        return json.dumps({"msg": {"cmd": cmd, "data": data}}).encode(), (self.ip, port)

    def test_matching(self):
        self.sock.recvfrom.side_effect = [
            TimeoutError(), (b"bad", (self.ip, 123)),
            (b'{"msg":{"cmd":"scan","data":{}}}', ("192.0.2.1", 123)),
            self.reply("devStatus", {}),
            self.reply("scan", dict(ip=self.ip, device=self.device, sku="H805A")),
            self.reply("devStatus", dict(onOff=0, brightness=100), 62000)]
        result = probe.check(self.sock, self.ip, self.device)
        self.assertTrue(result["passed"])
        self.assertEqual(result["scan"]["attempt"], 2)
        self.assertEqual(result["devStatus"]["source_port"], 62000)

    def test_mismatch(self):
        self.sock.recvfrom.side_effect = [
            self.reply("scan", dict(ip=self.ip, device="wrong", sku="H805A")),
            self.reply("devStatus", dict(onOff=1, brightness=100))]
        self.assertFalse(probe.check(self.sock, self.ip, self.device)["passed"])

    def test_timeout(self):
        self.sock.recvfrom.side_effect = TimeoutError()
        self.assertFalse(probe.check(self.sock, self.ip, self.device)["passed"])
        self.assertEqual(self.sock.sendto.call_count, 6)

    def test_read_only(self):
        self.assertEqual(set(probe.REQUESTS), {"scan", "devStatus"})
        with self.assertRaises(KeyError):
            probe.query(self.sock, self.ip, "turn")
        self.sock.sendto.assert_not_called()

