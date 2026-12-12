"""Score image-only reconstruction; drawing dimensions remain private."""
import json
from pathlib import Path
import subprocess
import tempfile
import shutil
import sys
from collections import Counter

import cadquery as cq
import ezdxf
from PIL import Image, ImageChops
from cadbench_geometry import measure

OUT = Path("/logs/artifacts")
LOG = Path("/logs/verifier")
checks = {}
metrics = {}
errors = {}


def read_solid(path):
    shape = cq.importers.importStep(str(path)).val()
    solids = shape.Solids()
    if len(solids) != 1 or not shape.isValid():
        raise ValueError("Expected one valid solid")
    return solids[0]


gold = read_solid(Path(__file__).with_name("gold.step"))
try:
    part = read_solid(OUT / "part.step")
    checks["one_valid_solid"] = True
    metrics.update(measure(part, gold))
except Exception as e:
    checks["step_geometry"] = False
    errors["step"] = str(e)
def drawing_segments(dwg, tmp):
    dxf = tmp / (dwg.stem + ".dxf")
    subprocess.run(["dwg2dxf", "-o", str(dxf), str(dwg)], check=True)
    segments = Counter()
    for e in ezdxf.readfile(dxf).modelspace():
        if e.dxftype() != "LINE":
            raise ValueError("Unexpected drawing entity")
        a, b = [(round(p.x, 4), round(p.y, 4)) for p in (e.dxf.start, e.dxf.end)]
        segments[(e.dxf.layer, tuple(sorted((a,b))))] += 1
    return segments


checks.update(png_matches_step=False, dwg_matches_step=False)
try:
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        expected = tmp / "expected.step"
        shutil.copyfile(OUT / "part.step", expected)
        subprocess.run([sys.executable, "/app/export_views.py", str(expected)], check=True)
        try:
            with Image.open(OUT / "part.png") as actual, Image.open(expected.with_suffix(".png")) as ref:
                checks["png_matches_step"] = (actual.format == "PNG" and actual.size == ref.size and
                    ImageChops.difference(actual.convert("RGB"), ref.convert("RGB")).getbbox() is None)
        except Exception as e:
            errors["png"] = str(e)
        ref_segments = drawing_segments(expected.with_suffix(".dwg"), tmp)
        checks["dwg_matches_step"] = (bool(ref_segments) and
            drawing_segments(OUT / "part.dwg", tmp) == ref_segments)
except Exception as e:
    errors["views"] = str(e)

LOG.mkdir(parents=True, exist_ok=True)
report = dict(checks=checks, metrics=metrics, errors=errors)
(LOG/"inspection.json").write_text(json.dumps(report, indent=2))
(LOG/"reward.json").write_text(json.dumps({"surface_iou": metrics.get("surface_iou", 0.0)}))
print(json.dumps(report, indent=2))
