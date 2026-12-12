"""One-view CAD sheet. camera points from part to viewer, right points to sheet right."""
from pathlib import Path
import cadquery as cq
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

def draw(shape, camera, right, title, features=(), section_at=None):
    """features is a list of ((world_x,world_y,world_z), measured label) pairs.
    section_at is an optional world point on a cut plane perpendicular to camera.
    """
    cam=np.asarray(camera,float);cam/=np.linalg.norm(cam)
    r=np.asarray(right,float);r-=cam*np.dot(r,cam);r/=np.linalg.norm(r)
    u=np.cross(cam,r)
    if section_at is not None:
        plane=cq.Plane(origin=tuple(section_at),xDir=tuple(r),normal=tuple(cam))
        span=shape.BoundingBox().DiagonalLength*4
        cutter=cq.Workplane(plane).rect(span,span).extrude(-span).val()
        shape=shape.intersect(cutter)
    algo=project_edges(shape,cam,r)
    curves=[]
    for comp in [algo.VCompound(),algo.OutLineVCompound()]:
        if comp.IsNull():continue
        for e in cq.Shape.cast(comp).Edges():
            vs=e.sample(2 if e.geomType()=='LINE' else 96)[0]
            pts=[(v.x,v.y) for v in vs]
            if e.IsClosed() and pts:pts.append(pts[0])
            if len(pts)>1:curves.append(pts)
    pts=np.array([p for line in curves for p in line])
    lo=pts.min(axis=0);hi=pts.max(axis=0);extent=hi-lo
    factor=min(1050/max(extent[0],1e-9),755/max(extent[1],1e-9))
    def px(p):
        return (int(680+(p[0]-(lo[0]+hi[0])/2)*factor),int(565-(p[1]-(lo[1]+hi[1])/2)*factor))
    out=Image.new('RGB',(1700,1080),'white');d=ImageDraw.Draw(out)
    def font(size):
        return ImageFont.truetype('DejaVuSans.ttf',size)
    ink='#17252d';blue='#25548c'
    for curve in curves:d.line([px(p) for p in curve],fill=ink,width=3)
    d.text((60,35),title,font=font(33),fill=ink)
    d.text((60,90),'Dimensions in mm',font=font(22),fill=blue)
    x1,y1=px(lo);x2,y2=px(hi)
    for x in (x1,x2):d.line([(x,y2-5),(x,y2-42)],fill=blue,width=2)
    d.line([(x1,y2-32),(x2,y2-32)],fill=blue,width=2)
    for x,s in [(x1,1),(x2,-1)]:d.polygon([(x,y2-32),(x+12*s,y2-36),(x+12*s,y2-28)],fill=blue)
    d.text(((x1+x2)/2,y2-45),f'{extent[0]:.4g}',font=font(24),anchor='ms',fill=blue)
    for y in (y1,y2):d.line([(x1-5,y),(x1-46,y)],fill=blue,width=2)
    d.line([(x1-37,y1),(x1-37,y2)],fill=blue,width=2)
    for y,s in [(y2,1),(y1,-1)]:d.polygon([(x1-37,y),(x1-41,y+12*s),(x1-33,y+12*s)],fill=blue)
    d.text((x1-45,(y1+y2)/2),f'{extent[1]:.4g}',font=font(22),anchor='rm',fill=blue)
    targets=[]
    for point,label in features:
        xyz=np.asarray(point,float)
        targets.append((px((r@xyz,u@xyz)),label))
    for i,((x,y),label) in enumerate(sorted(targets,key=lambda xy:xy[0][1])):
        yy=int(215+(i+0.5)*660/max(1,len(targets)))
        d.line([(x,y),(1240,yy),(1260,yy)],fill=blue,width=2)
        d.ellipse((x-3,y-3,x+3,y+3),fill=blue)
        import textwrap
        d.multiline_text((1270,yy-14),'\n'.join(textwrap.wrap(str(label),28)),font=font(21),fill=blue,spacing=5)
    Path('/logs/artifacts').mkdir(exist_ok=True,parents=True)
    out.save('/logs/artifacts/drawing.png')

def project_edges(shape,cam,right):
    algo=HLRBRep_Algo()
    algo.Add(shape.wrapped)
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0,0,0),gp_Dir(*cam),gp_Dir(*right))))
    algo.Update();algo.Hide()
    return HLRBRep_HLRToShape(algo)
