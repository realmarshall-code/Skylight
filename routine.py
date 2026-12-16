import patterns
"""Offline nightly plan for New York City. Times are Eastern wall times."""
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from math import acos, asin, atan, cos, degrees, radians, sin, tan
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DAY = timedelta(days=1)
try:
    EAST = ZoneInfo("America/New_York")
except ZoneInfoNotFoundError:
    EAST = None


def eastern(utc):
    if EAST:
        return utc.astimezone(EAST).replace(tzinfo=None)
    # Windows installations without IANA data, US rules since 2007.
    def sunday(month, start, hour):
        first = datetime(utc.year, month, start, hour, tzinfo=timezone.utc)
        return first + DAY * ((6 - first.weekday()) % 7)
    dst = sunday(3, 8, 7) <= utc < sunday(11, 1, 6)
    return (utc - timedelta(hours=4 if dst else 5)).replace(tzinfo=None)


def now():
    return eastern(datetime.now(timezone.utc)).replace(second=0, microsecond=0)


@lru_cache(maxsize=1500)
def sunset(day):
    # US Naval Almanac approximation. Longitude west is negative.
    lat, lon = radians(40.7128), -74.0060 / 15
    t = day.timetuple().tm_yday + (18 - lon) / 24
    m = 0.9856 * t - 3.289
    lng = (m + 1.916*sin(radians(m)) + .020*sin(radians(2*m)) + 282.634) % 360
    ra = degrees(atan(.91764*tan(radians(lng)))) % 360
    ra = (ra + 90*(lng//90 - ra//90)) / 15
    dec = asin(.39782*sin(radians(lng)))
    h = degrees(acos((cos(radians(90.833))-sin(dec)*sin(lat))/(cos(dec)*cos(lat))))/15
    hours = (h + ra - .06571*t - 6.622 - lon) % 24
    base = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    return eastern(base + timedelta(minutes=round(60*(hours if hours > 12 else hours+24))))


def defaults():
    return dict(kelvin=4200, brightness=100, start="sunset", offset=0, off="23:30", events=[])


def check(x):
    if not x:
        raise ValueError("Invalid plan")


def clock(s):
    check(isinstance(s, str) and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", s))
    return int(s[:2])*60 + int(s[3:])


def active(e, day):
    if not e["enabled"] or day < e["first"]:
        return False
    if not e["annual"]:
        return day <= e["last"]
    a, b, x = e["first"][5:], e["last"][5:], day[5:]
    return a <= x <= b if a <= b else x >= a or x <= b


def migrate(p):
    if "defaultScheme" in p:
        validate(p)
        return p
    validate(p)
    library = {k:dict(v,brightness=100) for k,v in p.get("library",{}).items()}

    def add(name, scheme):
        for existing,item in library.items():
            if item == scheme:
                return existing
        key = name
        i = 2
        while key in library:
            key = name[:43] + " " + str(i)
            i += 1
        library[key] = scheme
        return key

    default = add("Default white", dict(effect="white",kelvin=p["kelvin"],brightness=p["brightness"]))
    events = []
    for e in p["events"]:
        design = patterns.event_design(e) or dict(effect="solid",color=e["colors"][0])
        name = add(e["name"],dict(design,brightness=e["brightness"]))
        events.append(dict({k:e[k] for k in ("name","first","last","annual","enabled")},scheme=name))
    result = dict(p,library=library,defaultScheme=default,events=events)
    validate(result)
    return result


def validate(p):
    check(isinstance(p, dict) and set(p)-{"library","defaultScheme"} == defaults().keys())
    library = p.get("library",{})
    check(isinstance(library,dict) and len(library)<=180)
    modern = "defaultScheme" in p
    if modern:
        check(p["defaultScheme"] in library)
    for name, design in library.items():
        check(isinstance(name,str) and 0<len(name.strip())<=48)
        if modern:
            check(isinstance(design,dict) and type(design.get("brightness")) is int and 1<=design["brightness"]<=100)
            design = {k:v for k,v in design.items() if k!="brightness"}
            if design.get("effect")=="white":
                check(set(design)=={"effect","kelvin"} and type(design["kelvin"]) is int and 2700<=design["kelvin"]<=6500)
                continue
            if design.get("effect")=="solid":
                check(set(design)=={"effect","color"} and re.fullmatch("#[0-9a-fA-F]{6}",design["color"]))
                continue
        patterns.validate(design)
    for key, lo, hi in (("kelvin",2700,6500), ("brightness",1,100), ("offset",-120,120)):
        check(type(p[key]) is int and lo <= p[key] <= hi)
    check(p["start"] == "sunset" or clock(p["start"]) >= 180)
    stop = clock(p["off"])
    # Avoid ambiguous or nonexistent DST wall times and unintended all-day runs.
    if p["start"] == "sunset":
        check(stop <= 59 or stop > 21*60 + p["offset"])
    else:
        check(stop <= 59 or stop > clock(p["start"]))
    check(isinstance(p["events"], list) and len(p["events"]) <= 100)
    occupied = set()
    annual = set()
    for e in p["events"]:
        if modern:
            check(isinstance(e,dict) and set(e)==set("name first last annual enabled scheme".split()) and e["scheme"] in library)
            e = dict({k:v for k,v in e.items() if k!="scheme"},brightness=100,colors=["#000000"])
        check(isinstance(e, dict) and set(e)-{"design"} == set("name first last annual enabled colors brightness".split()))
        if "design" in e:
            patterns.validate(e["design"])
        check(type(e["enabled"]) is bool and type(e["annual"]) is bool)
        check(isinstance(e["name"], str) and 0 < len(e["name"].strip()) <= 48)
        check(type(e["brightness"]) is int and 1 <= e["brightness"] <= 100)
        check(isinstance(e["colors"],list) and 1 <= len(e["colors"]) <= 12)
        check(all(re.fullmatch("#[0-9a-fA-F]{6}", c) for c in e["colors"]))
        a,b = date.fromisoformat(e["first"]), date.fromisoformat(e["last"])
        check(a.isoformat()==e["first"] and b.isoformat()==e["last"] and 2007<=a.year<=b.year<=2099)
        check(0 <= (b-a).days <= 364)
        if not e["enabled"]:
            continue
        if e["annual"]:
            days = {(date(2028,1,1)+DAY*i).isoformat()[5:] for i in range(366)}
            days = {x for x in days if active(e,"2100-"+x)}
            check(not annual.intersection(days))
            annual.update(days)
        else:
            dates = {(a+DAY*i).isoformat() for i in range((b-a).days+1)}
            check(not occupied.intersection(dates))
            occupied.update(dates)
    for day in occupied:
        if day[5:] in annual:
            check(not any(e["annual"] and active(e,day) for e in p["events"]))


def night(p, day):
    key = day.isoformat()
    event = next((e for e in p["events"] if active(e,key)), None)
    base = datetime(day.year, day.month, day.day)
    start = (sunset(day)+timedelta(minutes=p["offset"]) if p["start"]=="sunset"
             else base+timedelta(minutes=clock(p["start"])))
    end = base+timedelta(minutes=clock(p["off"]))
    if end <= start:
        end += DAY
    if "defaultScheme" in p:
        scheme = event["scheme"] if event else p["defaultScheme"]
        return dict(day=key, sunset=sunset(day).strftime("%H:%M"),start=start.isoformat(timespec="minutes"),
                    end=end.isoformat(timespec="minutes"),name=event["name"] if event else scheme,
                    **resolve(p,scheme))
    return dict(day=key, sunset=sunset(day).strftime("%H:%M"), start=start.isoformat(timespec="minutes"),
                end=end.isoformat(timespec="minutes"), name=event["name"] if event else "Default white",
                design=patterns.event_design(event) if event else None,
                colors=event["colors"] if event else [], kelvin=p["kelvin"],
                brightness=(event or p)["brightness"])


def timeline(p, stamp):
    actions = []
    for delta in (-1, 0, 1, 2):
        n = night(p, stamp.date()+DAY*delta)
        actions.extend([(n["start"], "on", n), (n["end"], "off", n)])
    return sorted(actions, key=lambda item:item[0])


def commands(n, action):
    if action=="off":
        return [("power",0)]
    if n.get("design"):
        return [("power",1),("brightness",n["brightness"]),("pattern",n["design"])]
    colors = n["colors"]
    if len(colors)>1:
        return []
    color = ("rgb",list(bytes.fromhex(colors[0][1:]))) if colors else ("white",n["kelvin"])
    return [("power",1),color,("brightness",n["brightness"])]


def resolve(plan, name):
    item = plan["library"][name].copy()
    brightness = item.pop("brightness")
    fx = item["effect"]
    return dict(scheme=name,brightness=brightness,kelvin=item.get("kelvin"),
                colors=[item["color"]] if fx=="solid" else [],
                design=None if fx in ("white","solid") else item)


def current(plan, stamp):
    key = stamp.isoformat(timespec="minutes")
    for day in (stamp.date(), stamp.date()-DAY):
        n = night(plan,day)
        if n["start"] <= key < n["end"]:
            return n
    return None

