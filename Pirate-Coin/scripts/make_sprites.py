"""Rebuild the original, replaceable pixel drawings using Pillow 10 or later.

Each frame is composed in whole pixels with a single light source above the left
shoulder. Art coordinates (and their alpha masks) never enter combat simulation.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import math
import random

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
TAU = math.tau
INK = "#171518"
DEEP = "#252025"
IRON_DARK = "#2a2c32"
IRON = "#45474b"
STEEL = "#6e7475"
EDGE = "#a6aaa0"
LIGHT = "#d5cbb2"
BURGUNDY = "#4a232b"
RED = "#7c3135"
RUST = "#a44b42"
ROSE = "#c66c50"
BRASS_DARK = "#795335"
BRASS = "#b58a50"
GOLD = "#e0b76a"
PALE = "#f5d991"
BONE_SHADE = "#867461"
BONE = "#c5b398"
IVORY = "#e8d9b5"
WOOD_DARK = "#402d28"
WOOD = "#704c39"
TIMBER = "#a2764d"
EMBER = "#e77039"

Point = tuple[int, int]
Points = list[Point] | tuple[Point, ...]


class Brush:
    def __init__(self, image: Image.Image, dx: int = 0, dy: int = 0):
        self.image = image
        self.draw = ImageDraw.Draw(image)
        self.dx, self.dy = dx, dy

    def local(self, dx: int, dy: int) -> Brush:
        return Brush(self.image, self.dx + dx, self.dy + dy)

    def points(self, points: Points) -> list[Point]:
        return [(round(x + self.dx), round(y + self.dy)) for x, y in points]

    def shape(self, color: str, points: Points, outline: str | None = INK):
        self.draw.polygon(self.points(points), fill=color, outline=outline)

    def line(self, color: str, points: Points, width: int = 1):
        self.draw.line(self.points(points), fill=color, width=width)

    def dot(self, color: str, x: int, y: int):
        self.draw.point((x + self.dx, y + self.dy), fill=color)

    def box(self, color: str, x0: int, y0: int, x1: int, y1: int, outline: str | None = None):
        self.draw.rectangle(self.points([(x0, y0), (x1, y1)]), fill=color, outline=outline)

    def oval(self, color: str, x0: int, y0: int, x1: int, y1: int, outline: str | None = INK):
        self.draw.ellipse(self.points([(x0, y0), (x1, y1)]), fill=color, outline=outline)

    def ring(self, color: str, x0: int, y0: int, x1: int, y1: int, width: int = 1):
        self.draw.ellipse(self.points([(x0,y0),(x1,y1)]), outline=color, width=width)


@dataclass(frozen=True)
class Motion:
    bob: int = 0
    lean: int = 0
    stride: int = 0
    arm: int = 0
    flare: int = 0


def pose(action: str, index: int, total: int) -> Motion:
    phase = index / total * TAU
    if action == "walk":
        stride = round(3 * math.sin(phase))
        # Contact, recoil, passing and high-point each use a different foot phase.
        bounce = [0,-1,-1,0,1,-1,-1,0][index % 8]
        return Motion(bounce, 1, stride, -stride, 2 + int(stride < 0))
    if action == "attack":
        lean = [-2, -2, 3, 4, 1][min(index, 4)]
        arm = [-2, -4, 4, 6, 1][min(index, 4)]
        return Motion(int(index == 1), lean, 2 * int(index in (2, 3)), arm, max(1, lean))
    if action == "hurt":
        return Motion(index, -2 + index, -1, -2, 2)
    if action == "roll":
        return Motion(2, 1, -2, -1, 4)
    if action == "death":
        return Motion(2, -1, -1, -1, 2)
    return Motion(int(index in (2, 3)), 0, 0, 0, int(index in (1, 2)))


def boot(b: Brush, x: int, y: int, bright: bool = True):
    b.shape(IRON if bright else IRON_DARK, [(x-2,y-7),(x+2,y-7),(x+2,y-2),(x+5,y),(x+5,y+1),(x-3,y+1),(x-2,y-2)])
    b.line(STEEL if bright else "#515052", [(x-1,y-6),(x+1,y-6)])
    b.line(EDGE if bright else IRON, [(x-1,y-4),(x-1,y-2)])
    b.line(WOOD, [(x-2,y-1),(x+1,y-1)])
    b.dot(BRASS, x, y-1)
    b.line(STEEL if bright else IRON, [(x+2,y),(x+4,y)])


def joint(b: Brush, x: int, y: int, lit: bool = True):
    b.shape(STEEL if lit else IRON, [(x-3,y),(x-1,y-3),(x+1,y-3),(x+3,y-1),(x+2,y+2),(x-1,y+2)])
    b.line(EDGE if lit else STEEL, [(x-2,y-1),(x-1,y-2),(x+1,y-2)])
    b.dot(BRASS, x+1, y+1)


def glove(b: Brush, x: int, y: int, open_hand: bool = False):
    b.shape(IRON, [(x-2,y-1),(x-1,y-3),(x+1,y-3),(x+2,y-1),(x+2,y+1),(x,y+2),(x-2,y+1)])
    b.line(STEEL, [(x-1,y-2),(x+1,y-2)])
    b.dot(LIGHT, x-1, y-1)
    if open_hand:
        b.line(EDGE, [(x+1,y),(x+3,y)])


def plate(b: Brush, x: int, y: int, back: bool = False):
    b.shape(IRON_DARK, [(x-4,y),(x-2,y-3),(x+1,y-4),(x+4,y-2),(x+5,y+1),(x+2,y+3),(x-3,y+2)])
    b.shape(IRON if back else STEEL, [(x-3,y),(x-1,y-2),(x+1,y-3),(x+3,y-1),(x+3,y),(x,y+1)], None)
    b.line(STEEL if back else EDGE, [(x-2,y-1),(x,y-2),(x+1,y-2)])
    b.line(BRASS_DARK, [(x-3,y+2),(x+1,y+3),(x+4,y+1)])
    b.dot(BRASS, x+2, y+2)


def bread_head(b: Brush, x: int, y: int):
    p = b.local(x,y)
    p.shape("#75492e", [(-4,3),(-4,0),(-2,-4),(0,-6),(2,-6),(4,-4),(5,-1),(5,5),(3,11),(1,13),(-4,12),(-5,9)])
    p.shape("#ba7b3d", [(-3,2),(-2,-2),(0,-4),(2,-5),(3,-4),(3,3),(1,9),(-1,12),(-3,11),(-4,8)], None)
    p.shape("#d7a056", [(-3,2),(-2,0),(-1,-3),(1,-4),(2,-4),(2,-2),(0,1),(-1,3),(-3,4)], None)
    p.line("#f1c579", [(-2,-1),(0,-4),(1,-4)])
    for yy in (0,5,9):
        p.line("#90552e", [(-3,yy+2),(-2,yy+1),(1,yy-1),(2,yy-1)])
        p.line("#f0be6f", [(-3,yy+3),(-1,yy+2),(1,yy)])
    p.dot("#f6d998", -3, 5)
    p.dot("#e5b16c", 2, 7)
    p.dot("#e9bc74", 0, 11)
    p.dot("#9e6538", 3, 2)


def hero(b: Brush, action: str, i: int, total: int):
    m = pose(action,i,total)
    if action == "roll":
        m = Motion(2,1,-3,-2,3)
    x, y = 23 + m.lean, m.bob
    # The boots stay planted during idle. The cloak and scabbard both trail left.
    rear = 20 - m.stride
    front = 27 + m.stride
    boot(b,rear,40-int(m.stride>1),False)
    p = b.local(x-23,y)
    p.shape(BURGUNDY, [(21,21),(26,23),(25,31),(21,35),(17,38),(17,35),(13-m.flare,38),(12-m.flare,36),(7-m.flare,37),(9-m.flare,34),(7-m.flare,34),(11,30),(14,25),(16,23)])
    p.shape(RED, [(17,23),(22,23),(20,27),(17,29),(14,33),(9-m.flare,35),(12,31),(14,27)], None)
    p.shape("#963b3b", [(17,24),(19,24),(17,27),(14,29),(13,32),(10-m.flare,34),(13,29)], None)
    p.line(RUST, [(18,23),(19,24),(16,27),(14,27),(12-m.flare,32)])
    p.line("#ad754e", [(8-m.flare,36),(10-m.flare,35),(11-m.flare,35)])
    p.dot(BRASS_DARK, 14-m.flare, 35)
    p.shape(WOOD_DARK, [(14,34),(16,33),(21,27),(22,27),(21,30),(15,37),(13,38)])
    p.dot(BRASS,14,36)
    p.shape(IRON_DARK, [(18,24),(25,21),(28,23),(28,30),(23,34),(18,32),(17,27)])
    p.shape(IRON, [(18,25),(21,23),(26,24),(25,27),(22,28),(20,27)], None)
    p.line(STEEL, [(19,25),(21,24),(23,24)])
    for yy in (28,30):
        p.line(STEEL, [(19,yy),(22,yy+1),(25,yy)])
    p.line(GOLD, [(21,24),(24,28),(26,29)])
    p.shape("#534032", [(16,30),(19,29),(25,31),(28,30),(27,33),(23,34),(17,32)])
    p.box(BRASS,22,30,25,32)
    p.dot(DEEP,24,31)
    p.shape(IRON, [(18,32),(21,33),(21,36),(18,37),(17,35)])
    p.shape(IRON_DARK, [(22,33),(26,32),(28,33),(28,36),(24,37),(22,35)])
    p.line(BRASS_DARK, [(24,36),(27,35)])
    p.line(EDGE, [(18,33),(20,34)])
    boot(b,front,42-int(m.stride<0),True)
    joint(b,front-1,36+y,True)
    bread_head(p,24,9)
    p.shape(BURGUNDY, [(16,20),(20,21),(27,20),(29,18),(30,21),(28,25),(21,26),(17,24),(15,22)])
    p.shape(RED, [(17,21),(20,22),(26,21),(29,20),(28,22),(24,24),(20,24),(16,22)], None)
    p.line(RUST, [(18,21),(21,22),(25,22),(28,20)])
    p.dot(GOLD, 27, 23)
    plate(p,16,25,False)
    p.line(IRON_DARK, [(15,27),(14,30)],3)
    glove(p,14,32)
    # Sword hand is intentionally free; a combat weapon is attached by the renderer.
    ax, ay = 30+m.arm,30-abs(m.arm)//2
    p.line(INK,[(27,26),(28,29),(ax,ay)],5)
    p.line(IRON,[(27,26),(28,28),(ax,ay)],3)
    p.line(STEEL,[(28,27),(29,28)])
    plate(p,28,25)
    glove(p,ax,ay,True)


def skull(b: Brush, x: int, y: int, armored: bool = False):
    p=b.local(x,y)
    p.shape(BONE_SHADE,[(-4,-2),(-3,-5),(1,-6),(4,-5),(5,-3),(5,0),(4,1),(5,3),(4,5),(0,5),(-2,4),(-3,1),(-4,0)])
    p.shape(BONE,[(-3,-3),(-2,-4),(1,-5),(3,-4),(4,-2),(4,0),(3,1),(1,2),(-1,2),(-3,0)],None)
    p.line(IVORY,[(-2,-3),(0,-4),(2,-4)])
    p.line(INK,[(-2,-1),(0,-1),(0,0),(-1,1),(-2,0)])
    p.line(INK,[(3,-1),(4,-1),(3,0)])
    p.dot(INK,2,1); p.dot(INK,2,2)
    p.line(WOOD_DARK,[(0,3),(3,3)])
    for xx in (0,2,4): p.dot(IVORY,xx,3)
    p.line(BONE,[(0,5),(3,5)])
    if armored:
        p.dot("#d28342", -1,0)


def bandana(b: Brush, x: int, y: int, blow: int = 0):
    p=b.local(x,y)
    p.shape(BURGUNDY,[(-5,-3),(-3,-6),(0,-7),(3,-7),(5,-5),(6,-3),(4,-2),(1,-3),(-3,-2),(-5,-1)])
    p.line(RED,[(-4,-4),(-2,-5),(1,-6),(3,-6),(4,-5)],2)
    p.line(ROSE,[(-4,-3),(-2,-4),(1,-4)])
    p.shape(RED,[(-4,-3),(-6,-2),(-8-blow,1),(-9-blow,2),(-7,2),(-6,1),(-7,4),(-5,2),(-3,0)])


def tricorne(b: Brush, x: int, y: int):
    p=b.local(x,y)
    p.shape(IRON_DARK,[(-9,-1),(-8,-4),(-6,-3),(-3,-5),(-2,-8),(1,-9),(3,-8),(5,-5),(8,-4),(10,-6),(9,-2),(7,0),(2,1),(-3,1),(-7,0)])
    p.shape(IRON,[(-5,-3),(-2,-4),(-1,-7),(1,-8),(3,-7),(4,-4),(1,-2)],None)
    p.line(BRASS_DARK,[(-8,-3),(-6,-2),(-3,-2),(1,-4),(6,-3),(9,-5)])
    p.line(BRASS,[(-7,-2),(-5,-1),(-3,-1),(0,-2)])
    p.dot(GOLD,-1,-2); p.dot(EDGE,0,-7)


def bone_link(b: Brush, a: Point, z: Point, lit: bool = True):
    b.line(INK,[a,z],4)
    b.line(BONE if lit else BONE_SHADE,[a,z],2)
    b.dot(IVORY if lit else BONE,a[0],a[1])
    b.dot(BRASS_DARK,z[0],z[1]); b.dot(BONE,z[0]+1,z[1])


def blade(b: Brush, x: int, y: int, swing: int):
    # Cutlass has three independent blade silhouettes across its attack.
    p=b.local(x,y)
    if swing == 1:
        p.shape(STEEL,[(-3,0),(-8,-7),(-11,-9),(-12,-14),(-8,-11),(-3,-6),(0,-1)])
        p.line(IVORY,[(-11,-12),(-9,-10),(-4,-5),(-2,-1)])
        p.line(BRASS,[(-3,0),(0,-3)])
    elif swing == 2:
        p.shape(STEEL,[(0,-2),(5,-2),(10,-3),(14,-6),(12,-1),(8,1),(1,1)])
        p.line(IVORY,[(1,0),(7,0),(11,-2),(13,-4)])
        p.line(BRASS,[(-1,-3),(0,1)])
    else:
        p.shape(STEEL,[(0,0),(2,-3),(6,-7),(9,-12),(9,-8),(7,-4),(3,0),(1,1)])
        p.line(IVORY,[(2,0),(6,-4),(8,-7)])
        p.line(BRASS, [(-1,-2),(2,1)])
        p.dot(GOLD,2,1)


def skeleton(b: Brush, action: str, i: int, total: int):
    m=pose(action,i,total); p=b.local(m.lean,m.bob)
    for leg, direction in [(19,-1),(25,1)]:
        end=leg+direction*m.stride
        bone_link(b,(leg,31+m.bob),(end-1,36),direction>0)
        bone_link(b,(end-1,37),(end,41),direction>0)
        b.line(WOOD_DARK,[(end-1,42),(end+3,42)],2)
        b.line(BONE,[(end,41),(end+2,41)])
    p.shape(BURGUNDY,[(17,23),(21,22),(21,30),(17,33),(15-m.flare,35),(16,29),(14,29)])
    p.line(RED,[(18,24),(17,29),(16-m.flare,32)])
    p.shape(IRON_DARK,[(19,22),(25,22),(27,24),(26,30),(24,32),(19,32),(17,28)])
    p.line(BONE_SHADE,[(23,23),(22,30)])
    for yy in (24,26,28):
        p.line(BONE,[(18,yy),(21,yy+1),(23,yy)])
        p.line(BONE_SHADE,[(24,yy),(26,yy-1)])
    p.line(TIMBER,[(18,22),(21,25),(25,29)],2)
    p.box(WOOD_DARK,18,30,26,32)
    p.box(BRASS,22,30,24,32); p.dot(DEEP,23,31)
    bone_link(p,(17,24),(14,28),False); bone_link(p,(14,29),(15,32),False)
    ax,ay=29+m.arm//2,29-m.arm//3
    bone_link(p,(26,24),(27,28)); bone_link(p,(27,28),(ax,ay))
    blade(p,ax,ay,1 if action=="attack" and i in (0,1) else 2 if action=="attack" and i in (2,3) else 0)
    p.oval(BONE,ax-1,ay-1,ax+1,ay+1)
    skull(p,23,18); bandana(p,23,18,m.flare)


def gunner(b: Brush, action: str, i: int, total: int):
    m=pose(action,i,total); p=b.local(m.lean//2,m.bob)
    rear=19-m.stride; front=25+m.stride
    boot(b,rear,40,False); boot(b,front,42)
    p.shape(IRON_DARK,[(17,21),(26,20),(29,23),(28,29),(29,36),(25,38),(22,34),(17,37),(15,36),(16,29),(14,26)])
    p.shape(IRON,[(17,23),(19,22),(22,24),(20,30),(17,34),(17,32)],None)
    p.line(STEEL,[(17,23),(19,23),(20,24)])
    p.line(BRASS_DARK,[(20,24),(22,25),(24,23),(25,22)])
    p.line(RED,[(20,24),(21,28),(24,25)],2)
    for y in (27,29): p.dot(BRASS,24,y)
    p.line(WOOD,[(17,30),(25,32),(28,31)],2)
    p.box(BRASS,21,30,23,32); p.dot(DEEP,22,31)
    skull(p,23,18); tricorne(p,23,14)
    recoil=-2 if action=="attack" and i==2 else 0
    rise=int((action=="attack" and i==0) or (action=="idle" and i in (1,2)))
    q=p.local(recoil,rise)
    q.shape(WOOD,[(13,28),(15,26),(21,28),(24,26),(33,25),(38,25),(38,27),(31,28),(25,29),(22,31),(20,31),(19,30),(14,32)])
    q.line(TIMBER,[(14,28),(17,28),(21,29),(24,28),(30,27)])
    q.shape(IRON,[(24,25),(28,24),(38,24),(40,23),(41,24),(41,27),(39,28),(38,26),(25,27)])
    q.line(EDGE,[(28,25),(37,25)])
    q.line(BRASS,[(39,24),(39,26)])
    q.dot(PALE,25,25)
    q.line(IRON,[(18,25),(17,27),(21,28)],3)
    q.line(STEEL,[(17,26),(19,27)])
    q.box(BONE_SHADE,21,27,23,29); q.dot(IVORY,22,27)
    q.line(INK,[(25,28),(27,30),(31,27)],3);q.line(BONE_SHADE,[(27,29),(30,27)],2)
    q.dot(IVORY,30,27)
    if action=="attack" and i==2:
        q.shape(BRASS,[(42,24),(43,23),(45,21),(44,24),(47,24),(45,25),(46,27),(43,26),(42,26)],None)
        q.line(PALE,[(42,25),(45,24)])

def boar(b: Brush, action: str, i: int, total: int):
    m=pose(action,i,total)
    # A different gait and lowered horizon distinguish a charging quadruped.
    lowered=(3 if i in (0,1) else int(i==3)) if action=="attack" else int(action=="idle" and i in (1,2))
    x=1 if action=="attack" and i in (2,3) else 0
    p=b.local(x,m.bob)
    for xx,front in ((12,False),(27,False),(16,True),(31,True)):
        stride=m.stride if xx in (12,31) else -m.stride
        yy=42 - int(front is False)
        p.shape(IRON_DARK if not front else "#594e48",[(xx-2,31),(xx+2,32),(xx+3,36),(xx+stride+1,39),(xx+stride+3,yy),(xx+stride-1,yy),(xx+stride-3,39),(xx-2,37)])
        p.line(INK,[(xx+stride-1,yy),(xx+stride+3,yy)])
        p.dot("#847568",xx+stride,39)
    p.shape("#514745",[(7,29),(9,24),(12,20),(17,18),(24,19),(29,21),(32,23),(33,26),(32,32),(29,36),(22,37),(16,35),(12,34),(10,35),(8,34),(7,32)])
    p.shape("#77645b",[(9,28),(12,23),(17,21),(21,21),(25,22),(25,24),(19,26),(16,29),(13,33),(10,32)],None)
    p.line("#9f8470",[(10,26),(12,23),(16,21),(19,21)])
    p.shape("#4b403c",[(11,29),(14,26),(16,25),(14,29),(13,32),(11,32)],None)
    p.line("#9c7d68",[(14,25),(16,23),(18,23)])
    # Ship nails and a corroded harness break up the fur silhouette.
    p.shape(WOOD_DARK,[(19,19),(22,18),(26,21),(27,27),(25,34),(22,35),(23,29),(24,25),(22,22)])
    p.line(BRASS_DARK,[(20,20),(23,23),(24,27),(23,31)])
    p.box(BRASS,23,25,26,28); p.dot(DEEP,25,27)
    p.shape(IRON_DARK,[(18,20),(17,18),(19,18),(19,15),(22,18),(23,15),(25,18),(27,15),(28,20),(30,17),(31,20),(33,17),(32,24),(27,26),(23,23)])
    p.line(STEEL,[(20,17),(21,19),(22,19)])
    p.line(STEEL,[(25,18),(26,21),(28,20)])
    p.line("#968779",[(29,19),(30,22)])
    q=p.local(0,lowered)
    q.shape("#65564f",[(26,24),(27,20),(30,21),(32,18),(33,21),(36,22),(39,26),(41,28),(44,28),(45,31),(44,33),(39,34),(35,33),(32,31),(29,32),(27,29)])
    q.shape("#927a68",[(30,24),(31,22),(34,23),(37,25),(37,27),(40,29),(39,31),(36,31),(33,28)],None)
    q.shape("#665452",[(30,23),(28,18),(29,17),(33,21),(33,23)])
    q.dot(RUST,30,20)
    q.line("#b09179",[(34,24),(37,26)])
    q.line(INK,[(35,26),(38,26),(37,27)])
    q.dot("#de9856",37,26)
    q.shape("#927562",[(40,28),(43,28),(45,29),(44,32),(41,32),(39,31)])
    q.dot(INK,44,30)
    q.shape(BONE,[(35,31),(37,31),(39,32),(41,32),(43,29),(42,33),(39,35),(36,34)])
    q.line(IVORY,[(37,33),(39,34),(41,33)])
    p.line(INK,[(9,26),(7,24),(5,23),(4,20)],2); p.dot("#897568",4,21)


def guard(b: Brush, action: str, i: int, total: int):
    m=pose(action,i,total); p=b.local(m.lean//2,m.bob)
    boot(b,18-m.stride,41,False); boot(b,26+m.stride,42)
    p.shape(BURGUNDY,[(16,18),(25,19),(26,34),(23,36),(19,34),(13-m.flare,38),(12,34),(13,29)])
    p.line(RED,[(15,22),(16,27),(14,34)],2)
    p.shape(IRON,[(16,18),(23,16),(27,19),(29,24),(27,32),(21,35),(16,31),(15,25)])
    for yy in (22,25,28):
        p.line(STEEL,[(17,yy),(21,yy+1),(26,yy-1)])
        p.dot(EDGE,17,yy)
    p.box(WOOD_DARK,17,29,27,31); p.box(BRASS,20,29,23,31); p.dot(DEEP,22,30)
    p.shape(IRON,[(16,32),(23,32),(24,36),(18,38),(15,36)])
    p.line(STEEL,[(17,33),(19,35),(22,34)])
    p.oval(IRON,17,8,28,21)
    p.shape(STEEL,[(18,12),(19,9),(21,8),(23,8),(25,10),(25,13),(23,16),(21,18),(18,16)],None)
    p.line(EDGE,[(19,12),(20,10),(22,9),(23,9)])
    p.shape(IRON_DARK,[(17,14),(19,13),(23,14),(27,12),(29,14),(28,18),(25,20),(22,21),(19,19),(18,16)])
    p.line(STEEL,[(18,14),(21,15),(23,15),(27,13)])
    p.line("#ad7952",[(22,16),(24,16),(26,15)])
    for xx in (21,23,25): p.dot(STEEL,xx,18)
    p.shape(BRASS_DARK,[(18,10),(17,8),(17,6),(19,7),(20,10)])
    p.dot(GOLD,17,7)
    # A chain mace makes a deliberate high wind-up behind the shield.
    if action=="attack" and i in (0,1): head=(8,11)
    elif action=="attack" and i in (2,3): head=(40,30)
    else: head=(9,29)
    hx,hy=head
    p.line(INK,[(15,26),(12,25),(hx,hy)],4); p.line(TIMBER,[(13,25),(hx,hy)],2)
    p.shape(IRON,[(hx-3,hy-2),(hx-2,hy-3),(hx,hy-5),(hx+1,hy-3),(hx+4,hy-3),(hx+3,hy),(hx+5,hy+2),(hx+2,hy+2),(hx+1,hy+4),(hx-1,hy+3),(hx-4,hy+3),(hx-3,hy),(hx-5,hy-1)])
    p.line(EDGE,[(hx-2,hy-1),(hx-1,hy-2),(hx,hy-2)])
    plate(p,15,22)
    glove(p,14,27)
    shift=2 if action=="attack" and i in (2,3) else 0
    sh=p.local(shift,0)
    sh.shape(BRASS_DARK,[(25,22),(29,19),(35,18),(37,21),(37,31),(35,36),(31,40),(27,39),(24,34)])
    sh.shape(IRON,[(26,23),(30,21),(34,20),(35,22),(35,30),(33,35),(30,38),(28,37),(26,33)],None)
    sh.line(BRASS,[(25,23),(29,21),(35,19),(36,21),(36,30)])
    sh.line(GOLD,[(26,23),(29,21),(31,21)])
    sh.line(STEEL,[(27,24),(27,31),(29,35)])
    sh.line(WOOD_DARK,[(30,23),(31,29),(30,36)])
    sh.oval(BRASS_DARK,28,26,34,32);sh.line(GOLD,[(29,28),(30,27),(31,27)])
    sh.dot(TIMBER,30,30);sh.dot(BRASS,33,35)


def coffer(b: Brush, openness: int = 0, teeth: bool = False, stride: int = 0):
    # Shared lock, timber layers and wedge corners let a resting mimic pass for loot.
    p=b
    if teeth and openness:
        for xx,direction in ((14,-1),(32,1)):
            p.shape("#58433b",[(xx-2,34),(xx+2,34),(xx+direction*stride,37),(xx+direction*stride+3,40),(xx+direction*stride+2,42),(xx+direction*stride-4,42),(xx+direction*stride-3,40),(xx-2,39)])
    p.shape(WOOD_DARK,[(9,25),(12,21),(31,21),(38,25),(38,37),(34,40),(12,40),(9,38)])
    p.shape(WOOD,[(11,29),(30,29),(31,38),(13,38),(11,37)],None)
    p.shape("#573b30",[(31,29),(37,26),(37,36),(32,39)],None)
    for y in (31,35,37):
        p.line(TIMBER,[(12,y),(22,y)])
        p.line(WOOD_DARK,[(17,y+1),(30,y+1)])
    for x in (12,27):
        p.shape(BRASS_DARK,[(x,28),(x+2,28),(x+2,38),(x,39)])
        p.line(BRASS,[(x,30),(x,37)]);p.dot(GOLD,x,36)
    p.line(BRASS_DARK,[(10,37),(12,40),(31,40),(37,37)])
    if openness:
        p.shape(INK,[(9,26-openness),(34,25-openness),(38,27-openness),(37,31),(31,33),(10,32)])
        if teeth:
            for x in range(12,34,4):
                p.shape(BONE,[(x,26-openness),(x+2,26-openness),(x+1,30-openness)],None)
            for x in range(13,33,5):
                p.shape(IVORY,[(x,32),(x+1,29),(x+2,32)],None)
            p.line(BURGUNDY,[(19,31),(24,29),(29,31),(31,35),(36,36)],4)
            p.line(RUST,[(19,30),(24,29),(28,31),(31,34),(35,35)],2)
    lid=p.local(0,-openness)
    lid.shape(WOOD_DARK,[(8,25),(9,21),(12,17),(15,16),(31,16),(35,17),(38,20),(39,24),(38,28),(33,30),(10,30),(8,28)])
    lid.shape(WOOD,[(10,23),(12,19),(15,18),(30,18),(33,20),(33,24),(30,26),(10,26)],None)
    lid.line(TIMBER,[(11,22),(13,19),(16,18),(28,18)])
    lid.line(BRASS_DARK,[(15,21),(27,21)])
    lid.line(WOOD_DARK,[(13,23),(30,23)])
    for x in (12,26):
        lid.shape(BRASS_DARK,[(x,17),(x+2,16),(x+4,17),(x+1,20),(x,23),(x,27),(x-3,27),(x-3,23),(x-2,20)])
        lid.line(BRASS,[(x+1,18),(x-1,20),(x-2,23),(x-2,26)])
        lid.dot(GOLD,x,19)
    lid.line(BRASS,[(9,26),(12,28),(31,28),(37,25)])
    lid.line(BRASS_DARK,[(10,29),(31,29),(38,26)])
    lid.box(BRASS_DARK,19,25,24,31,INK)
    lid.line(GOLD,[(20,26),(22,26)]);lid.dot(INK,22,28);lid.dot(INK,22,29)
    lid.dot(BRASS,35,21)
    if teeth and openness==1: lid.dot(EMBER,29,25)


def mimic(b: Brush, action: str, i: int, total: int):
    if action=="walk": opening=3+int(i%4>1)
    elif action=="attack": opening=[2,5,11,8,3][i]
    elif action=="hurt": opening=6-i*2
    else: opening=int(i==3)
    m=pose(action,i,total)
    p=b.local(m.lean//2,m.bob + (1 if opening==0 else 0)); coffer(p,opening,True,m.stride)
    if action=="idle" and i==1:
        p.dot("#b48247", 29, 25)
    if action=="attack" and i in (2,3):
        p.line(BURGUNDY,[(23,31),(29,29),(35,32),(39,35),(44,33),(46,31)],4)
        p.line(ROSE,[(26,30),(29,29),(35,31),(40,34),(44,32)])

def admiral_head(b: Brush, x: int, y: int, gilded: bool):
    p=b.local(x,y)
    p.shape(BONE_SHADE,[(-7,-3),(-6,-7),(-2,-9),(4,-8),(7,-5),(8,-2),(7,2),(6,4),(7,7),(4,10),(0,10),(-4,8),(-5,5),(-7,3)])
    p.shape(BONE,[(-6,-4),(-5,-6),(-2,-7),(3,-7),(6,-4),(6,-1),(5,2),(3,4),(1,3),(-2,4),(-5,2)],None)
    p.line(IVORY,[(-5,-5),(-2,-7),(1,-7)])
    p.line(IVORY,[(3,-6),(5,-4),(6,-2)])
    p.shape(DEEP,[(-5,-1),(-3,-2),(0,-1),(0,1),(-2,3),(-4,2)],None)
    p.shape(DEEP,[(3,-1),(7,-3),(6,0),(4,2),(3,1)],None)
    p.line(INK,[(1,1),(0,4),(1,5),(3,4)])
    p.line(IVORY,[(-4,3),(-3,4),(-2,4)])
    p.line(INK,[(-3,6),(0,7),(3,6),(5,5)],2)
    for xx,yy in [(-3,5),(-1,6),(1,6),(3,5),(5,4)]: p.dot(IVORY,xx,yy)
    p.line(BONE,[(-3,7),(0,9),(3,8),(5,6)])
    p.dot(EMBER if gilded else BRASS, -2,0); p.dot(EMBER if gilded else BRASS,5,-1)
    # His broad salt-stained tricorne is crowned by a brass compass needle.
    p.shape(IRON_DARK,[(-15,-5),(-14,-9),(-11,-7),(-7,-8),(-4,-13),(-3,-16),(0,-17),(3,-16),(7,-14),(9,-11),(12,-10),(15,-12),(14,-8),(11,-5),(7,-4),(1,-5),(-6,-3),(-12,-3)])
    p.shape(IRON,[(-9,-7),(-5,-9),(-3,-14),(0,-15),(4,-13),(7,-10),(7,-8),(1,-10),(-4,-8)],None)
    p.line(BRASS_DARK,[(-14,-8),(-12,-6),(-8,-6),(-4,-8),(0,-11),(5,-10),(9,-8),(12,-9),(15,-12)],2)
    p.line(GOLD,[(-13,-7),(-10,-6),(-7,-7),(-4,-9),(0,-11)])
    p.line(BRASS,[(1,-11),(5,-10),(9,-8),(12,-9)])
    p.shape(BRASS_DARK,[(-2,-9),(0,-12),(2,-9),(1,-7),(-1,-6)])
    p.dot(PALE,0,-10);p.dot(GOLD,0,-8)
    p.line(STEEL,[(-2,-14),(0,-15),(2,-14)])
    p.dot(BONE,-9,-4)


def great_blade(b: Brush, hx: int, hy: int, swing: int):
    p=b.local(hx,hy)
    # Foreground blade uses the left of the frame, leaving the skull readable.
    if swing==1:
        p.shape(STEEL,[(-2,-1),(-5,-7),(-10,-15),(-13,-21),(-15,-27),(-12,-25),(-9,-21),(-7,-16),(-2,-11),(2,-3)])
        p.line(IVORY,[(-14,-25),(-12,-21),(-10,-16),(-5,-8),(-2,-3)])
        p.line(EDGE,[(-9,-19),(-7,-15),(-4,-12)])
        p.line(BRASS,[(-4,0),(2,-4)])
    elif swing==2:
        p.shape(STEEL,[(1,-2),(6,-3),(13,-6),(18,-9),(22,-14),(21,-8),(19,-4),(15,-1),(8,2),(2,2)])
        p.line(IVORY,[(3,1),(8,1),(14,-1),(18,-4),(21,-10)])
        p.line(EDGE,[(4,-1),(10,-3),(14,-4)])
        p.line(BRASS,[(-1,-4),(2,3)])
    else:
        p.shape(STEEL,[(-1,-2),(-6,-5),(-10,-8),(-14,-13),(-17,-19),(-17,-13),(-15,-7),(-11,-3),(-6,0),(-2,2)])
        p.line(IVORY,[(-16,-16),(-15,-11),(-13,-7),(-10,-4),(-6,-1),(-2,1)])
        p.line(EDGE,[(-14,-12),(-10,-8),(-6,-5)])
        p.line(BRASS,[(-3,2),(1,-3)],2)
        p.dot(PALE,0,-3)


def guardian(b: Brush, action: str, i: int, total: int, gilded: bool = False):
    m=pose(action,i,total)
    p=b.local(m.lean//2,m.bob)
    if gilded:
        # An eight-spoke ship's wheel fractures into a second crown.
        cx,cy=39,25
        p.ring(BRASS_DARK,cx-18,cy-18,cx+18,cy+18,2)
        p.ring(GOLD,cx-17,cy-17,cx+17,cy+17)
        for k in range(8):
            a=TAU*k/8
            ex=round(cx+21*math.cos(a)); ey=round(cy+21*math.sin(a))
            x1=round(cx+11*math.cos(a)); y1=round(cy+11*math.sin(a))
            p.line(BRASS_DARK,[(x1,y1),(ex,ey)],3);p.line(BRASS,[(x1,y1),(ex,ey)])
            p.dot(PALE,ex,ey)
    # Boots jingle with heavy folded cuffs and small plated toes.
    for xx,dir,lit in [(33,-1,False),(48,1,True)]:
        xx=xx+dir*m.stride
        b.shape(IRON_DARK,[(xx-4,51),(xx+3,50),(xx+4,55),(xx+2,62),(xx+3,66),(xx+7,68),(xx+7,70),(xx-3,70),(xx-5,68),(xx-3,64),(xx-4,60)])
        b.shape(IRON if lit else "#3d393a",[(xx-3,54),(xx+2,53),(xx+2,58),(xx,61),(xx-2,62)],None)
        b.line(STEEL,[(xx-3,54),(xx-1,55),(xx+1,54)])
        b.line(BRASS_DARK,[(xx-3,63),(xx+2,62)],2);b.dot(BRASS,xx,62)
        b.line(STEEL,[(xx+1,67),(xx+4,68)]);b.dot(EDGE,xx+3,67)
    cape=RED if gilded else BURGUNDY
    p.shape(cape,[(31,32),(39,27),(49,30),(53,34),(56,39),(58,45),(63+m.flare,51),(66+m.flare,60),(61,57),(60,61),(56,58),(55,63),(51,57),(48,61),(46,56),(41,57),(36,52),(30,54),(25,58),(26,48)])
    p.shape(RED if not gilded else RUST,[(46,31),(50,32),(53,36),(54,41),(58,47),(61+m.flare,53),(56,50),(52,45),(50,40),(47,37)],None)
    p.line(ROSE,[(47,32),(49,33),(51,35)])
    p.line(BURGUNDY,[(53,45),(55,49),(61,55)],2)
    p.shape(IRON_DARK,[(31,30),(40,30),(48,29),(52,32),(52,37),(49,44),(51,50),(48,57),(43,57),(39,54),(37,50),(34,55),(29,63),(25,62),(26,54),(28,47),(26,42),(26,35)])
    p.shape(IRON,[(29,35),(34,31),(37,32),(34,38),(34,46),(29,55),(27,60),(28,50),(29,45)],None)
    p.line(STEEL,[(29,36),(32,33),(34,33)])
    p.shape(BURGUNDY,[(48,33),(49,39),(47,46),(49,51),(47,56),(43,53),(43,46)],None)
    p.line(BRASS,[(35,32),(34,37),(32,43),(32,47),(29,54),(27,60)])
    p.line(BRASS_DARK,[(48,32),(46,38),(44,45),(45,50),(47,55)])
    p.shape(DEEP,[(36,33),(43,32),(46,35),(44,43),(42,46),(35,45),(34,39)])
    for yy in (35,38,41):
        p.line(BONE_SHADE,[(35,yy),(38,yy+1),(40,yy+1),(43,yy-1)])
        p.dot(BONE,36,yy); p.dot(LIGHT,42,yy)
    p.line(BRASS,[(39,33),(40,37),(40,41)])
    p.line(WOOD,[(31,33),(36,37),(42,40),(46,44)],2)
    p.line(TIMBER,[(33,34),(36,36),(40,38)])
    p.shape(WOOD_DARK,[(30,44),(36,45),(42,44),(47,42),(48,45),(44,47),(38,48),(31,47)])
    p.line(BRASS_DARK,[(31,46),(36,47),(43,46),(47,44)])
    p.box(BRASS,37,44,41,48,INK);p.box(BRASS,38,45,40,47);p.dot(WOOD_DARK,39,46)
    for yy in (37,40,43,50,54):
        p.dot(BRASS,32 if yy<46 else 30,yy)
    # Two gilt pauldrons with sharp brows establish the admiral's silhouette.
    for sx,sy,lit in ((28,34,False),(50,33,True)):
        p.shape(IRON_DARK,[(sx-7,sy+2),(sx-6,sy-2),(sx-2,sy-5),(sx+2,sy-5),(sx+6,sy-2),(sx+7,sy+1),(sx+4,sy+4),(sx,sy+5),(sx-5,sy+4)])
        p.shape(STEEL if lit else IRON,[(sx-5,sy),(sx-3,sy-2),(sx,sy-4),(sx+2,sy-3),(sx+4,sy-1),(sx+1,sy),(sx-2,sy+2),(sx-5,sy+2)],None)
        p.line(EDGE,[(sx-4,sy-1),(sx-1,sy-3),(sx+1,sy-3)])
        p.line(BRASS,[(sx-6,sy+2),(sx-3,sy+3),(sx,sy+3),(sx+4,sy+1),(sx+5,sy)])
        for xx in (-4,0,3): p.dot(GOLD,sx+xx,sy+3-(xx==3))
    # Raised saber and iron gauntlet have distinct poses in the sweep.
    swing=1 if action=="attack" and i in (0,1) else 2 if action=="attack" and i in (2,3) else 0
    hx,hy=((22,32) if swing==1 else (45,46) if swing==2 else (20,47))
    p.line(INK,[(26,36),(23,41),(hx,hy)],8)
    p.line(IRON,[(26,37),(24,40),(hx,hy)],5)
    p.line(STEEL,[(25,38),(23,40),(hx,hy-1)],2)
    p.line(BRASS_DARK,[(23,41),(25,42)],2)
    great_blade(p,hx,hy,swing);glove(p,hx,hy)
    p.line(INK,[(51,36),(52,42),(54,48)],9);p.line(IRON,[(51,37),(52,41),(54,47)],6)
    p.line(STEEL,[(50,38),(51,42),(53,44)],2)
    for yy in (40,43,46):
        p.line(BRASS_DARK,[(50+(yy-40)//3,yy),(54+(yy-40)//3,yy-1)])
    glove(p,54,49);p.line(BONE,[(54,49),(57,51)])
    admiral_head(p,39,24,gilded)

def shrine(b: Brush, i: int):
    b.shape(IRON_DARK,[(7,34),(12,31),(34,31),(40,34),(40,38),(34,41),(11,41),(7,39)])
    b.shape(IRON,[(8,34),(14,31),(32,31),(38,34),(33,37),(13,37)],None)
    b.line(STEEL,[(9,34),(14,32),(25,32)])
    b.line(BRASS_DARK,[(11,38),(33,38),(38,36)])
    b.shape(IRON_DARK,[(14,22),(19,19),(28,19),(33,22),(30,26),(29,31),(32,33),(28,35),(17,35),(15,33),(18,31),(17,25)])
    b.line(STEEL,[(17,24),(18,22),(22,23),(28,22)])
    b.line(IRON,[(19,26),(20,28),(19,32)],2)
    b.line(BRASS_DARK,[(27,25),(27,32),(25,34)])
    b.shape(BRASS_DARK,[(11,19),(15,17),(30,17),(36,19),(34,24),(30,26),(17,26),(13,24)])
    b.shape(WOOD_DARK,[(13,19),(17,17),(30,18),(34,20),(29,22),(17,22)],None)
    b.line(BRASS,[(12,20),(18,23),(29,23),(34,20)])
    b.line(GOLD,[(14,21),(17,22),(20,22)])
    f=0 if i in (0,3) else 1
    b.shape(RUST,[(17,20),(16,17),(18,17),(18,12),(21,15),(22,10+f),(25,6-f),(25,12),(27,14),(29,11+f),(30,16),(29,20),(25,22),(21,21)],None)
    b.shape("#dc8b48",[(19,19),(20,16),(21,17),(23,14),(24,10+f),(25,16),(27,16),(28,14),(28,18),(25,20),(22,21)],None)
    b.shape(PALE,[(21,19),(23,17),(24,14),(25,18),(24,20),(22,20)],None)
    b.dot(BRASS,27,8+(2*i)%5); b.dot(GOLD,21,8-i)


def barrel(b: Brush):
    b.shape(WOOD_DARK,[(13,16),(16,13),(28,12),(33,14),(36,17),(38,26),(37,34),(34,38),(29,40),(18,39),(13,36),(11,29),(12,21)])
    b.shape(WOOD,[(14,18),(18,19),(29,18),(33,17),(35,23),(35,32),(32,36),(28,38),(17,37),(14,33),(13,26)],None)
    for x in (14,18,23,29,33):
        b.line(WOOD_DARK,[(x,17),(x-1,23),(x-1,29),(x,36)])
        b.line(TIMBER,[(x+1,21),(x,25),(x,30)])
    for yy in (20,33):
        b.shape(IRON,[(12,yy),(16,yy+2),(24,yy+3),(32,yy+2),(36,yy),(36,yy+3),(32,yy+5),(23,yy+6),(15,yy+4),(12,yy+3)])
        b.line(STEEL,[(13,yy+1),(18,yy+3),(23,yy+4),(28,yy+3)])
        b.dot(BRASS,16,yy+3);b.dot(EDGE,32,yy+3)
    b.oval(IRON_DARK,12,12,35,20)
    b.oval(TIMBER,14,13,33,18,BRASS_DARK)
    b.line(WOOD,[(16,16),(28,14)])
    b.line(WOOD_DARK,[(20,17),(30,15)])
    b.dot(IRON_DARK,28,16)


def crate(b: Brush):
    b.shape(WOOD_DARK,[(7,20),(17,14),(30,14),(39,18),(39,35),(31,41),(9,39),(7,37)])
    b.shape(WOOD,[(9,21),(29,23),(30,38),(10,37)],None)
    b.shape("#593b31",[(31,23),(37,19),(37,34),(31,38)],None)
    b.shape(TIMBER,[(10,20),(18,16),(29,16),(36,18),(29,22)],None)
    for xx in (14,19,24):b.line(WOOD_DARK,[(xx,22),(xx+1,37)])
    for xx in (14,20,26):b.line(WOOD,[(xx,20),(xx+7,16)])
    b.line(TIMBER,[(11,22),(28,23)],2);b.line(TIMBER,[(11,36),(29,38)],2)
    b.line(WOOD_DARK,[(11,35),(27,24)],4);b.line(TIMBER,[(11,35),(27,24)],2)
    b.line(WOOD,[(11,35),(27,25)])
    b.line(BRASS_DARK,[(31,36),(36,23)],2)
    b.line(TIMBER,[(30,23),(36,19)])
    for xx,yy in ((10,22),(12,36),(27,25),(28,37),(36,20),(35,33)):
        b.dot(IRON_DARK,xx,yy);b.dot(STEEL,xx+1,yy)


def pillar(b: Brush):
    b.shape(IRON_DARK,[(10,33),(16,30),(31,30),(37,33),(37,37),(32,40),(15,40),(10,38)])
    b.shape(IRON,[(11,33),(16,31),(31,31),(36,33),(30,36),(16,36)],None)
    b.line(STEEL,[(12,34),(16,35),(23,35)])
    b.line("#72694e",[(17,37),(31,37),(35,35)])
    b.shape(IRON_DARK,[(15,13),(18,11),(30,11),(33,14),(32,32),(29,35),(18,34),(15,32)])
    b.shape(IRON,[(17,14),(21,15),(23,17),(23,33),(18,32),(17,30)],None)
    b.line(STEEL,[(18,15),(18,22)])
    b.line("#655e4f",[(26,16),(26,32)])
    b.line("#2c3033",[(16,20),(21,21),(29,21),(32,19)])
    b.line("#292a2d",[(16,27),(22,28),(31,27)])
    b.line(STEEL,[(17,27),(21,27)])
    b.line(IRON_DARK,[(22,16),(21,20),(22,24),(20,27)])
    b.shape(IRON,[(11,10),(18,7),(30,7),(36,10),(35,14),(31,17),(16,16),(12,14)])
    b.shape(STEEL,[(12,10),(18,8),(28,8),(33,10),(29,12),(16,12)],None)
    b.line("#9a9785",[(13,10),(18,8),(23,8)])
    b.line(BRASS_DARK,[(13,14),(18,15),(29,15),(34,13)])
    b.dot(BRASS,15,14)


def club_icon(b: Brush):
    b.shape(WOOD_DARK,[(3,26),(12,17),(15,19),(7,27),(6,29),(3,29),(2,28)])
    b.line(TIMBER,[(4,27),(12,19)])
    b.line(BRASS,[(4,26),(6,28)])
    b.shape("#935f39",[(9,22),(9,20),(11,16),(16,11),(20,6),(24,3),(27,3),(29,5),(28,9),(26,13),(20,19),(16,21),(12,23)])
    b.shape("#c58b4f",[(10,20),(13,16),(19,9),(22,6),(25,4),(27,5),(26,9),(22,13),(17,18),(13,20)],None)
    b.line("#f1c981",[(12,17),(14,14),(20,8),(24,5),(26,5)])
    for xx,yy in ((14,17),(18,13),(22,9)):
        b.line("#835334",[(xx,yy),(xx+3,yy),(xx+4,yy-1)])
        b.line("#efd08d",[(xx,yy+1),(xx+2,yy+1)])
    for xx,yy in ((13,19),(17,15),(22,10),(24,13)):
        b.box(IRON_DARK,xx,yy,xx+1,yy+1);b.dot(EDGE,xx,yy)


def twins_icon(b: Brush):
    def garlic(p: Brush):
        p.shape(WOOD_DARK,[(0,15),(10,2),(12,0),(14,1),(14,4),(13,7),(9,13),(5,16),(2,17)])
        p.shape("#d3a364",[(2,15),(4,11),(9,4),(12,2),(13,2),(12,5),(9,10),(6,14),(4,15)],None)
        p.line("#f4d593",[(3,13),(5,9),(10,3),(12,2)])
        for xx,yy in ((5,11),(8,7),(10,5)):
            p.line(BRASS_DARK,[(xx,yy),(xx+2,yy-1)])
            p.dot("#66704d",xx+1,yy+1)
        p.line(WOOD,[(1,16),(-3,21)],3)
        p.line(TIMBER,[(0,16),(-2,19)])
        p.line(BRASS,[(0,14),(3,17)],2)
        p.dot(GOLD,1,15)
    garlic(b.local(6,4));garlic(b.local(15,8))


def saber_icon(b: Brush):
    b.shape(STEEL,[(8,21),(12,15),(18,12),(22,9),(26,5),(29,1),(29,6),(27,11),(23,16),(17,20),(11,23)])
    b.shape(EDGE,[(11,20),(14,17),(20,14),(24,11),(27,7),(26,10),(23,14),(18,18),(13,21)],None)
    b.line("#f2e7c8",[(12,21),(16,20),(22,16),(26,12),(28,7)])
    b.line(IRON_DARK,[(12,18),(17,15),(21,13)])
    b.line(INK,[(8,22),(3,28)],5)
    b.line(WOOD,[(8,22),(3,28)],3)
    for xx,yy in [(4,26),(6,24)]: b.dot(BRASS,xx,yy)
    b.line(BRASS_DARK,[(6,18),(6,20),(9,23),(12,24),(13,23)],2)
    b.line(GOLD,[(6,19),(7,21),(10,23),(12,23)])
    b.line(BRASS,[(3,27),(5,29)],2)


def coin_icon(b: Brush, i: int):
    widths=[7,6,4,2,3,5,7,7]; a=widths[i]
    b.oval(BRASS_DARK,12-a,3,12+a+1,20)
    b.oval(BRASS,11-a,2,11+a,19)
    b.ring(GOLD,12-a,3,10+a,17)
    if a>4:
        b.oval("#b98646",14-a,5,8+a,15,None)
        b.line(PALE,[(9,7),(11,5),(12,5)])
        b.line(BRASS_DARK,[(11,6),(13,7),(14,9),(13,12),(12,13),(11,12),(9,11),(10,8)],2)
        b.dot(PALE,10,8)
        b.dot("#805334",10,9)
        b.line(GOLD,[(10,12),(11,13),(12,13)])
        b.dot(PALE,13,10)
    elif a>2:b.line(GOLD,[(10,7),(11,5),(12,5)])
    else:b.line(PALE,[(11,5),(11,13)])


def commemorative_coin(b: Brush):
    """The first strike of the guardian's mint, for the keepsake and coinfall close-up."""
    dark="#4b3326"; brown="#725033"; copper="#976936"; face="#b58349"
    light="#d6a35d"; sun="#ebbd76"; edge="#f5d493"
    cx,cy=46,45
    def polar(radius: float, angle: float) -> Point:
        return round(cx+radius*math.cos(angle)),round(cy+radius*math.sin(angle))
    def relief(points: Points, bright=light):
        b.line(dark,[(x+1,y+1) for x,y in points],2)
        b.line(bright,points)
    b.oval(dark,5,5,91,92,INK)
    b.oval(copper,4,3,89,89,dark)
    for k in range(30):
        a=.02+math.pi*k/30
        x,y=polar(42.6,a)
        b.line(brown,[(x,y),(x+2,y+3)])
        b.dot(light,x,y)
    b.oval(light,4,3,88,87,dark)
    b.oval(copper,6,5,86,85,brown)
    b.ring(sun,6,5,86,85)
    # Alternating die teeth turn from sunlit brass into the darker edge at lower right.
    for k in range(64):
        a=TAU*k/64
        lit=math.cos(a+math.pi*.73)
        p=polar(37.4,a); q=polar(39.6,a)
        b.line(brown,[(p[0]+1,p[1]+1),(q[0]+1,q[1]+1)],2)
        b.line(edge if lit>0.3 else light,[p,q],2 if k%8==0 else 1)
    b.oval(face,cx-35,cy-35,cx+35,cy+35,brown)
    b.ring(sun,cx-34,cy-34,cx+34,cy+34)
    b.ring(copper,cx-33,cy-33,cx+33,cy+33)
    rng=random.Random(1527)
    for _ in range(170):
        xx,yy=rng.randrange(14,79),rng.randrange(13,79)
        if (xx-cx)**2+(yy-cy)**2<31**2:
            b.dot(rng.choice([copper,"#c49453","#bd9053"]),xx,yy)
    # Scale-retaining inward compass needles, with laurel leaves incised between.
    for k in range(8):
        a=TAU*k/8
        p0=polar(30,a); p1=polar(21 if k%2==0 else 24,a)
        l=polar(27,a-.075); r=polar(27,a+.075)
        b.shape(copper,[p0,l,p1,r],None)
        b.line(sun,[p0,l,p1])
    for left in (True,False):
        if left:
            stalk=[(20,45),(21,51),(24,58),(28,63),(34,67),(39,69)]
            leaves=[[(22,55),(19,53),(18,49)],[(25,59),(21,58),(20,54)],
                    [(28,63),(25,64),(22,61)],[(32,66),(29,68),(26,66)]]
        else:
            stalk=[(72,45),(71,51),(68,58),(64,63),(58,67),(53,69)]
            leaves=[[(70,55),(73,53),(74,49)],[(67,59),(71,58),(72,54)],
                    [(64,63),(67,64),(70,61)],[(60,66),(63,68),(66,66)]]
        relief(stalk)
        for pts in leaves: relief(pts,sun)
    # A struck skull, wearing the tricorn of the gatekeeper. It is all one metal.
    b.shape(copper,[(32,39),(34,35),(44,33),(56,35),(60,39),(60,47),(57,50),(56,55),(52,58),(48,58),(46,61),(41,59),(38,55),(38,52),(34,50),(32,46)],brown)
    b.shape(light,[(33,40),(37,36),(44,35),(53,36),(57,38),(58,42),(56,47),(52,49),(51,54),(47,57),(43,56),(41,52),(38,50),(35,49),(33,46)],None)
    relief([(34,42),(35,39),(40,36),(45,35)],edge)
    b.shape(brown,[(37,42),(40,40),(44,41),(45,43),(43,47),(40,48),(37,46)],None)
    b.shape(dark,[(38,42),(41,41),(43,42),(42,44),(39,45)],None)
    b.shape(brown,[(50,42),(54,40),(57,41),(56,45),(53,47),(50,46)],None)
    b.shape(dark,[(51,42),(55,41),(55,43),(53,44),(51,44)],None)
    relief([(37,47),(40,49),(43,48)],sun)
    relief([(51,47),(54,48),(56,46)],sun)
    b.shape(brown,[(47,46),(45,50),(46,51),(47,50),(49,51),(49,49)],None)
    b.dot(sun,46,45)
    relief([(39,52),(42,53),(44,54),(48,54),(52,52)],sun)
    for x,y in ((42,54),(45,55),(48,55),(51,53)):
        b.line(copper,[(x+1,y),(x+1,y+2)]); b.dot(edge,x,y)
    b.line(sun,[(41,56),(44,58),(47,59),(50,57)])
    # The asymmetric folded brim looks cut into the die, with a high northern point.
    b.shape(brown,[(25,36),(25,32),(28,31),(30,34),(35,32),(38,28),(40,23),(45,21),(49,21),(53,23),(56,29),(59,31),(66,28),(68,28),(67,33),(63,37),(58,39),(50,38),(44,37),(37,39),(31,40),(27,39)],brown)
    b.shape(copper,[(28,34),(31,35),(36,33),(39,29),(42,24),(47,23),(51,24),(54,28),(56,33),(61,33),(66,30),(64,34),(58,37),(51,36),(44,35),(37,37),(31,38),(27,37)],None)
    relief([(26,34),(27,36),(30,37),(35,36),(42,32),(46,31),(51,32),(56,35),(60,34),(65,31)],edge)
    relief([(39,29),(41,25),(44,23),(48,23)],sun)
    b.shape(sun,[(44,28),(46,25),(48,28),(46,30)],brown)
    b.dot(edge,46,27)
    # The lone numeral sits within an impressed lower cartouche.
    b.shape(copper,[(40,66),(43,64),(50,64),(53,66),(53,71),(50,73),(43,73),(40,71)],brown)
    b.line(light,[(40,67),(42,65),(48,65)])
    b.line(sun,[(44,67),(49,67)])
    b.line(edge,[(46,67),(46,70)])
    b.line(sun,[(44,71),(49,71)])
    for x,y in ((13,24),(18,17),(26,11),(37,6),(65,8),(80,21),(84,59),(27,82)):
        b.dot(edge,x,y)


