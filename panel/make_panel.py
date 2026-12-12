#!/usr/bin/env python3
"""Generate laser-cut DXFs for the panel traced from photos (units: mm).
Geometry is defined in the as-photographed frame (origin bottom-left, notched
corners on the left), then rotated 90 deg CCW and mirrored left-right for output."""
import math
import ezdxf
from shapely.geometry import Polygon, Point, box
from shapely.geometry.polygon import orient

IN = 25.4
W0, H0 = 236.5, 636.0        # outline as measured from the photos
W, H = 9.125 * IN, 24.75 * IN  # target envelope: 231.775 x 628.65 mm (9 1/8 x 24 3/4 in)
SX, SY = W / W0, H / H0      # measured positions are scaled per axis to fit the envelope
NOTCH = 35.0                 # square inset notch at the two left corners
PIECE = H / 3                # 209.55 mm (8 1/4 in) per piece, straight seams
R = 5.0                      # fillet radius on every corner (seam ends stay square)
BOLT_D, INSET = 4.0, 8.0
PITCH = H / 12
CLEAR = 5.0                  # min gap between a bolt hole edge and any cutout
BUTTON_GROW = 1.10           # button-area cutouts are 10 % larger than measured
PLATE_WIDEN = 1.15           # centre cutout is 15 % longer along the panel's length

def sc(p):
    return (p[0] * SX, p[1] * SY)

def grow(rect, k, anchor_right=False):
    """Scale an axis-aligned rect (x0, y0, x1, y1) by k about its centre.
    anchor_right keeps x1 fixed (cutout open to the panel edge)."""
    x0, y0, x1, y1 = rect
    cy, hy = (y0 + y1) / 2, (y1 - y0) / 2 * k
    if anchor_right:
        return (x1 - (x1 - x0) * k, cy - hy, x1, cy + hy)
    cx, hx = (x0 + x1) / 2, (x1 - x0) / 2 * k
    return (cx - hx, cy - hy, cx + hx, cy + hy)

# cutouts measured from the marker footprints in the photos (x0, y0, x1, y1), photo frame
PLATE = (*sc((85, 203)), *sc((147, 299)))                                   # centre plate
_pc, _ph = (PLATE[1] + PLATE[3]) / 2, (PLATE[3] - PLATE[1]) / 2 * PLATE_WIDEN
PLATE = (PLATE[0], _pc - _ph, PLATE[2], _pc + _ph)                          # widened along the panel's length
EDGE = grow((*sc((183, 33.5)), W, 134 * SY), BUTTON_GROW, anchor_right=True)  # button area, open to edge
SLOT = grow((*sc((103.5, 331)), *sc((168.2, 436))), BUTTON_GROW)             # button area, squared up
EDGE = (EDGE[0], EDGE[1], W + 1, EDGE[3])
CUTOUTS = [PLATE, EDGE, SLOT]

panel = Polygon([(NOTCH, 0), (W, 0), (W, H), (NOTCH, H), (NOTCH, H - NOTCH),
                 (0, H - NOTCH), (0, NOTCH), (NOTCH, NOTCH)])
cuts = [box(*c) for c in CUTOUTS]
for c in cuts:
    panel = panel.difference(c)

ys = [PITCH / 2 + PITCH * k for k in range(12)]
xs = [61.5 * SX, 117.0 * SX, 172.5 * SX]
bolts = [(W - INSET, y) for y in ys] + [(INSET, y) for y in ys[1:-1]]
bolts += [(x, INSET) for x in xs] + [(x, H - INSET) for x in xs]
bolts += [(NOTCH + INSET, NOTCH + INSET), (NOTCH + INSET, H - NOTCH - INSET)]
ec = (EDGE[1] + EDGE[3]) / 2
bolts += [(EDGE[0] - INSET, ec - PITCH / 2), (EDGE[0] - INSET, ec + PITCH / 2)]  # alongside the edge cutout
bolts += [(W - INSET, EDGE[1] / 2)]                                   # corner tab beside the edge cutout
bolts = [b for b in bolts
         if all(Point(b).distance(c) >= CLEAR + BOLT_D / 2 for c in cuts)
         and panel.contains(Point(b))]

SEAMS = (PIECE, 2 * PIECE)
def on_seam(p):
    return any(abs(p[1] - s) < 1e-6 for s in SEAMS)

def rot(p):                  # 90 deg CCW, then mirrored left-right
    return (p[1], p[0])

