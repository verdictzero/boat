#!/usr/bin/env python3
"""Generate laser-cut DXFs for the panel traced from photos (units: mm).
Origin = bottom-left of the outline as photographed (notched corners on the left)."""
import ezdxf

W, H = 236.5, 636.0          # overall outline
NOTCH = 35.0                 # square inset notch replacing each rounded corner
PIECE = H / 3                # 212 mm per piece
JOG = (80.0, 152.0, 200.0)   # seam 1 steps down to y=200 between these x's (clears plate bolts)
BOLT_D, INSET = 4.0, 8.0     # perimeter bolt holes
PITCH = 53.0

# --- features measured from the photos ---
PLATE_BOLTS = [(94.5, 291.0), (137.5, 291.0), (94.5, 209.5), (137.5, 209.5)]  # 43 x 81.5 pattern
PLATE_BOLT_D = 4.0
PLATE_HOLE = ((115.5, 250.5), 28.0)
BIG_HOLES = [(208.5, 56.5), (208.5, 107.0), (143.0, 401.3), (128.8, 359.6)]   # quarter-marked holes
BIG_D = 25.4
# marker footprints (reference only)
FOOT = [
    [(85, 203), (147, 203), (147, 299), (85, 299)],
    [(183, 33.5), (W, 33.5), (W, 134), (183, 134)],
    [(95.5, 347.5), (155.9, 324.3), (189.2, 411.1), (128.8, 434.3)],  # 64.7 x 93, tilted ~21 deg
]

x0, x1, yj = JOG
pieces = [
    [(NOTCH, 0), (W, 0), (W, PIECE), (x1, PIECE), (x1, yj), (x0, yj), (x0, PIECE), (0, PIECE), (0, NOTCH), (NOTCH, NOTCH)],
    [(0, PIECE), (x0, PIECE), (x0, yj), (x1, yj), (x1, PIECE), (W, PIECE), (W, 2 * PIECE), (0, 2 * PIECE)],
    [(0, 2 * PIECE), (W, 2 * PIECE), (W, H), (NOTCH, H), (NOTCH, H - NOTCH), (0, H - NOTCH)],
]

ys = [PITCH / 2 + PITCH * k for k in range(12)]
xs = [61.5, 117.0, 172.5]
bolts = [(W - INSET, y) for y in ys] + [(INSET, y) for y in ys[1:-1]]
bolts += [(x, INSET) for x in xs] + [(x, H - INSET) for x in xs]
bolts += [(NOTCH + INSET, NOTCH + INSET), (NOTCH + INSET, H - NOTCH - INSET)]

def inside(poly, p):
    x, y = p; c = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            c = not c
    return c

circles = [(p, BOLT_D) for p in bolts] + [(p, PLATE_BOLT_D) for p in PLATE_BOLTS]
circles += [PLATE_HOLE] + [(p, BIG_D) for p in BIG_HOLES]

def new_doc():
    d = ezdxf.new('R2010'); d.units = ezdxf.units.MM
    d.layers.add('CUT_OUTLINE', color=1); d.layers.add('CUT_HOLES', color=3); d.layers.add('REFERENCE', color=5)
    return d

def emit(msp, idx, dx=0.0, dy=0.0):
    poly = pieces[idx]
    msp.add_lwpolyline([(x + dx, y + dy) for x, y in poly], close=True, dxfattribs={'layer': 'CUT_OUTLINE'})
    n = 0
    for (c, d) in circles:
        if inside(poly, c):
            msp.add_circle((c[0] + dx, c[1] + dy), d / 2, dxfattribs={'layer': 'CUT_HOLES'}); n += 1
    return n

# 1) assembled view (with marker footprints for reference)
d = new_doc(); m = d.modelspace(); total = sum(emit(m, i) for i in range(3))
for f in FOOT:
    m.add_lwpolyline(f, close=True, dxfattribs={'layer': 'REFERENCE'})
d.saveas('panel_assembled.dxf')
assert total == len(circles), (total, len(circles))

# 2) cut layout: three pieces side by side, 10 mm apart
d = new_doc(); m = d.modelspace()
for i in range(3):
    ymin = min(y for _, y in pieces[i])
    emit(m, i, dx=i * (W + 10), dy=-ymin)
d.saveas('panel_3pieces_cut.dxf')
print('holes:', total, 'perimeter bolts:', len(bolts))
