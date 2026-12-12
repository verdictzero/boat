#!/usr/bin/env python3
"""120 x 180 mm laser panel: rounded corners, 4 mm corner holes, caution-tape border (units: mm)."""
import math
import ezdxf
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union

W, H = 120.0, 180.0
R = 8.0                 # outer corner radius
HOLE_D, HOLE_IN = 4.0, 7.5   # corner holes, centre inset from each edge
B_OUT, B_IN = 2.5, 12.5      # border band: inset of its outer and inner edge
STROKE = 1.0                 # outer and inner stroke width
STRIPE, PERIOD = 6.0, 12.0   # black stripe width and repeat, measured across the stripe (45 deg)
HOLE_CLEAR = 0               # unengraved ring around each hole (0 = border runs straight through)
R_IN = 2.0                   # corner radius of the inner border edge

panel = box(R, R, W - R, H - R).buffer(R, quad_segs=32)
outer = panel.buffer(-B_OUT, quad_segs=32)
inner = box(B_IN + R_IN, B_IN + R_IN, W - B_IN - R_IN, H - B_IN - R_IN).buffer(R_IN, quad_segs=16)
band = outer.difference(inner)
strokes = unary_union([outer.difference(outer.buffer(-STROKE, quad_segs=32)),
                       inner.buffer(STROKE, quad_segs=16).difference(inner)])
# 45-degree stripes: parallelograms covering the panel
step = PERIOD * math.sqrt(2); sw = STRIPE * math.sqrt(2)
stripes = unary_union([Polygon([(x, -1), (x + sw, -1), (x + sw + H + 2, H + 1), (x + H + 2, H + 1)])
                       for x in [k * step for k in range(-int(H / step) - 3, int(W / step) + 3)]])
holes = [(HOLE_IN, HOLE_IN), (W - HOLE_IN, HOLE_IN), (W - HOLE_IN, H - HOLE_IN), (HOLE_IN, H - HOLE_IN)]
black = unary_union([stripes.intersection(band), strokes])
if HOLE_CLEAR:
    for c in holes:
        black = black.difference(Point(c).buffer(HOLE_D / 2 + HOLE_CLEAR, quad_segs=24))
black = black.simplify(0.01)


# ---------- content: schematic of the control panel with its buttons ----------
import os, numpy as np
from ezdxf import path as ep
from shapely.geometry import LineString
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.path import Path
from matplotlib.patches import PathPatch, Circle
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL_DXF = os.path.join(HERE, '..', 'panel', 'panel_assembled.dxf')
TITLE_FONT = os.environ.get('TITLE_FONT', '/root/.claude/uploads/0ae2e902-38cc-54ad-8f80-5b660ea5738a/e2a70b2e-vestigial_pancake.ttf')
PW, PH = 24.75 * 25.4, 9.125 * 25.4            # control panel, as drawn (long axis horizontal)
SXP, SYP = PH / 236.5, PW / 636.0              # same per-axis scaling as panel/make_panel.py
pm = lambda p: (p[1] * SYP, p[0] * SXP)        # photo frame -> drawn frame
BUTTONS = sorted(pm(p) for p in [(208.5, 56.5), (208.5, 107.0), (143.0, 401.3), (128.8, 359.6)])
BUTTON_D = 25.4
STICK, STICK_D = pm((115.5, 250.5)), 28.0      # stick hole (its mounting bolts are not drawn)
K0 = 89.0 / PW                                 # reference scale the highlight sizes below were tuned at
HALO, ARROW_R0, ARROW_R1 = 1.6, 4.4, 9.0       # halo offset; arrows run between these radii (mm at K0)
ARROW_SHAFT, ARROW_HEAD_W, ARROW_HEAD_L = 0.8, 2.2, 2.2

src = ezdxf.readfile(PANEL_DXF).modelspace()
shell = [Polygon([(v.x, v.y) for v in ep.make_path(e).flattening(0.05)]) for e in src.query('LWPOLYLINE')]
whole = unary_union([p.buffer(0.01) for p in shell if p.area > 20000]).buffer(-0.01)   # one contiguous outline