def effect(b: Brush, name: str, i: int):
    if name=="slash":
        seq=[
            [(6,26),(9,19),(14,14),(18,12),(13,16),(9,22)],
            [(4,26),(6,20),(11,14),(18,10),(27,9),(22,11),(16,13),(10,18)],
            [(4,25),(7,18),(13,13),(19,10),(27,9),(33,10),(36,12),(29,11),(23,12),(17,14),(11,18),(7,22)],
            [(12,19),(16,15),(23,12),(30,11),(37,13),(39,15),(34,13),(28,13),(21,14)],
            [(23,14),(28,13),(35,14),(39,16),(36,16),(31,14)],
        ]
        points=seq[i]
        b.shape("#9c7951",points,None)
        b.line(IVORY,points[:max(2,len(points)//2)])
        if i==2:b.line("#f6e9c4",[(9,18),(14,14),(19,12),(26,10),(30,10)])
    elif name=="spark":
        for k in range(8):
            a=TAU*k/8+.25
            near=max(0,round((i-1)*1.8));far=[2,7,11,9,7][i]+int(k%3==0)*2
            x1=round(16+near*math.cos(a)); y1=round(16+near*math.sin(a))
            x2=round(16+far*math.cos(a)); y2=round(16+far*math.sin(a))
            b.line([PALE,GOLD,BRASS,BRASS_DARK,RUST][i],[(x1,y1),(x2,y2)],2 if i in (1,2) and k%2==0 else 1)
        if i<=2:b.box("#fff1c3",15,15,17,17)
    elif name=="dust":
        for k in range(6):
            x=5+k*3+int((i+1)*math.cos(k*1.5))
            y=17-i-int((k%3)*1.5)
            r=max(1,(i+2)%4)
            b.oval(["#655a4b","#847765","#746956","#5d574d","#504b43"][i],x-r,y-r,x+r,y+r,None)
        if i<3:b.line("#a39270",[(6+i,16-i),(9+i,16-i)])

ACTOR_ANIMATIONS = [
    ("idle",4,5), ("walk",8,10), ("attack",5,12),
    ("hurt",2,10), ("death",5,8),
]

MANIFEST = {}


def frame_transform(frame: Image.Image, action: str, index: int, anchor: Point):
    if action=="roll":
        angles=[-10,-55,-132,-209,-287,-345]
        lift=[0,2,3,2,1,0]
    elif action=="death":
        angles=[0,15,39,69,88]
        lift=[0,0,1,0,0]
    else:
        return frame
    if action=="death" and index==0:
        return frame
    crop=frame.crop(frame.getbbox())
    turn=crop.rotate(angles[index],Image.Resampling.NEAREST,expand=True)
    turn=turn.crop(turn.getbbox())
    if turn.width>frame.width-1 or turn.height>frame.height-1:
        turn.thumbnail((frame.width-1,frame.height-1),Image.Resampling.NEAREST)
    out=Image.new("RGBA",frame.size)
    left=max(0,min(frame.width-turn.width,anchor[0]-turn.width//2))
    top=max(0,anchor[1]+1-lift[index]-turn.height)
    out.alpha_composite(turn,(left,top))
    return out


def record(key: str, path: str, size: Point, anchor: Point, animations, painter, extra=None):
    cols=max(count for _,count,_ in animations)
    sheet=Image.new("RGBA",(cols*size[0],len(animations)*size[1]))
    states={}
    for row,(name,count,fps) in enumerate(animations):
        states[name]={"row":row,"frames":count,"fps":fps}
        for i in range(count):
            frame=Image.new("RGBA",size)
            painter(Brush(frame),name,i,count)
            if key in ACTORS:
                frame=frame_transform(frame,name,i,anchor)
            sheet.alpha_composite(frame,(i*size[0],row*size[1]))
    target=ROOT/"public"/path
    target.parent.mkdir(exist_ok=True,parents=True)
    sheet.save(target,optimize=True)
    MANIFEST[key]={"path":path,"frame":list(size),"anchor":list(anchor),"animations":states,"status":"temporary"}
    if extra: MANIFEST[key].update(extra)


ACTORS={
    "hero":("characters/baguette/hero",hero),
    "skeleton":("enemies/skeleton",skeleton),
    "gunner":("enemies/gunner",gunner),
    "boar":("enemies/boar",boar),
    "guard":("enemies/guard",guard),
    "mimic":("enemies/mimic",mimic),
    "boss":("bosses/guardian",guardian),
    "boss2":("bosses/guardian-awakened",lambda b,a,i,n:guardian(b,a,i,n,True)),
}


def main():
    for key,(filename,painter) in ACTORS.items():
        big=key in ("boss","boss2")
        animations=ACTOR_ANIMATIONS+[("roll",6,18)] if key=="hero" else ACTOR_ANIMATIONS
        extra={"mount":[30,30]} if key=="hero" else None
        record(key,f"assets/{filename}.png",(80,80) if big else (48,48),(40,71) if big else (24,43),animations,painter,extra)

    for key,draw_weapon in (("club",club_icon),("twins",twins_icon),("saber",saber_icon)):
        grip=(6,25) if key!="twins" else (6,22)
        record(key,f"assets/weapons/{key}.png",(32,32),(16,16),[("idle",1,1)],
               lambda b,a,i,n,paint=draw_weapon:paint(b),{"grip":list(grip),"tip":[28,3]})

    props={"shrine":lambda b,a,i,n:shrine(b,i),"barrel":lambda b,a,i,n:barrel(b),
           "crate":lambda b,a,i,n:crate(b),"pillar":lambda b,a,i,n:pillar(b),
           "chest":lambda b,a,i,n:coffer(b,0 if a=="idle" else 8 if a=="open" else [0,2,5,8][i])}
    for key,painter in props.items():
        anim=[("idle",4,7)] if key=="shrine" else [("idle",1,1)]
        if key=="chest": anim+=[("opening",4,8),("open",1,1)]
        record(key,f"assets/props/{key}.png",(48,48),(24,41),anim,painter)
    record("coin","assets/items/coin.png",(24,24),(12,20),[("idle",8,9)],lambda b,a,i,n:coin_icon(b,i))
    record("firstCoin","assets/items/first-coin.png",(96,96),(48,48),[("idle",1,1)],lambda b,a,i,n:commemorative_coin(b))
    for key in ("slash","spark","dust"):
        size=(44,32) if key=="slash" else (32,32)
        record(key,f"assets/effects/{key}.png",size,(size[0]//2,16),[("idle",5,17)],
               lambda b,a,i,n,effect_key=key:effect(b,effect_key,i))

    output=ROOT/"src"/"assets"/"sprites.json"
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(MANIFEST,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Painted {len(MANIFEST)} sheets and {sum(sum(a['frames'] for a in x['animations'].values()) for x in MANIFEST.values())} animation frames.")


if __name__=="__main__":
    main()