def fillet(ring, r):
    """ring: list of (x,y) (closed implied). Returns LWPOLYLINE points (x,y,bulge)."""
    n = len(ring); out = []
    for i in range(n):
        p0, p1, p2 = ring[i - 1], ring[i], ring[(i + 1) % n]
        if on_seam(p1):
            out.append((p1[0], p1[1], 0.0)); continue
        a = (p0[0] - p1[0], p0[1] - p1[1]); b = (p2[0] - p1[0], p2[1] - p1[1])
        la, lb = math.hypot(*a), math.hypot(*b)
        ang = math.acos(max(-1, min(1, (a[0] * b[0] + a[1] * b[1]) / (la * lb))))
        t = r / math.tan(ang / 2)
        lim_a = la if on_seam(p0) else la / 2
        lim_b = lb if on_seam(p2) else lb / 2
        t = min(t, lim_a, lim_b)
        cross = a[0] * b[1] - a[1] * b[0]          # >0 => right turn (travelling p0->p1->p2)
        bulge = math.tan((math.pi - ang) / 4) * (-1 if cross > 0 else 1)
        s = (p1[0] + a[0] / la * t, p1[1] + a[1] / la * t)
        e = (p1[0] + b[0] / lb * t, p1[1] + b[1] / lb * t)
        out.append((s[0], s[1], bulge)); out.append((e[0], e[1], 0.0))
    return out

def rings(poly):
    poly = orient(poly)
    for ring in [poly.exterior] + list(poly.interiors):
        yield [(round(x, 4), round(y, 4)) for x, y in ring.coords[:-1]]

def poly_only(g):            # drop zero-area slivers where a cutout edge lies on a seam
    parts = [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 1]
    assert len(parts) == 1
    return parts[0]

pieces = [poly_only(panel.intersection(box(-5, i * PIECE, W + 5, (i + 1) * PIECE))) for i in range(3)]
assert all(p.geom_type == 'Polygon' for p in pieces)

def save_tight(d, path):
    """Save with header extents and drawing limits set to the exact geometry bounds (no padding)."""
    from ezdxf import bbox as _bb
    e = _bb.extents(d.modelspace())
    lo = (round(e.extmin.x, 6) + 0.0, round(e.extmin.y, 6) + 0.0); hi = (round(e.extmax.x, 6), round(e.extmax.y, 6))
    msp = d.modelspace()          # ezdxf writes the header values from the modelspace layout on save
    msp.reset_extents((*lo, 0), (*hi, 0)); msp.reset_limits(lo, hi)
    d.header['$EXTMIN'] = (*lo, 0); d.header['$EXTMAX'] = (*hi, 0)
    d.saveas(path)

def new_doc():
    d = ezdxf.new('R2010'); d.units = ezdxf.units.MM
    d.layers.add('CUT_OUTLINE', color=1); d.layers.add('CUT_HOLES', color=3)
    return d

def emit(msp, idx, dx=0.0):
    for ring in rings(pieces[idx]):
        pts = []
        for x, y, b in fillet(ring, R):
            X, Y = rot((x, y)); pts.append((X + dx, Y, -b))  # mirroring reverses arc direction
        msp.add_lwpolyline(pts, format='xyb', close=True, dxfattribs={'layer': 'CUT_OUTLINE'})
    n = 0
    for b in bolts:
        if idx * PIECE <= b[1] < (idx + 1) * PIECE:
            X, Y = rot(b); msp.add_circle((X + dx, Y), BOLT_D / 2, dxfattribs={'layer': 'CUT_HOLES'}); n += 1
    return n

d = new_doc(); total = sum(emit(d.modelspace(), i) for i in range(3)); save_tight(d, 'panel_assembled.dxf')
assert total == len(bolts)
# cut layout: same order as assembled, 10 mm gaps
d = new_doc()
for i in range(3):
    emit(d.modelspace(), i, dx=i * 10.0)
save_tight(d, 'panel_3pieces_cut.dxf')
print('bolt holes:', len(bolts))

# one file per piece, each with its lower-left bounding-box corner at (0, 0)
from ezdxf import bbox
for name, idx in (('panel_1_left', 0), ('panel_2_middle', 1), ('panel_3_right', 2)):
    d = new_doc(); m = d.modelspace(); emit(m, idx)
    ext = bbox.extents(m)
    for e in m:
        e.translate(-ext.extmin.x, -ext.extmin.y, 0)
    save_tight(d, name + '.dxf')
    print(name, 'size %.1f x %.1f mm' % (ext.size.x, ext.size.y), 'entities', len(m))

for nm, c in (('plate', PLATE), ('edge button area', EDGE), ('slot button area', SLOT)):
    print(nm, 'x %.1f..%.1f  y %.1f..%.1f  (%.1f x %.1f)' % (c[0], min(c[2], W), c[1], c[3], min(c[2], W) - c[0], c[3] - c[1]))