def schematic(ox, oy, k, highlight, min_halo=0.0):
    """Control-panel drawing with lower-left at (ox, oy), scale k. highlight: button index or 'stick'."""
    tp = lambda p: (ox + p[0] * k, oy + p[1] * k)
    f = k / K0; halo = max(HALO * f, min_halo)
    score, fills, circles, polys = [], [], [], []
    for g in getattr(whole, 'geoms', [whole]):
        score.append(([tp(c) for c in g.exterior.coords][:-1], True))
        for ring in g.interiors:
            if highlight == 'stick' and Polygon(ring).contains(Point(STICK)):
                continue                      # no box around the stick when the arrows are drawn
            score.append(([tp(c) for c in ring.coords][:-1], True))
    sc_, sr = tp(STICK), STICK_D / 2 * k
    if highlight == 'stick':
        fills.append((sc_, sr)); circles.append((sc_, sr + halo, 'SCORE'))
        for i in range(8):
            a = i * math.pi / 4; ux, uy = math.cos(a), math.sin(a); vx, vy = -uy, ux
            P = lambda r, o: (sc_[0] + ux * r * f + vx * o * f, sc_[1] + uy * r * f + vy * o * f)
            rb = ARROW_R1 - ARROW_HEAD_L
            polys.append([P(ARROW_R0, -ARROW_SHAFT / 2), P(rb, -ARROW_SHAFT / 2), P(rb, -ARROW_HEAD_W / 2), P(ARROW_R1, 0),
                          P(rb, ARROW_HEAD_W / 2), P(rb, ARROW_SHAFT / 2), P(ARROW_R0, ARROW_SHAFT / 2)])
    else:
        circles.append((sc_, sr, 'SCORE'))
    for i, c in enumerate(BUTTONS):
        if i == highlight:
            fills.append((tp(c), BUTTON_D / 2 * k)); circles.append((tp(c), BUTTON_D / 2 * k + halo, 'SCORE'))
        else:
            circles.append((tp(c), BUTTON_D / 2 * k, 'SCORE'))
    return dict(score=score, fills=fills, circles=circles, polys=polys)

def text_polys(s, x, y, cap, font=None, weight='normal'):
    """Outline polygons for s with its baseline starting at (x, y) and the given cap height. Returns (polys, width)."""
    fp = FontProperties(fname=font) if font else FontProperties(family='DejaVu Sans', weight=weight)
    ref = TextPath((0, 0), 'H', size=100, prop=fp).get_extents().height
    sc = cap / ref
    tpth = TextPath((0, 0), s, size=100, prop=fp)
    polys = [[(x + px * sc, y + py * sc) for px, py in poly] for poly in tpth.to_polygons(closed_only=True) if len(poly) > 3]
    return polys, tpth.get_extents().x1 * sc

def wrap(s, cap, width, **kw):
    lines, cur = [], ''
    for word in s.split():
        t = (cur + ' ' + word).strip()
        if cur and text_polys(t, 0, 0, cap, **kw)[1] > width:
            lines.append(cur); cur = word
        else:
            cur = t
    return lines + [cur]

def merge(*parts):
    out = dict(score=[], fills=[], circles=[], polys=[])
    for p in parts:
        for key in out:
            out[key] += p.get(key, [])
    return out

def save_tight(d, path):
    """Save with header extents and drawing limits set to the exact geometry bounds (no padding)."""
    from ezdxf import bbox as _bb
    e = _bb.extents(d.modelspace())
    lo = (round(e.extmin.x, 6) + 0.0, round(e.extmin.y, 6) + 0.0); hi = (round(e.extmax.x, 6), round(e.extmax.y, 6))
    msp = d.modelspace()          # ezdxf writes the header values from the modelspace layout on save
    msp.reset_extents((*lo, 0), (*hi, 0)); msp.reset_limits(lo, hi)
    d.header['$EXTMIN'] = (*lo, 0); d.header['$EXTMAX'] = (*hi, 0)
    d.saveas(path)

