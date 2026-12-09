"""Image specialist.

Two backends:
* SVG backend (synthetic demo images of the starter kit): geometric analysis of
  the vector shapes (red highlighted regions = damage, white body = vehicle) +
  the image's own title/description text for the view and zone name.
* Raster backend (.jpg/.png, e.g. VehiDE photos): YOLO model trained with
  notebooks/vehide_yolo_training.ipynb, loaded from models/vehide_yolo.pt.
  If the model or the `ultralytics` package is missing the agent reports
  `extraction_failed` and the claim is routed to a human (no silent guess).
"""
from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from ..models import AgentError, Evidence, slug

SVG_NS = "{http://www.w3.org/2000/svg}"
NO_DAMAGE_RE = re.compile(r"(aucun dommage|no (notable )?damage|intact|sans dommage)", re.I)
VIEW_WORDS = {"side": ["lateral", "cote", "side", "profil"], "front": ["avant", "front"], "rear": ["arriere", "rear", "back"]}
MODEL_PATH = Path(os.environ.get("VERICLAIM_YOLO_WEIGHTS", Path(__file__).resolve().parents[2] / "models" / "vehide_yolo.pt"))


def severity_from_ratio(r: float) -> str:
    if r <= 0:
        return "none"
    if r < 0.03:
        return "minor"
    if r < 0.15:
        return "moderate"
    return "severe"


def _hex_rgb(c: str | None):
    if not c or not c.startswith("#") or len(c) not in (4, 7):
        return None
    c = c[1:]
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _is_red(rgb) -> bool:
    return rgb is not None and rgb[0] >= 170 and rgb[1] <= 120 and rgb[2] <= 120


def _is_body(rgb) -> bool:
    return rgb is not None and min(rgb) >= 225


def _bbox(el):
    tag = el.tag.replace(SVG_NS, "")
    try:
        if tag == "rect":
            x, y = float(el.get("x", 0)), float(el.get("y", 0))
            return x, y, x + float(el.get("width", 0)), y + float(el.get("height", 0))
        if tag == "circle":
            cx, cy, r = float(el.get("cx")), float(el.get("cy")), float(el.get("r"))
            return cx - r, cy - r, cx + r, cy + r
        if tag == "path":
            d = el.get("d", "")
            if re.search(r"[a-y]", d.replace("e", "")):  # relative commands: skip
                return None
            nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", d)]
            xs, ys = nums[0::2], nums[1::2]
            if not xs or not ys:
                return None
            return min(xs), min(ys), max(xs), max(ys)
    except (TypeError, ValueError):
        return None
    return None


