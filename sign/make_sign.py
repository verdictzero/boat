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
HOLE_CLEAR = 1.5             # unengraved ring around each hole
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
for c in holes:
    black = black.difference(Point(c).buffer(HOLE_D / 2 + HOLE_CLEAR, quad_segs=24))
black = black.simplify(0.01)


# ---------- content: schematic of the control panel with its buttons ----------
import os, numpy as np
from ezdxf import path as ep
from shapely.geometry import LineString
PANEL_DXF = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'panel', 'panel_assembled.dxf')
PW, PH = 24.75 * 25.4, 9.125 * 25.4            # control panel, as drawn (long axis horizontal)
SXP, SYP = PH / 236.5, PW / 636.0              # same per-axis scaling as panel/make_panel.py
pm = lambda p: (p[1] * SYP, p[0] * SXP)        # photo frame -> drawn frame
BUTTONS = sorted(pm(p) for p in [(208.5, 56.5), (208.5, 107.0), (143.0, 401.3), (128.8, 359.6)])
BUTTON_D = 25.4
STICK, STICK_D = pm((115.5, 250.5)), 28.0     # stick hole (its mounting bolts are not drawn)
ARROW_R0, ARROW_R1 = 4.4, 9.0                  # arrows run between these radii from the stick centre (sign mm)
ARROW_SHAFT, ARROW_HEAD_W, ARROW_HEAD_L = 0.8, 2.2, 2.2

SHOW_SEAMS = False                             # draw the panel as one contiguous piece
DIAG_W = 89.0                                  # drawn width of the schematic on the sign
K = DIAG_W / PW
OX, OY = (W - DIAG_W) / 2, (H - PH * K) / 2    # centred in the clear area
tp = lambda p: (OX + p[0] * K, OY + p[1] * K)

src = ezdxf.readfile(PANEL_DXF).modelspace()
polys = []
for e in src.query('LWPOLYLINE'):
    polys.append(Polygon([(v.x, v.y) for v in ep.make_path(e).flattening(0.05)]))
# pieces -> one outline with the cutouts as holes
shell = [p for p in polys if p.area > 20000]
whole = unary_union([p.buffer(0.01) for p in shell]).buffer(-0.01)
seams = [LineString([(PW / 3 * i, -1), (PW / 3 * i, PH + 1)]).intersection(whole) for i in (1, 2)]

def lines_of(g):
    for part in getattr(g, 'geoms', [g]):
        if part.geom_type == 'LineString' and part.length > 0.5:
            yield [tp(c) for c in part.coords]

def build(highlight=None, name='caution_panel'):
    d = ezdxf.new('R2010'); d.units = ezdxf.units.MM; m = d.modelspace()
    d.layers.add('CUT', color=1); d.layers.add('ENGRAVE', color=7); d.layers.add('SCORE', color=5)
    b = math.tan(math.pi / 8)   # bulge for a 90-degree arc
    m.add_lwpolyline([(R, 0, 0), (W - R, 0, b), (W, R, 0), (W, H - R, b), (W - R, H, 0), (R, H, b), (0, H - R, 0), (0, R, b)],
                     format='xyb', close=True, dxfattribs={'layer': 'CUT'})
    for c in holes:
        m.add_circle(c, HOLE_D / 2, dxfattribs={'layer': 'CUT'})
    for g in getattr(black, 'geoms', [black]):
        for ring in [g.exterior] + list(g.interiors):
            m.add_lwpolyline(list(ring.coords)[:-1], close=True, dxfattribs={'layer': 'ENGRAVE'})
    score, fills, circles, arrows = [], [], [], []
    if highlight is not None:
        for g in getattr(whole, 'geoms', [whole]):
            for ring in [g.exterior] + list(g.interiors):
                score.append(([tp(c) for c in ring.coords][:-1], True))
        if SHOW_SEAMS:
            for s_ in seams:
                score += [(pts, False) for pts in lines_of(s_)]
        sc_, sr = tp(STICK), STICK_D / 2 * K
        if highlight == 'stick':
            fills.append((sc_, sr)); circles.append((sc_, sr, 'ENGRAVE')); circles.append((sc_, sr + 1.6, 'SCORE'))
            for k in range(8):
                a = k * math.pi / 4; ux, uy = math.cos(a), math.sin(a); vx, vy = -uy, ux
                P = lambda r, o: (sc_[0] + ux * r + vx * o, sc_[1] + uy * r + vy * o)
                rb = ARROW_R1 - ARROW_HEAD_L
                arrows.append([P(ARROW_R0, -ARROW_SHAFT / 2), P(rb, -ARROW_SHAFT / 2), P(rb, -ARROW_HEAD_W / 2), P(ARROW_R1, 0),
                               P(rb, ARROW_HEAD_W / 2), P(rb, ARROW_SHAFT / 2), P(ARROW_R0, ARROW_SHAFT / 2)])
        else:
            circles.append((sc_, sr, 'SCORE'))
        for i, c in enumerate(BUTTONS):
            if i == highlight:
                fills.append((tp(c), BUTTON_D / 2 * K))            # solid engraved disc
                circles.append((tp(c), BUTTON_D / 2 * K, 'ENGRAVE'))
                circles.append((tp(c), BUTTON_D / 2 * K + 1.6, 'SCORE'))  # halo ring
            else:
                circles.append((tp(c), BUTTON_D / 2 * K, 'SCORE'))
        for pts, closed in score:
            m.add_lwpolyline(pts, close=closed, dxfattribs={'layer': 'SCORE'})
        for c, r, layer in circles:
            m.add_circle(c, r, dxfattribs={'layer': layer})
        for pts in arrows:
            m.add_lwpolyline(pts, close=True, dxfattribs={'layer': 'ENGRAVE'})
    d.saveas(name + '.dxf')
    return score, fills, circles, arrows