def build(content, name):
    d = ezdxf.new('R2010'); d.units = ezdxf.units.MM; m = d.modelspace()
    d.layers.add('CUT', color=1)
    b = math.tan(math.pi / 8)   # bulge for a 90-degree arc
    m.add_lwpolyline([(R, 0, 0), (W - R, 0, b), (W, R, 0), (W, H - R, b), (W - R, H, 0), (R, H, b), (0, H - R, 0), (0, R, b)],
                     format='xyb', close=True, dxfattribs={'layer': 'CUT'})
    for c in holes:
        m.add_circle(c, HOLE_D / 2, dxfattribs={'layer': 'CUT'})
    # the DXF carries cut geometry only (outline + bolt holes); artwork goes out as an image, see artwork()
    save_tight(d, os.path.join(HERE, name + '.dxf'))
    assert not ezdxf.readfile(os.path.join(HERE, name + '.dxf')).audit().errors

def draw(ax, content):
    def patch(rings, **kw):
        v, c = [], []
        for pts in rings:
            pts = list(pts); v += pts + pts[:1]; c += [Path.MOVETO] + [Path.LINETO] * (len(pts) - 1) + [Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(v, c), **kw))
    patch([list(panel.exterior.coords)[:-1]], fc='white', ec='red', lw=1.2)
    for g in getattr(black, 'geoms', [black]):
        patch([list(r.coords)[:-1] for r in [g.exterior] + list(g.interiors)], fc='black', ec='none')
    for c in holes:
        ax.add_patch(Circle(c, HOLE_D / 2, fc='#dddddd', ec='red', lw=1.2))
    for pts, closed in content['score']:
        q = np.array(pts + pts[:1] if closed else pts); ax.plot(q[:, 0], q[:, 1], color='#1f4fd0', lw=0.8)
    for c, r in content['fills']:
        ax.add_patch(Circle(c, r, fc='black', ec='none', zorder=5))
    for c, r, layer in content['circles']:
        ax.add_patch(Circle(c, r, fill=False, ec='#1f4fd0', lw=0.8))
    if content['polys']:
        patch(content['polys'], fc='black', ec='none', zorder=5)
    ax.set_xlim(-5, W + 5); ax.set_ylim(-5, H + 5); ax.set_aspect('equal'); ax.axis('off')

def artwork(content, name, dpi=600, line_mm=0.25):
    """Engrave artwork only, black on white, exactly W x H mm at the given dpi (no cut lines)."""
    fig = plt.figure(figsize=(W / 25.4, H / 25.4)); ax = fig.add_axes([0, 0, 1, 1])
    lw = line_mm / 25.4 * 72
    def patch(rings, **kw):
        v, c = [], []
        for pts in rings:
            pts = list(pts); v += pts + pts[:1]; c += [Path.MOVETO] + [Path.LINETO] * (len(pts) - 1) + [Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(v, c), **kw))
    for g in getattr(black, 'geoms', [black]):
        patch([list(r.coords)[:-1] for r in [g.exterior] + list(g.interiors)], fc='black', ec='none')
    for pts, closed in content['score']:
        q = np.array(pts + pts[:1] if closed else pts); ax.plot(q[:, 0], q[:, 1], color='black', lw=lw)
    for c, r in content['fills']:
        ax.add_patch(Circle(c, r, fc='black', ec='none'))
    for c, r, layer in content['circles']:
        ax.add_patch(Circle(c, r, fill=False, ec='black', lw=lw))
    if content['polys']:
        patch(content['polys'], fc='black', ec='none')
    ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis('off')
    out = os.path.join(HERE, name + '_artwork.png')
    fig.savefig(out, dpi=dpi, facecolor='white'); plt.close(fig)
    # crop to the exact bounds of the artwork (no white margin), keep the dpi so it imports at true size
    from PIL import Image, ImageChops
    im = Image.open(out).convert('L')
    box_ = ImageChops.invert(im).point(lambda v: 255 if v > 8 else 0).getbbox()
    im.crop(box_).save(out, dpi=(dpi, dpi))
    return tuple(round((box_[i + 2] - box_[i]) / dpi * 25.4, 2) for i in (0, 1))

