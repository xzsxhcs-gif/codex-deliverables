"""Redraw the expedition's original replaceable UI engravings (Python + Pillow).

Every mark is drawn on the native grid. The PNGs are straight-alpha sRGB with
binary transparency, so small marks remain crisp at nearest-neighbour zooms.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'public/assets/ui/glyphs'
REGISTRY = ROOT / 'src/assets/glyphs.json'

# Shared material ramps. The light consistently enters from the upper left.
INK, D, BR, CL, GO, HI, GL = '#1c1917', '#352720', '#654830', '#977149', '#c69c61', '#e8c58a', '#f7e5af'
SL, IR, ST, PE, SI = '#302e2d', '#4c4c49', '#72716a', '#a39f8d', '#d4d0af'
RD, WR, RU, VE, OR = '#381c21', '#602c2c', '#91473b', '#b8644d', '#da8960'
WD, WO, WH = '#3d2b24', '#694331', '#977052'
TAU = math.tau


class Plate:
    def __init__(self, size=32):
        self.im = Image.new('RGBA', (size, size))
        self.drawer = ImageDraw.Draw(self.im)

    def poly(self, col, pts, border=None):
        self.drawer.polygon(pts, fill=col, outline=border)

    def line(self, col, pts, width=1):
        self.drawer.line(pts, fill=col, width=width)

    def rect(self, col, x, y, w=1, h=1):
        self.drawer.rectangle((x,y,x+w-1,y+h-1), fill=col)

    def oval(self, col, box, border=None, width=1):
        self.drawer.ellipse(box, fill=col, outline=border, width=width)

    def dot(self, col, x, y):
        self.drawer.point((round(x),round(y)), fill=col)


def point(x,y,r,a):
    return (round(x + r*math.cos(a)), round(y + r*math.sin(a)))


def octagon(cx,cy,rx,ry,steps=16):
    return [(round(cx + rx*math.cos(i*TAU/steps)),round(cy + ry*math.sin(i*TAU/steps))) for i in range(steps)]


def radial(d, x,y,ang,coords, col, border=None):
    ca, sa = math.cos(ang), math.sin(ang)
    pts = [(round(x+l*ca-w*sa),round(y+l*sa+w*ca)) for l,w in coords]
    d.poly(col, pts, border)


def wheel_base(d, cx,cy, compact=False):
    # Turned handles, paired wooden spokes, cast brass hoops and rivets.
    r = 18 if compact else 20
    for k in range(8):
        a = k*TAU/8
        radial(d,cx,cy,a,[(3,-2),(r-2,-2),(r+3,-1),(r+4,-2),(r+7,-2),(r+9,0),(r+7,2),(r+4,2),(r+3,1),(r-2,2),(3,2)],WO,INK)
        d.line(WH,[point(cx,cy,5,a),point(cx,cy,r+6,a)])
        end = point(cx,cy,r+6,a); d.rect(HI,end[0]-1,end[1]-1,2,1)
    d.oval(None, (cx-r,cy-r,cx+r,cy+r), INK, 5)
    d.oval(None, (cx-r+1,cy-r+1,cx+r-1,cy+r-1), BR, 3)
    d.oval(None, (cx-r+2,cy-r+2,cx+r-2,cy+r-2), GO, 1)
    for k in range(8):
        a = (k+.5)*TAU/8
        x,y=point(cx,cy,r-1,a)
        d.rect(D,x-1,y-1,3,3); d.dot(HI,x-1,y-1); d.dot(GO,x,y)
    d.oval(D,(cx-6,cy-6,cx+6,cy+6),INK)
    d.oval(BR,(cx-4,cy-4,cx+4,cy+4),GO)


def wheel():
    d=Plate(64); x=y=32
    wheel_base(d,x,y)
    # A divided eight-point wind rose, pointing north in oxblood and gold.
    for i in range(8):
        a = i*TAU/8 - math.pi/2
        length = 24 if i%2==0 else 13
        tip=point(x,y,length,a); left=point(x,y,4,a-math.pi/2); right=point(x,y,4,a+math.pi/2)
        d.poly(INK,[tip,left,point(x,y,3,a+math.pi),right]); d.poly(RU if i==0 else GO,[tip,left,(x,y)]); d.poly(WR if i==0 else BR,[tip,(x,y),right]); d.line(VE if i==0 else HI,[left,tip])
    d.oval(INK,(28,28,36,36)); d.oval(CL,(29,29,35,35),GO); d.rect(HI,30,30,3); d.rect(GL,31,30)
    return d


def crest():
    d=Plate(64); wheel_base(d,31,29,True)
    # Curling crimson pennants frame the shoulder plates.
    d.poly(WR,[(4,44),(17,40),(26,41),(29,46),(19,49),(10,52),(4,51),(8,48)],INK)
    d.line(VE,[(6,45),(14,43),(21,42)]); d.line(RU,[(8,50),(17,47),(22,46)],2)
    d.poly(WR,[(36,42),(46,39),(60,44),(55,46),(60,51),(51,50),(41,48),(35,46)],INK)
    d.line(VE,[(42,42),(47,41),(57,44)]); d.line(RU,[(43,46),(50,47),(56,49)])
    # Engrailed black shield and gilt rim behind the helm.
    shield=[(15,22),(23,18),(31,20),(39,18),(48,22),(46,40),(42,49),(36,55),(31,59),(24,54),(18,47)]
    d.poly(INK,shield); d.poly(CL,[(17,23),(23,20),(31,22),(39,20),(46,23),(44,40),(40,48),(31,56),(23,50),(19,44)]); d.poly(SL,[(20,25),(24,23),(31,25),(39,22),(43,24),(42,39),(38,46),(31,53),(25,47),(21,42)])
    d.line(HI,[(17,25),(19,42),(23,49),(29,54)]); d.line(ST,[(23,37),(24,44),(29,48)]); d.line(GO,[(31,52),(35,48),(41,43)])
    # Salt-bleached skull below a riveted dark corsair helm.
    d.poly(BR,[(19,23),(24,18),(31,16),(40,19),(44,25),(42,32),(40,37),(37,38),(36,43),(32,46),(27,43),(25,38),(22,37),(20,32)],INK)
    d.poly(GO,[(21,24),(24,20),(33,19),(40,22),(41,27),(38,32),(39,35),(35,37),(34,42),(29,42),(27,37),(22,34)])
    d.poly(HI,[(22,23),(27,20),(34,21),(36,23),(33,26),(28,27),(24,26)]); d.poly(HI,[(22,30),(25,28),(28,31),(28,34),(24,35),(22,33)]); d.poly(HI,[(33,32),(38,29),(38,32),(35,35),(32,35)])
    d.poly(INK,[(22,27),(26,27),(30,29),(29,32),(27,33),(23,31)]); d.poly(INK,[(32,29),(38,26),(41,26),(38,31),(34,32),(32,31)])
    d.line(BR,[(22,26),(25,25),(30,28)]); d.line(D,[(33,28),(38,25),(41,25)])
    d.rect(RU,25,29,2); d.rect(OR,25,29); d.rect(RU,35,29,2); d.dot(OR,36,29)
    d.poly(D,[(30,31),(32,32),(34,35),(31,34),(29,35)]); d.line(GL,[(22,32),(24,34),(26,34)]); d.line(GL,[(34,34),(37,32)])
    d.line(INK,[(25,36),(28,37),(32,37),(37,35)]); d.poly(BR,[(27,38),(36,37),(35,42),(32,44),(28,42)]);
    for i,(x,y) in enumerate([(27,36),(29,37),(31,37),(33,37),(35,36)]):
        d.rect(HI if i<3 else GO,x,y,1,3)
    d.line(HI,[(28,41),(30,42),(33,42)]); d.dot(GL,23,30)
    # Forged kettle-helm and thin gilt brow. Crest ridge higher than skull.
    d.poly(IR,[(17,26),(19,22),(20,18),(24,13),(29,12),(31,8),(34,11),(39,13),(42,16),(44,22),(47,24),(45,27),(40,25),(34,24),(29,26),(22,25)],INK)
    d.poly(ST,[(20,22),(23,16),(27,14),(29,14),(27,19),(25,22)]); d.line(PE,[(21,21),(23,17),(26,15)]); d.poly(SL,[(30,14),(37,14),(40,17),(41,21),(32,21)])
    d.poly(CL,[(29,13),(31,9),(33,12),(33,22),(29,24)],INK); d.line(HI,[(31,11),(30,16),(30,21)]);
    d.line(CL,[(18,24),(24,22),(29,23),(34,21),(41,21),(45,24)],2); d.line(HI,[(19,23),(24,22),(28,23)]); d.line(GO,[(35,21),(40,21)])
    for x,y in [(23,21),(27,21),(36,20),(40,20)]: d.dot(HI,x,y)
    d.dot(GL,30,13); return d


def coin():
    d=Plate(64)
    d.poly(D,octagon(32,34,27,26,20),INK); d.poly(BR,octagon(31,32,27,26,20),INK)
    d.poly(GO,octagon(31,30,26,25,20),D); d.poly(CL,octagon(31,30,23,22,20),HI)
    d.poly(BR,octagon(31,30,20,19,20),D); d.poly(CL,octagon(30,29,18,17,20));
    for i in range(30):
        a=TAU*i/30; x,y=point(31,30,22,a); d.rect(BR,x,y,2,2); d.dot(HI,x,y)
    d.line(GL,[(8,21),(10,16),(15,11),(21,8),(26,6)]); d.line(HI,[(42,10),(47,13),(50,16)])
    for i in range(15):
        a=(i+.5)*math.pi/15; x=round(32+26*math.cos(a)); y=round(33+25*math.sin(a)); d.line(D,[(x,y),(x-1,y+2)]); d.dot(CL,x-1,y)
    # Raised anchor: dark offset, highlight ridge and a blunt shank.
    def mark(dx,dy,col):
        points=[(30,21),(33,21),(33,26),(39,25),(40,28),(33,29),(33,40),(38,38),(42,33),(40,33),(45,30),(45,36),(43,35),(41,39),(37,42),(32,44),(31,47),(29,44),(23,42),(18,38),(16,34),(14,36),(14,29),(20,33),(18,34),(22,37),(28,40),(28,30),(23,31),(22,28),(29,27)]
        d.poly(col,[(x+dx,y+dy) for x,y in points]); d.oval(None,(27+dx,15+dy,35+dx,23+dy),col,3)
    mark(1,2,D); mark(-1,-1,HI); mark(0,0,GO); d.line(GL,[(28,17),(30,15),(32,15)]); d.line(HI,[(29,30),(29,39)]); d.line(HI,[(17,33),(21,38),(25,40)]); d.line(BR,[(33,30),(33,39)]); d.dot(GL,22,28)
    return d


def blade(d,flipped=False):
    def p(pts): return [(31-x if flipped else x,y) for x,y in pts]
    d.poly(ST,p([(5,3),(11,7),(23,20),(22,22),(19,21),(7,10)]),INK)
    d.line(SI if not flipped else PE,p([(6,5),(9,9),(20,20)])); d.line(PE if not flipped else ST,p([(8,6),(12,10),(21,20)]))
    d.poly(GO,p([(17,22),(18,20),(20,21),(22,19),(21,18),(22,16),(24,19),(24,21),(21,24),(19,25)]),D)
    d.line(HI,p([(18,21),(19,22),(21,21)])); d.line(WO,p([(22,22),(28,28)]),3); d.line(BR,p([(22,21),(28,27)]));
    for x in (23,25,27): d.line(GO,p([(x,x+1),(x+1,x)]))
    d.poly(CL,p([(25,28),(28,25),(29,27),(29,29),(27,30)]),D); d.dot(HI,*p([(28,27)])[0])


def blades():
    d=Plate(); blade(d,True); blade(d); return d


def forge():
    d=Plate(); d.poly(IR,[(1,13),(8,13),(9,11),(27,11),(29,13),(28,16),(22,18),(20,21),(22,24),(26,25),(27,28),(9,28),(10,25),(14,23),(14,18),(9,17),(7,16)],INK)
    d.line(SI,[(2,13),(8,13),(10,11),(27,11)]); d.line(PE,[(6,15),(10,15),(12,14),(26,14)]); d.poly(ST,[(15,17),(20,16),(18,21),(19,24),(13,24)]); d.line(PE,[(11,26),(15,25),(22,25)])
    d.line(D,[(13,15),(21,5)],4); d.line(WH,[(13,14),(21,4)],2); d.poly(CL,[(17,2),(19,1),(25,6),(24,9),(22,10),(16,5)],INK); d.line(HI,[(17,3),(19,2),(24,6)]); d.line(BR,[(19,5),(23,8)])
    d.rect(GL,6,10,2); d.dot(GO,5,8); return d


def book():
    d=Plate(); d.poly(D,[(4,7),(18,3),(26,5),(29,24),(15,29),(6,26)],INK); d.poly(HI,[(6,22),(17,18),(27,21),(28,25),(15,28),(7,26)],BR); d.line(CL,[(8,24),(15,26),(27,23)]); d.line(GO,[(15,27),(25,24)])
    d.poly(WR,[(3,7),(17,3),(25,5),(27,22),(14,26),(6,24)],INK); d.poly(RU,[(6,8),(17,5),(23,6),(25,20),(14,24),(7,22)]); d.line(WR,[(8,9),(11,20),(14,23)]); d.line(VE,[(5,8),(17,4),(23,5)]); d.line(GO,[(5,9),(7,8),(8,14)]); d.line(GO,[(21,7),(23,7),(23,10)]); d.line(HI,[(22,19),(25,18),(25,20),(22,21)])
    d.line(CL,[(12,14),(21,12)]); d.poly(GO,[(16,8),(17,12),(21,13),(17,15),(16,20),(14,16),(11,15),(15,13)]); d.line(HI,[(16,10),(16,13),(13,15)]); d.poly(WR,[(18,25),(21,24),(22,29),(20,28),(18,30)],INK); return d


def gear():
    d=Plate(); pts=[]
    for j in range(8):
        for off,r in [(-.44,9),(-.25,9),(-.22,13.6),(.2,13.6),(.23,9),(.44,9)]: pts.append(point(16,16,r,(j+off)*TAU/8))
    d.poly(CL,pts,INK); d.line(HI,pts[24:45]); d.line(GO,pts[2:10]); d.oval(IR,(8,8,24,24),BR,2); d.oval(None,(9,9,23,23),GO,1); d.oval(INK,(12,12,20,20),HI); d.oval(SL,(14,14,19,19));
    for i in range(8):
        x,y=point(16,16,8,i*TAU/8+math.pi/8); d.dot(HI,x,y)
    return d


def speaker(mute=False):
    d=Plate(); d.poly(CL,[(3,12),(8,12),(16,5),(18,6),(18,26),(15,26),(8,20),(3,20)],INK); d.poly(GO,[(5,13),(9,13),(15,8),(15,22),(9,18),(5,18)]); d.line(HI,[(4,12),(8,12),(15,6)]); d.line(BR,[(8,15),(8,18),(14,23)]); d.rect(HI,5,13,2,3); d.line(BR,[(16,9),(16,22)])
    if mute:
        for p in [[(21,12),(28,20)],[(28,12),(21,20)]]: d.line(D,[(x+1,y+1) for x,y in p],3); d.line(VE,p,2)
        d.dot(HI,21,12)
    else:
        for p in [[(20,11),(23,14),(23,18),(20,21)],[(23,7),(27,11),(29,15),(29,17),(27,21),(23,25)]]:
            d.line(D,[(x+1,y+1) for x,y in p],2); d.line(GO,p,2); d.dot(HI,*p[0])
    return d


def fullscreen():
    d=Plate();
    for i in range(4):
        mx,my=((-1 if i%2 else 1),(-1 if i//2 else 1)); cx,cy=16,16
        def tr(ps): return [(cx+mx*x,cy+my*y) for x,y in ps]
        p=tr([(-12,-5),(-12,-12),(-5,-12),(-5,-10),(-9,-10),(-8,-8),(-9,-7),(-10,-8),(-10,-5)])
        d.poly(CL,p,INK); d.line(HI,tr([(-12,-6),(-12,-12),(-6,-12)])); d.dot(GL,*tr([(-11,-11)])[0])
    return d


def heart():
    d=Plate(); h=[(3,9),(6,5),(10,4),(14,6),(16,8),(19,5),(24,4),(28,7),(29,13),(27,18),(23,22),(16,28),(10,23),(5,18),(3,15)]
    d.poly(WR,h,INK); d.poly(RU,[(5,9),(8,6),(12,7),(16,11),(19,7),(24,6),(27,9),(27,14),(23,20),(16,25),(10,20),(6,16)]); d.poly(VE,[(7,9),(9,7),(12,8),(12,10),(9,11),(7,15),(6,12)]); d.line(OR,[(7,10),(9,8),(11,8)]); d.line(RD,[(15,24),(19,21),(23,18)]); d.dot(HI,8,9); return d


def health():
    d=Plate(); d.poly(BR,[(4,7),(10,6),(16,3),(22,6),(28,7),(27,16),(24,22),(16,28),(9,23),(5,17)],INK)
    d.poly(RD,[(6,8),(11,8),(16,5),(21,8),(26,8),(25,16),(22,21),(16,26),(10,21),(7,16)]); d.line(HI,[(5,9),(7,17),(10,21)]); d.line(GO,[(15,5),(16,4),(21,6)]); d.poly(VE,[(13,9),(18,9),(18,13),(22,13),(22,17),(18,17),(18,21),(13,21),(13,17),(9,17),(9,13),(13,13)],D); d.line(OR,[(10,14),(14,14),(14,10),(17,10)]); return d


def bolt():
    d=Plate(); d.poly(CL,[(18,2),(25,2),(20,11),(27,11),(23,15),(13,23),(7,29),(11,19),(15,15),(7,16)],D); d.poly(GO,[(18,4),(22,4),(17,12),(22,12),(12,21),(17,14),(10,14)]); d.line(GL,[(9,14),(18,3),(23,3)]); d.line(HI,[(18,12),(23,12),(15,19)]); return d


def claw():
    d=Plate();
    for i,(x,y) in enumerate([(4,27),(10,28),(17,26)]):
        d.poly(WR,[(x,y),(x+2,y-8),(x+5,y-14),(x+11,y-21),(x+14,y-23),(x+8,y-13),(x+4,y-4)],INK); d.poly(RU,[(x+2,y-4),(x+4,y-12),(x+11,y-20),(x+7,y-12)]); d.line(OR,[(x+4,y-11),(x+7,y-15),(x+12,y-21)]); d.dot(HI,x+10,y-19)
    return d


def flame():
    d=Plate(); d.poly(WR,[(5,20),(8,14),(9,17),(11,14),(11,10),(15,14),(17,10),(17,6),(20,2),(21,8),(25,12),(24,9),(28,16),(28,21),(26,25),(21,28),(12,28),(7,25)],INK)
    d.poly(VE,[(8,19),(10,17),(11,20),(15,15),(14,12),(17,14),(20,7),(22,12),(25,15),(26,20),(24,24),(18,27),(12,26),(9,24)]); d.poly(GO,[(12,21),(14,18),(14,21),(18,16),(19,12),(22,17),(24,20),(22,24),(18,26),(14,25)]); d.poly(HI,[(15,23),(18,19),(19,16),(21,20),(21,22),(18,25),(16,25)]); d.dot(GL,18,23); d.rect(OR,7,11,1,2); d.dot(GO,24,6); return d


def blood():
    d=Plate(); d.poly(WR,[(17,2),(18,7),(22,12),(25,17),(26,21),(24,25),(20,28),(13,28),(9,26),(6,22),(7,17),(11,12),(15,7)],INK); d.poly(RU,[(16,8),(18,9),(22,16),(23,20),(22,24),(19,26),(13,26),(9,23),(9,19)]); d.poly(VE,[(12,15),(16,10),(14,16),(12,19),(12,22),(10,23),(9,20)]); d.line(OR,[(10,20),(11,17),(13,15)]); d.dot(HI,10,19); d.line(RD,[(16,26),(20,25),(23,22)]); return d


def boots():
    d=Plate(); d.poly(WO,[(10,3),(23,4),(23,7),(21,8),(20,13),(23,17),(23,21),(27,21),(29,24),(28,27),(19,28),(11,26),(7,23),(8,19),(10,15)],INK)
    d.poly(WR,[(11,5),(21,6),(19,12),(13,14),(10,12)]); d.line(GO,[(10,4),(21,5),(22,6)]); d.poly(WH,[(10,14),(19,11),(19,14),(12,17),(10,16)]); d.line(HI,[(11,14),(18,12)]); d.poly(CL,[(13,16),(17,14),(19,16),(14,19)]); d.rect(D,15,16,2,2); d.dot(HI,14,16); d.poly(WH,[(10,18),(13,21),(18,23),(23,23),(26,22),(28,24),(26,25),(19,26),(12,24),(9,22)]); d.line(GO,[(13,23),(19,25),(26,25)]); d.line(D,[(6,23),(12,26),(20,28),(29,26)],2); return d


def hourglass():
    d=Plate(); d.poly(PE,[(7,5),(25,5),(24,9),(21,13),(18,16),(21,19),(24,23),(25,27),(7,27),(8,23),(11,19),(14,16),(11,13),(8,9)],INK)
    d.poly(SL,[(10,6),(22,6),(21,10),(18,13),(16,15),(13,12),(11,10)]); d.poly(IR,[(11,25),(12,22),(16,18),(20,22),(22,25)]); d.poly(GO,[(12,10),(20,10),(17,13),(16,15)]); d.poly(GO,[(10,25),(13,23),(16,20),(20,23),(22,25)]); d.line(HI,[(12,24),(16,21),(18,23)]); d.line(SI,[(9,7),(10,9),(11,11)]); d.rect(GO,16,16,1,3)
    for y in (3,26): d.poly(BR,[(6,y),(25,y),(26,y+1),(25,y+3),(6,y+3),(5,y+2)],INK); d.line(HI,[(7,y),(23,y)])
    return d


def guard():
    d=Plate(); d.poly(CL,[(3,6),(10,6),(16,2),(23,5),(28,6),(27,16),(24,22),(16,29),(7,23),(4,17)],INK); d.poly(IR,[(6,8),(11,8),(16,5),(22,8),(25,8),(24,16),(21,21),(16,25),(10,21),(7,16)]); d.poly(ST,[(8,9),(12,9),(15,7),(15,22),(11,19),(8,15)]); d.poly(SL,[(17,8),(22,10),(23,10),(22,16),(20,20),(17,23)]); d.line(HI,[(4,7),(10,7),(16,3)]); d.line(GO,[(5,10),(6,17),(10,22),(15,26)]); d.line(GO,[(16,6),(16,24)]);
    for x,y in [(8,10),(23,10),(8,16),(22,16),(16,23)]: d.dot(PE,x,y)
    return d


def target():
    d=Plate(); d.oval(BR,(4,6,25,27),INK); d.oval(WR,(6,8,23,25),GO); d.oval(None,(9,11,20,22),HI,2); d.oval(RU,(12,14,17,19),D); d.line(INK,[(16,17),(28,4)],3); d.line(HI,[(15,17),(27,5)]); d.poly(ST,[(23,8),(24,4),(27,2),(27,6),(29,6),(27,9),(23,10)],D); d.line(SI,[(24,7),(27,4)]); return d


def feather():
    d=Plate(); d.poly(PE,[(5,25),(6,18),(10,12),(17,7),(27,3),(26,9),(24,13),(21,13),(22,15),(17,18),(14,18),(15,19),(9,23)],INK); d.poly(SI,[(7,20),(9,15),(14,10),(22,6),(25,5),(22,9),(18,10),(16,13),(12,14)]); d.line(BR,[(4,28),(9,22),(17,14),(24,7)],2); d.line(HI,[(5,26),(10,20),(17,13)]); d.line(ST,[(16,16),(20,15)]); return d


def skull():
    d=Plate(); d.poly(CL,[(6,8),(9,5),(15,3),(22,4),(26,8),(28,13),(26,18),(25,20),(22,20),(21,25),(17,28),(11,26),(10,22),(6,20),(4,16)],INK); d.poly(HI,[(7,9),(11,6),(17,5),(22,7),(25,10),(24,17),(21,20),(19,24),(13,24),(12,21),(7,18)]); d.poly(GL,[(7,10),(11,7),(17,6),(20,7),(18,9),(11,9)]); d.poly(D,[(6,13),(10,12),(14,15),(13,18),(10,19),(7,17)]); d.poly(D,[(17,15),(22,12),(26,12),(24,16),(21,18),(18,18)]); d.poly(BR,[(15,17),(18,20),(16,19),(14,20)]); d.line(D,[(11,21),(15,22),(20,21),(22,20)]);
    for x,y in [(13,21),(16,22),(19,21)]: d.rect(GO,x,y,1,3)
    d.line(GL,[(8,18),(11,20)]); d.dot(GL,18,20); return d


def anchor():
    d=Plate(); d.poly(CL,[(14,8),(17,8),(17,11),(22,11),(22,14),(17,14),(17,23),(20,22),(24,19),(22,19),(27,15),(27,22),(25,21),(22,25),(17,27),(15,29),(13,27),(9,25),(5,21),(4,22),(3,15),(9,19),(7,19),(10,22),(13,23),(13,14),(8,14),(8,11),(14,11)],INK); d.oval(None,(12,2,19,9),D,3); d.oval(None,(12,2,18,8),GO,2); d.line(HI,[(13,4),(15,3),(17,3)]); d.line(HI,[(9,12),(15,12),(15,9)]); d.line(GO,[(14,14),(14,23)]); d.line(HI,[(5,18),(8,22),(12,24)]); d.dot(HI,26,17); return d


def chest():
    d=Plate(); d.poly(WO,[(3,12),(6,8),(10,6),(24,6),(28,10),(29,22),(26,26),(7,27),(3,24)],INK); d.poly(WH,[(5,11),(9,8),(21,8),(24,11),(24,16),(5,17)]); d.line(WD,[(6,14),(24,13)]); d.poly(WD,[(5,18),(23,17),(23,24),(6,25)]); d.line(WH,[(6,19),(23,18)]); d.poly(BR,[(24,13),(27,11),(28,20),(25,23)]);
    for x in [7,19]: d.poly(CL,[(x,9),(x+2,8),(x+3,13),(x+3,24),(x+1,25),(x,15)],D); d.line(HI,[(x+1,10),(x+2,9),(x+2,14)])
    d.line(CL,[(5,17),(23,16),(28,13)],2); d.rect(D,13,15,4,6); d.rect(GO,13,15,4,4); d.rect(BR,14,16,2,2); d.dot(HI,13,15); return d


def roll():
    d=Plate(); d.poly(ST,[(4,19),(4,12),(7,8),(10,6),(16,5),(22,6),(26,9),(28,13),(28,18),(26,22),(23,23),(24,26),(16,24),(20,18),(21,21),(23,19),(24,15),(22,11),(18,9),(13,9),(9,11),(7,15),(7,18)],INK); d.line(SI,[(5,17),(5,12),(9,8),(13,6),(17,6),(21,7)]); d.line(PE,[(17,23),(21,19)]); d.line(IR,[(9,27),(13,26)]); d.line(ST,[(4,25),(10,23)]); d.line(PE,[(5,22),(11,20)]); d.poly(WH,[(11,14),(15,12),(19,13),(20,16),(18,19),(14,20),(11,18)],D); d.line(HI,[(12,16),(15,13),(17,13)]); return d


def star():
    d=Plate(); center=(16,16)
    for i in range(8):
        a=i*TAU/8-math.pi/2; length=14 if i%2==0 else 8; top=point(*center,length,a); left=point(*center,3,a-math.pi/2); right=point(*center,3,a+math.pi/2)
        d.poly(BR,[left,top,right,center],D); d.poly(HI,[center,left,top]); d.line(GO,[center,top]);
    d.rect(GL,15,15,2,2); d.dot(GO,6,6); d.dot(HI,25,23); return d


def key():
    d=Plate(); d.line(D,[(10,10),(26,26)],5); d.line(CL,[(9,10),(25,26)],3); d.line(HI,[(11,11),(25,25)]); d.poly(BR,[(19,22),(21,19),(24,17),(26,19),(23,21),(25,22),(27,21),(29,23),(25,27)],D); d.line(GO,[(21,22),(24,19),(25,19)]); d.oval(CL,(3,3,17,16),INK); d.oval(D,(6,6,13,13),HI); d.oval(None,(4,4,16,15),GO); d.rect(HI,6,5,4); d.dot(GL,5,7); d.line(D,[(14,14),(16,12)],2); d.line(GO,[(15,15),(17,13)]); return d


def navigation(back=False):
    d=Plate()
    if back:
        d.poly(CL,[(4,15),(14,6),(15,8),(15,12),(23,12),(27,15),(28,21),(24,23),(25,19),(23,17),(15,17),(15,23),(13,24)],INK); d.line(HI,[(5,15),(14,7)]); d.line(GO,[(15,13),(22,13),(26,16)])
    else:
        d.poly(CL,[(6,7),(8,5),(16,13),(23,6),(26,8),(18,16),(26,24),(23,26),(16,19),(8,26),(5,24),(13,16)],INK); d.line(HI,[(7,7),(8,6),(15,13)]); d.line(GO,[(17,14),(24,7)]); d.line(HI,[(6,24),(14,16)]); d.line(GO,[(18,18),(25,24)])
    return d


ICONS = {
    'crest':crest, 'wheel':wheel, 'blades':blades, 'forge':forge, 'book':book,
    'gear':gear,'sound':speaker,'muted':lambda:speaker(True),'fullscreen':fullscreen,
    'coin':coin,'health':health,'bolt':bolt,'claw':claw,'flame':flame,'blood':blood,
    'boots':boots,'hourglass':hourglass,'heart':heart,'guard':guard,'target':target,
    'feather':feather,'skull':skull,'anchor':anchor,'chest':chest,'roll':roll,
    'star':star,'key':key,'close':navigation,'back':lambda:navigation(True),
}


def main():
    OUT.mkdir(parents=True,exist_ok=True); REGISTRY.parent.mkdir(parents=True,exist_ok=True)
    registry={}
    for name,draw in ICONS.items():
        image=draw().im
        image.save(OUT/f'{name}.png',optimize=True)
        w,h=image.size
        registry[f'ui.{name}']={'path':f'assets/ui/glyphs/{name}.png','frame':[w,h],
                               'anchor':[w//2,h//2], 'animations':{'idle':{'row':0,'frames':1,'fps':1}},
                               'status':'temporary'}
    REGISTRY.write_text(json.dumps(registry,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
