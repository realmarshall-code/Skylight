"""H805A factory fixture and experimental RGB strip drawings."""
from base64 import b64encode, b64decode
from functools import reduce
from operator import xor
import re
import json

# LowerRun observation fixture, scene 11271.
CHRISTMAS = b64decode("AykAAhQFAgH/GQAAAAAC+jIG/zgA/38AAP8AAAAAAP///wAAFADvAAAAACMAAhQFAAH/GQHmMjIB9DIE8QAdAP8AAP//////FgDyEgDdACAAAAABAgH/cAPbFBQA9xQD/wAAAAAAAP8AEQCAAAAAAA==")
EFFECTS = {"static":9, "forward":9, "reverse":10, "cycle":2, "twinkle":15, "breathe":20}


def validate(design):
    if design == {"effect":"christmas"}:
        return
    if (not isinstance(design,dict) or set(design)!={"effect","speed","pixels"}
            or not isinstance(design["effect"],str) or design["effect"] not in EFFECTS
            or type(design["speed"]) is not int or not 1<=design["speed"]<=100
            or not isinstance(design["pixels"],list) or len(design["pixels"])!=72
            or not all(isinstance(c,str) and re.fullmatch("#[0-9a-fA-F]{6}",c) for c in design["pixels"])):
        raise ValueError("Invalid pattern")


def frame(raw):
    if len(raw)>19:
        raise ValueError("Oversize frame")
    return b64encode(raw.ljust(19,b"\x00")+bytes([reduce(xor,raw,0)])).decode()


def encode(design):
    validate(design)
    effect = design["effect"]
    if effect=="christmas":
        kind, body, play = 2, CHRISTMAS, bytes.fromhex("330504072c")
    else:
        # H617A-style drawing. These effect IDs are unverified on the H805A.
        groups = {}
        for index, color in enumerate(design["pixels"]):
            groups.setdefault(bytes.fromhex(color[1:]),[]).append(index)
        speed = 0 if effect=="static" else design["speed"]
        body = bytes([EFFECTS[effect],speed,100,0,0,0,len(groups)])
        for color, indices in groups.items():
            body += bytes([len(indices)]) + color + bytes(indices)
        kind, play = 3, bytes.fromhex("33050a2003")
    pieces = [body[i:i+17] for i in range(14,len(body),17)]
    frames = [frame(bytes([163,0,1,len(pieces)+1,kind])+body[:14])]
    for i,part in enumerate(pieces,1):
        frames.append(frame(bytes([163,255 if i==len(pieces) else i])+part))
    return frames+[frame(play)]


def packet(design):
    payload = {"msg":{"cmd":"ptReal","data":{"command":encode(design)}}}
    return json.dumps(payload,separators=(",",":")).encode()

def event_design(event):
    if event.get("design"):
        return event["design"]
    colors = event["colors"]
    if len(colors)>1:
        return dict(effect="static",speed=30,pixels=[colors[i%len(colors)] for i in range(72)])
    return None


def caption(design):
    return "Christmas 11271" if design["effect"]=="christmas" else "RGB · "+design["effect"]