def save(content, name, figsize=(5, 7.3), dpi=170):
    build(content, name)
    print(name, 'artwork size mm:', artwork(content, name))
    fig, ax = plt.subplots(figsize=figsize); draw(ax, content)
    fig.savefig(os.path.join(HERE, name + '.png'), dpi=dpi, bbox_inches='tight', facecolor='#f4f4f4'); plt.close(fig)

# ---------- blank + single-control signs ----------
EMPTY = merge()
save(EMPTY, 'caution_panel')
OXC, OYC = (W - 89.0) / 2, (H - PH * K0) / 2
singles = [(i, 'caution_panel_button_%d' % (i + 1)) for i in range(4)] + [('stick', 'caution_panel_stick')]
for hl, name in singles:
    save(schematic(OXC, OYC, K0, hl), name)

# ---------- instructions plaque ----------
ITEMS = [('Start Button', 'Inserts a coin and starts the game.', 0),
         ('Exit Button', 'Exits back to the launcher.', 1),
         ('Joystick', 'Directional input for games.', 'stick'),
         ('A Button', 'Action 1 input for games.', 2),
         ('B Button', 'Action 2 input for games.', 3)]
X0, X1 = B_IN + 3.5, W - B_IN - 3.5            # usable text column inside the inner stroke
Y_TOP, Y_BOT = H - B_IN - 4.0, B_IN + 4.0
TITLE_CAP, HEAD_CAP, BODY_CAP = 7.0, 3.6, 3.1
SCH_W = 42.0; KS = SCH_W / PW; SCH_H = PH * KS
parts = []
tw = text_polys('INSTRUCTIONS', 0, 0, TITLE_CAP, font=TITLE_FONT)[1]
if tw > X1 - X0:
    TITLE_CAP *= (X1 - X0) / tw; tw = X1 - X0
parts.append(dict(polys=text_polys('INSTRUCTIONS', (W - tw) / 2, Y_TOP - TITLE_CAP, TITLE_CAP, font=TITLE_FONT)[0]))
rule_y = Y_TOP - TITLE_CAP - 3.0
parts.append(dict(polys=[[(X0, rule_y), (X1, rule_y), (X1, rule_y - 0.6), (X0, rule_y - 0.6)]]))
rows_top = rule_y - 0.6 - 3.5
row_h = (rows_top - Y_BOT) / len(ITEMS)
for n, (headline, body, hl) in enumerate(ITEMS):
    top = rows_top - n * row_h
    parts.append(dict(polys=text_polys(headline, X0, top - HEAD_CAP, HEAD_CAP, weight='bold')[0]))
    sch_y = top - HEAD_CAP - 2.2 - SCH_H
    parts.append(schematic(X0, sch_y, KS, hl, min_halo=1.0))
    tx = X0 + SCH_W + 3.5
    lines = wrap(body, BODY_CAP, X1 - tx)
    lh = BODY_CAP * 1.65
    ty = sch_y + SCH_H / 2 + (len(lines) - 1) * lh / 2 - BODY_CAP / 2
    for i, ln in enumerate(lines):
        parts.append(dict(polys=text_polys(ln, tx, ty - i * lh, BODY_CAP)[0]))
    assert sch_y >= Y_BOT - 0.01 - (row_h - (HEAD_CAP + 2.2 + SCH_H)), 'rows overflow'
print('title cap height %.2f mm, row height %.2f mm, schematic %.1f x %.1f mm' % (TITLE_CAP, row_h, SCH_W, SCH_H))
save(merge(*parts), 'caution_panel_instructions', figsize=(7.5, 11), dpi=150)