def _area(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def analyze_svg(path: Path) -> dict:
    root = ET.parse(path).getroot()
    texts = []
    for tag in ("title", "desc", "text"):
        texts += [(t.text or "").strip() for t in root.iter(SVG_NS + tag)]
    corpus = " | ".join(t for t in texts if t)
    body, damage = None, []
    for el in root.iter():
        b = _bbox(el)
        if b is None:
            continue
        fill = _hex_rgb(el.get("fill"))
        if _is_red(fill):
            damage.append(b)
        elif el.tag.endswith("path") and _is_body(fill) and (body is None or _area(b) > _area(body)):
            body = b
    ratio = 0.0
    if damage and body:
        ratio = sum(_area(d) for d in damage) / max(_area(body), 1.0)
    view = next((v for v, ws in VIEW_WORDS.items() if any(w in corpus.lower() for w in ws)), "unknown")
    # zone label: subtitle "Zone a analyser : X" or "X : aucun dommage"
    zone = None
    for t in texts:
        if ":" in t:
            left, right = [s.strip() for s in t.split(":", 1)]
            zone = right if left.lower().startswith("zone") else left
            break
    if zone is None and damage and body:  # positional fallback
        cx = (damage[0][0] + damage[0][2]) / 2
        third = (cx - body[0]) / max(body[2] - body[0], 1)
        zone = f"{view} - {'first' if third < 1/3 else 'middle' if third < 2/3 else 'last'} third"
    return {"corpus": corpus, "text_says_no_damage": bool(NO_DAMAGE_RE.search(corpus)),
            "damage_regions": len(damage), "damage_ratio": round(ratio, 4),
            "severity": severity_from_ratio(ratio) if damage else "none",
            "view": view, "zone": zone or view, "body_found": body is not None}


def analyze_raster(path: Path) -> dict:
    from PIL import Image
    with Image.open(path) as im:
        w, h = im.size
    if min(w, h) < 200:
        raise ValueError(f"image too small ({w}x{h})")
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"no vision model at {MODEL_PATH} (train it with notebooks/vehide_yolo_training.ipynb)")
    from ultralytics import YOLO  # optional dependency
    res = YOLO(str(MODEL_PATH))(str(path), verbose=False)[0]
    dets = []
    for box, cls, conf in zip(res.boxes.xyxy.tolist(), res.boxes.cls.tolist(), res.boxes.conf.tolist()):
        dets.append({"class": res.names[int(cls)], "conf": float(conf), "bbox": box})
    ratio = sum(_area(d["bbox"]) for d in dets) / float(w * h)
    zone = "unknown"
    if dets:
        cx = (dets[0]["bbox"][0] + dets[0]["bbox"][2]) / 2 / w
        zone = "left part of photo" if cx < 1/3 else "centre of photo" if cx < 2/3 else "right part of photo"
    return {"detections": dets, "damage_regions": len(dets), "damage_ratio": round(ratio, 4),
            "severity": severity_from_ratio(ratio) if dets else "none", "view": "unknown", "zone": zone,
            "mean_conf": sum(d["conf"] for d in dets) / len(dets) if dets else 0.6, "text_says_no_damage": False}


def run_image_agent(att: dict) -> tuple[list[Evidence], list[AgentError]]:
    path, ref = Path(att["path"]), att["ref"]
    name = Path(ref).name
    eid = f"ev-image-{slug(Path(name).stem)}"
    try:
        if path.suffix.lower() == ".svg":
            r = analyze_svg(path)
            backend = "svg-geometry"
            if not r["body_found"]:
                return [], [AgentError(agent="image_agent", state="low_quality", detail="no vehicle found in image", source_ref=ref)]
            geometric_damage = r["damage_regions"] > 0
            conflict = geometric_damage and r["text_says_no_damage"]
            conf = 0.5 if conflict else (0.9 if geometric_damage else (0.88 if r["text_says_no_damage"] else 0.75))
        else:
            r = analyze_raster(path)
            backend = "yolo-vehide"
            conflict = False
            conf = round(min(0.95, r["mean_conf"]), 2)
    except ET.ParseError as e:
        return [], [AgentError(agent="image_agent", state="low_quality", detail=f"unreadable image: {e}", source_ref=ref)]
    except (FileNotFoundError, ImportError) as e:
        return [], [AgentError(agent="image_agent", state="extraction_failed", detail=str(e), source_ref=ref)]
    except Exception as e:
        return [], [AgentError(agent="image_agent", state="low_quality", detail=f"image analysis failed: {e}", source_ref=ref)]

    sev = r["severity"]
    text = (f"The image shows {sev} damage on {r['zone']} ({r['view']} view)." if sev != "none"
            else f"The image ({r['view']} view, {r['zone']}) shows no notable damage.")
    if conflict:
        text += " Warning: the image text says 'no damage' but a damage region was detected."
    attrs = {"kind": "image_damage", "zone": r["zone"], "zone_slug": slug(r["zone"]), "view": r["view"],
             "severity": sev, "damage_ratio": r["damage_ratio"], "damage_regions": r["damage_regions"],
             "backend": backend, "conflict": conflict}
    if "detections" in r:
        attrs["detections"] = r["detections"]
    return [Evidence(evidence_id=eid, source_type="image", source_ref=f"{name}#{slug(r['zone'])}",
                     claim=text, confidence=conf, attributes=attrs)], []
