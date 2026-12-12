"""Export the isometric PNG and orthographic DWG beside a STEP file."""
from pathlib import Path
import subprocess
import sys
import tempfile

import cadquery as cq
import numpy as np
from PIL import Image
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt


def projected_edges(shape, direction):
    algo = HLRBRep_Algo()
    algo.Add(shape.wrapped)
    axes = gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*direction), gp_Dir(1, 0, 0))
    algo.Projector(HLRAlgo_Projector(axes))
    algo.Update()
    algo.Hide()
    views = HLRBRep_HLRToShape(algo)
    for compound in (views.VCompound(), views.OutLineVCompound()):
        if not compound.IsNull():
            yield from cq.Shape.cast(compound).Edges()


def render(shape, path):
    # Orthographic projection with a depth buffer for occluded faces.
    camera = np.array([0.48, -1.0, 0.57])
    camera /= np.linalg.norm(camera)
    right = np.cross([0, 0, 1], camera)
    right /= np.linalg.norm(right)
    up = np.cross(camera, right)
    verts, faces = shape.tessellate(shape.BoundingBox().DiagonalLength / 2000, 0.08)
    points = np.array([p.toTuple() for p in verts])
    uv = np.column_stack((points @ right, -points @ up))
    uv = (uv - uv.min(axis=0)) * (1240 / np.ptp(uv, axis=0).max()) + 65
    width, height = np.ceil(uv.max(axis=0) + 65).astype(int)
    pixels = np.full((height, width), 255, dtype=np.uint8)
    depth = np.full(pixels.shape, -np.inf)
    light = np.array([-0.35, -0.45, 0.82])
    z = points @ camera
    for tri in np.asarray(faces):
        a, b, c = points[tri]
        normal = np.cross(b-a, c-a)
        if normal @ camera <= 0:
            continue
        normal /= max(np.linalg.norm(normal), 1e-12)
        gray = int(117 + 90 * max(0, normal @ light))
        screen = uv[tri]
        x0, y0 = np.floor(screen.min(axis=0)).astype(int)
        x1, y1 = np.ceil(screen.max(axis=0)).astype(int) + 1
        y, x = np.ogrid[y0:y1, x0:x1]
        (ax, ay), (bx, by), (cx, cy) = screen
        det = (by-cy)*(ax-cx) + (cx-bx)*(ay-cy)
        if abs(det) < 1e-9:
            continue
        u = ((by-cy)*(x+.5-cx) + (cx-bx)*(y+.5-cy))/det
        v = ((cy-ay)*(x+.5-cx) + (ax-cx)*(y+.5-cy))/det
        w = 1-u-v
        za, zb, zc = z[tri]
        distance = u*za + v*zb + w*zc
        region = depth[y0:y1, x0:x1]
        visible = (u >= 0) & (v >= 0) & (w >= 0) & (distance > region)
        region[visible] = distance[visible]
        pixels[y0:y1, x0:x1][visible] = gray
    img = Image.fromarray(pixels)
    img.resize((img.width//2, img.height//2), Image.Resampling.LANCZOS).save(path)


def export(step):
    shape = cq.importers.importStep(str(step)).val()
    render(shape, step.with_suffix(".png"))
    commands = ["version 2000"]

    bounds = shape.BoundingBox()
    for direction, shift in (
        ((0, -1, 0), 0),
        ((0, 0, 1), bounds.zmin - bounds.ymax - bounds.zlen * 0.3),
    ):
        for edge in projected_edges(shape, direction):
            pts = edge.sample(2 if edge.geomType() == "LINE" else 80)[0]
            coords = [(p.x, p.y + shift) for p in pts]
            if edge.IsClosed():
                coords.append(coords[0])
            for a, b in zip(coords, coords[1:]):
                if a != b:
                    commands.append(f"line ({a[0]:.8f} {a[1]:.8f} 0) ({b[0]:.8f} {b[1]:.8f} 0)")
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "drawing.txt"
        script.write_text("\n".join(commands) + "\n")
        subprocess.run(["dwgadd", "-o", str(step.with_suffix(".dwg")), str(script)], check=True)



if __name__ == "__main__":
    export(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/logs/artifacts/part.step"))
