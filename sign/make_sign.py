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

d = ezdxf.new('R2010'); d.units = ezdxf.units.MM; m = d.modelspace()
d.layers.add('CUT', color=1); d.layers.add('ENGRAVE', color=7)
b = math.tan(math.pi / 8)   # bulge for a 90-degree arc
m.add_lwpolyline([(R, 0, 0), (W - R, 0, b), (W, R, 0), (W, H - R, b), (W - R, H, 0), (R, H, b), (0, H - R, 0), (0, R, b)],
                 format='xyb', close=True, dxfattribs={'layer': 'CUT'})
for c in holes:
    m.add_circle(c, HOLE_D / 2, dxfattribs={'layer': 'CUT'})
n = 0
for g in getattr(black, 'geoms', [black]):
    for ring in [g.exterior] + list(g.interiors):
        m.add_lwpolyline(list(ring.coords)[:-1], close=True, dxfattribs={'layer': 'ENGRAVE'}); n += 1
d.saveas('caution_panel.dxf')
print('engrave regions:', len(getattr(black, 'geoms', [black])), 'closed paths:', n)
print('clear area inside border: %.1f x %.1f mm' % (W - 2 * B_IN, H - 2 * B_IN))

import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.path import Path
from matplotlib.patches import PathPatch, Circle
fig, ax = plt.subplots(figsize=(5, 7.3))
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
ax.set_xlim(-5, W + 5); ax.set_ylim(-5, H + 5); ax.set_aspect('equal'); ax.axis('off')
fig.savefig('caution_panel.png', dpi=170, bbox_inches='tight', facecolor='#f4f4f4')
