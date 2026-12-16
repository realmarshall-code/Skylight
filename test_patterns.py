import base64
import functools
import json
import operator
import unittest
from unittest.mock import patch

import app
import controls
import patterns
import probe
import routine
from test_routine import holiday

LOGGED = ["owABBwIDKQACFAUCAf8ZAAAAAHs=","owEC+jIG/zgA/38AAP8AAAAAANY=","owL///8AABQA7wAAAAAjAAIUBZU=","owMAAf8ZAeYyMgH0MgTxAB0A/3A=","owQAAP//////FgDyEgDdACAAAFM=","owUAAQIB/3AD2xQUAPcUA/8AAOw=","o/8AAAAA/wARAIAAAAAAAAAAADI=","MwUEBywAAAAAAAAAAAAAAAAAABk="]
BLOCKS = {"effect":"static", "speed":25, "pixels":sum(([color]*12 for color in ["#ffffff","#0000ff","#ff0000"]*2),[])}


class PatternTests(unittest.TestCase):
    def setUp(self):
        self.m = app.Monitor(dict(revision="a",mode="simulation",interval=30))

    def test_roof_pattern_state(self):
        self.m.apply(dict(action="pattern",value=BLOCKS))
        self.assertEqual(self.m.snapshot()["roofPatterns"],dict.fromkeys(probe.DEVICES,BLOCKS))
        self.m.apply(dict(action="brightness",value=75))
        self.assertTrue(self.m.snapshot()["roofPatterns"])
        self.m.apply(dict(action="white",value=4200))
        self.assertEqual(self.m.snapshot()["roofPatterns"],{})
        self.m.apply(dict(action="pattern",value=BLOCKS))
        self.m.edit(dict(mode="live"))
        self.assertFalse(self.m.snapshot()["roofPatterns"])

    def test_library_protection(self):
        p=routine.migrate(dict(routine.defaults(),events=[dict(holiday(),enabled=False)]))
        for name in (p["defaultScheme"],p["events"][0]["scheme"]):
            library=p["library"].copy()
            del library[name]
            with self.assertRaises(ValueError):
                self.m.edit(dict(plan=dict(p,library=library)))
        self.m.edit(dict(plan=dict(p,events=[],library={p["defaultScheme"]:p["library"][p["defaultScheme"]]})))

    def test_christmas(self):
        payload = json.loads(controls.packet("pattern",{"effect":"christmas"}))
        self.assertEqual(payload,{"msg":{"cmd":"ptReal","data":{"command":LOGGED}}})

    def test_static_groups(self):
        raw = [base64.b64decode(s) for s in patterns.encode(BLOCKS)]
        body = raw[0][5:-1]+b"".join(f[2:-1] for f in raw[1:-1])
        self.assertEqual(body[:11],bytes([9,0,100,0,0,0,3,24,255,255,255]))
        self.assertEqual(body[11:35],bytes(range(12))+bytes(range(36,48)))
        self.assertEqual(raw[-1][:5],bytes.fromhex("33050a2003"))

    def test_all_effects(self):
        for fx in patterns.EFFECTS:
            design = dict(BLOCKS,effect=fx,pixels=[f"#{i:06x}" for i in range(72)])
            frames = [base64.b64decode(f) for f in patterns.encode(design)]
            self.assertEqual(frames[0][3],len(frames)-1)
            self.assertEqual(frames[-2][1],255)
            self.assertLess(len(patterns.packet(design)),1400)
            for frame in frames:
                self.assertEqual(len(frame),20)
                self.assertEqual(functools.reduce(operator.xor,frame),0)

    def test_malformed(self):
        for invalid in [dict(BLOCKS,speed=True),dict(BLOCKS,pixels=["#fff"]*72),
                        dict(BLOCKS,pixels=[]),dict(BLOCKS,effect="raw"),dict(BLOCKS,white=100)]:
            with self.assertRaises(ValueError):
                patterns.encode(invalid)

    def test_no_live_simulation(self):
        with patch("controls.socket.socket",side_effect=AssertionError):
            self.m.trial=dict(phase="Waiting",at=0,value=BLOCKS)
            self.m.trial_step()
            self.assertEqual(self.m.trial["phase"],"Displaying")
            self.assertIsNone(self.m.pending_effect)
            self.m.trial["at"]=0
            self.m.trial_step()
            self.assertIsNone(self.m.trial)
            self.assertTrue(all(row["color"]=="4200 K" for row in self.m.rows.values()))

    def test_event_library(self):
        plan=dict(routine.defaults(),library={"test":BLOCKS},events=[dict(holiday(),design=BLOCKS)])
        self.m.edit(dict(plan=plan))
        self.m.edit(dict(mode="live"))
        with self.assertRaises(ValueError):
            self.m.edit(dict(enabled=True))
        self.m.save(verified_effects=["static"])
        self.m.edit(dict(enabled=True))
        self.assertTrue(self.m.settings["enabled"])

    def test_sent_is_not_verified(self):
        self.m.cfg["mode"]="live"
        with patch("controls.socket.socket") as sock, patch("probe.query") as q, patch("app.config",return_value=self.m.base):
            q.side_effect=[dict(data=dict(ip=ip,device=identity,sku="H805A")) for ip,identity in probe.DEVICES.values()]
            result=self.m.apply(dict(action="pattern",value=BLOCKS))
            self.assertEqual(sock.return_value.__enter__.return_value.sendto.call_count,2)
            self.assertEqual(self.m.pending_effect,"static")
            self.assertEqual(self.m.settings.get("verified_effects",[]),[])
            self.assertTrue(all("visually" in r for r in result.values()))