import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.path import Path
from matplotlib.patches import PathPatch, Circle

def draw(ax, content):
    def patch(poly, **kw):
        v, c = [], []
        for ring in [poly.exterior] + list(poly.interiors):
            pts = list(ring.coords); v += pts; c += [Path.MOVETO] + [Path.LINETO] * (len(pts) - 2) + [Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(v, c), **kw))
    patch(panel, fc='white', ec='red', lw=1.2)
    for g in getattr(black, 'geoms', [black]):
        patch(g, fc='black', ec='none')
    for c in holes:
        ax.add_patch(Circle(c, HOLE_D / 2, fc='#dddddd', ec='red', lw=1.2))
    score, fills, circles, arrows = content
    for pts in arrows:
        ax.add_patch(plt.Polygon(pts, fc='black', ec='none', zorder=5))
    for pts, closed in score:
        q = np.array(pts + pts[:1] if closed else pts); ax.plot(q[:, 0], q[:, 1], color='#1f4fd0', lw=0.9)
    for c, r in fills:
        ax.add_patch(Circle(c, r, fc='black', ec='none', zorder=5))
    for c, r, layer in circles:
        if layer == 'SCORE':
            ax.add_patch(Circle(c, r, fill=False, ec='#1f4fd0', lw=0.9))
    ax.set_xlim(-5, W + 5); ax.set_ylim(-5, H + 5); ax.set_aspect('equal'); ax.axis('off')

variants = [(None, 'caution_panel')] + [(i, 'caution_panel_button_%d' % (i + 1)) for i in range(len(BUTTONS))] + [('stick', 'caution_panel_stick')]
contents = []
for hl, name in variants:
    content = build(hl, name); contents.append(content)
    fig, ax = plt.subplots(figsize=(5, 7.3)); draw(ax, content)
    fig.savefig(name + '.png', dpi=170, bbox_inches='tight', facecolor='#f4f4f4'); plt.close(fig)
fig, axs = plt.subplots(1, 5, figsize=(20, 6.2))
for ax, content, (hl, name) in zip(axs, contents[1:], variants[1:]):
    draw(ax, content); ax.set_title('Stick' if hl == 'stick' else 'Button %d' % (hl + 1), fontsize=12)
fig.savefig('caution_panel_buttons_overview.png', dpi=110, bbox_inches='tight', facecolor='#f4f4f4')
print('schematic %.1f x %.1f mm, scale 1:%.2f, button drawn at %.2f mm dia' % (DIAG_W, PH * K, 1 / K, BUTTON_D * K))
print('buttons (drawn frame, mm):', [tuple(round(v, 1) for v in b_) for b_ in BUTTONS])
