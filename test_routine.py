import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

import app
import routine as r


def holiday():
    return dict(name="Independence Day", first="2026-07-01", last="2026-07-04",
                annual=True, enabled=True, colors=["#ff0000", "#ffffff", "#0000ff"], brightness=100)


class RoutineTests(unittest.TestCase):
    def setUp(self):
        self.p = r.defaults()
        self.cfg = dict(mode="simulation", revision="base", interval=30)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"routine.json"
        self.m = app.Monitor(self.cfg,self.path)

    def test_sunset(self):
        self.assertLessEqual(abs((r.sunset(date(2026,7,4))-datetime(2026,7,4,20,31)).total_seconds()),120)
        for month, day, diff in [(3,8,1),(11,1,-1)]:
            d = date(2026,month,day)
            change = r.sunset(d)-r.sunset(d-r.DAY)-r.DAY
            self.assertAlmostEqual(change.total_seconds()/3600,diff,delta=.08)

    def test_event(self):
        self.p["events"]=[holiday()]
        r.validate(self.p)
        for i in range(1,6):
            n = r.night(self.p,date(2027,7,i))
            self.assertEqual(n["end"],f"2027-07-0{i}T23:30")
            self.assertEqual(len(n["colors"]), 3 if i<5 else 0)
            self.assertEqual(r.commands(n,"off"),[("power",0)])
            self.assertEqual(r.commands(n,"on"),[("power",1),("brightness",100),("pattern",n["design"])] if i<5 else [("power",1),("white",4200),("brightness",100)])

    def test_single_rgb(self):
        self.p["events"]=[dict(holiday(), colors=["#ff8000"])]
        self.assertEqual(r.commands(r.night(self.p,date(2027,7,2)),"on")[1],("rgb",[255,128,0]))

    def test_year_rollover(self):
        self.p.update(start="18:00",off="00:30",events=[dict(holiday(), first="2026-12-30",last="2027-01-02")])
        r.validate(self.p)
        self.assertEqual(r.night(self.p,date(2027,12,31))["end"],"2028-01-01T00:30")
        self.assertEqual(r.night(self.p,date(2028,1,1))["name"],"Independence Day")

    def test_overlap(self):
        self.p["events"]=[holiday(),dict(holiday(),annual=False)]
        with self.assertRaises(ValueError):
            r.validate(self.p)
        self.p["events"][1]["enabled"]=False
        r.validate(self.p)

    def test_resume_scheme(self):
        p=r.migrate(dict(self.p,start="18:00",off="00:30",events=[holiday()]))
        p["library"][p["defaultScheme"]].update(kelvin=3900,brightness=62)
        self.m.edit(dict(plan=p))
        for stamp,expected in [("06-30T18:00",[1,3900,62]),("07-05T00:30",[0]),("07-05T12:00",[0])]:
            with patch("routine.now",return_value=datetime.fromisoformat("2026-"+stamp)), patch.object(self.m,"apply",return_value={}) as send:
                self.m.resume()
                self.assertTrue(self.m.settings["enabled"])
                self.assertEqual([c.args[0]["value"] for c in send.call_args_list],expected)
        n=r.current(p,datetime(2026,7,5,0,29))
        self.assertEqual(n["design"]["effect"],"static")
        del p["library"][n["scheme"]]
        with self.assertRaises(ValueError):
            r.validate(p)

    def test_modes(self):
        self.p["events"]=[holiday()]
        self.m.edit(dict(plan=self.p))
        self.m.edit(dict(enabled=True))
        before=self.m.cfg["revision"]
        with patch("app.controls.apply_one") as write:
            self.m.edit(dict(mode="live"))
            self.assertFalse(self.m.settings["enabled"])
            with self.assertRaises(ValueError):
                self.m.edit(dict(enabled=True))
            write.assert_not_called()
        restored=app.Monitor(self.cfg,self.path)
        self.assertNotEqual(restored.cfg["revision"],before)
        self.assertEqual(restored.settings["plan"],r.migrate(self.p))
        self.assertEqual(restored.cfg["mode"],"live")
        self.assertEqual(app.Monitor(dict(self.cfg,revision="new"),self.path).cfg["mode"],"simulation")

    def test_boundaries(self):
        self.m.edit(dict(plan=dict(self.p,start="18:00")))
        self.m.edit(dict(enabled=True))
        with patch("controls.socket.socket", side_effect=AssertionError):
            self.m.scheduled(datetime(2027,1,1,18))
            self.assertEqual(self.m.rows["UpperRun"]["color"],"4200 K")
            self.m.apply(dict(action="power",value=0))
            for minute in (0,1,59):
                self.m.scheduled(datetime(2027,1,1,18,minute))
                self.assertFalse(self.m.rows["UpperRun"]["power"])
            self.m.apply(dict(action="power",value=1))
            self.m.scheduled(datetime(2027,1,1,23,30))
            self.assertFalse(self.m.rows["LowerRun"]["power"])
            restored=app.Monitor(self.cfg,self.path)
            with patch.object(restored,"apply") as mock:
                restored.scheduled(datetime(2027,1,1,23,30))
                mock.assert_not_called()

    def test_disabled(self):
        with patch.object(self.m,"apply") as mock:
            self.m.scheduled(datetime(2027,1,1,23,30))
            mock.assert_not_called()

