#!/usr/bin/env python3
"""Generate laser-cut DXFs for the panel traced from photos (units: mm).
Geometry is defined in the as-photographed frame (origin bottom-left, notched
corners on the left) and then rotated 90 deg CCW for output."""
import math
import ezdxf
from shapely.geometry import Polygon, Point, box
from shapely.geometry.polygon import orient

W, H = 236.5, 636.0          # overall outline (as photographed: W across, H long)
NOTCH = 35.0                 # square inset notch at the two left corners
PIECE = H / 3                # 212 mm per piece, straight seams
R = 5.0                      # fillet radius on every corner (seam ends stay square)
BOLT_D, INSET, PITCH = 4.0, 8.0, 53.0
CLEAR = 5.0                  # min gap between a bolt hole edge and any cutout

# cutouts measured from the marker footprints in the photos
CUTOUTS = [
    [(85, 203), (147, 203), (147, 299), (85, 299)],                    # centre plate, 62 x 96
    [(183, 33.5), (W + 1, 33.5), (W + 1, 134), (183, 134)],            # right-edge rectangle (open to edge)
    [(103.5, 331.0), (168.2, 331.0), (168.2, 436.0), (103.5, 436.0)],  # was tilted ~21 deg; squared up, centred on its two holes, runs 12 mm past the seam
]

panel = Polygon([(NOTCH, 0), (W, 0), (W, H), (NOTCH, H), (NOTCH, H - NOTCH),
                 (0, H - NOTCH), (0, NOTCH), (NOTCH, NOTCH)])
cuts = [Polygon(c) for c in CUTOUTS]
for c in cuts:
    panel = panel.difference(c)

ys = [PITCH / 2 + PITCH * k for k in range(12)]
xs = [61.5, 117.0, 172.5]
bolts = [(W - INSET, y) for y in ys] + [(INSET, y) for y in ys[1:-1]]
bolts += [(x, INSET) for x in xs] + [(x, H - INSET) for x in xs]
bolts += [(NOTCH + INSET, NOTCH + INSET), (NOTCH + INSET, H - NOTCH - INSET)]
bolts += [(183 - INSET, 57.25), (183 - INSET, 110.25)]                 # alongside the right-edge cutout
bolts = [b for b in bolts
         if all(Point(b).distance(c) >= CLEAR + BOLT_D / 2 for c in cuts)
         and panel.contains(Point(b))]

SEAMS = (PIECE, 2 * PIECE)
def on_seam(p):
    return any(abs(p[1] - s) < 1e-6 for s in SEAMS)

def rot(p):                  # 90 deg CCW, shifted back into +x
    return (H - p[1], p[0])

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

def new_doc():
    d = ezdxf.new('R2010'); d.units = ezdxf.units.MM
    d.layers.add('CUT_OUTLINE', color=1); d.layers.add('CUT_HOLES', color=3)
    return d

def emit(msp, idx, dx=0.0):
    for ring in rings(pieces[idx]):
        pts = []
        for x, y, b in fillet(ring, R):
            X, Y = rot((x, y)); pts.append((X + dx, Y, b))   # rotation preserves bulge sign
        msp.add_lwpolyline(pts, format='xyb', close=True, dxfattribs={'layer': 'CUT_OUTLINE'})
    n = 0
    for b in bolts:
        if idx * PIECE <= b[1] < (idx + 1) * PIECE:
            X, Y = rot(b); msp.add_circle((X + dx, Y), BOLT_D / 2, dxfattribs={'layer': 'CUT_HOLES'}); n += 1
    return n

d = new_doc(); total = sum(emit(d.modelspace(), i) for i in range(3)); d.saveas('panel_assembled.dxf')
assert total == len(bolts)
# cut layout: same order as assembled (piece 3 on the left), 10 mm gaps
d = new_doc()
for i in range(3):
    emit(d.modelspace(), i, dx=(2 - i) * 10.0)
d.saveas('panel_3pieces_cut.dxf')
print('bolt holes:', len(bolts))

# one file per piece, each with its lower-left bounding-box corner at (0, 0)
from ezdxf import bbox
for name, idx in (('panel_1_left', 2), ('panel_2_middle', 1), ('panel_3_right', 0)):
    d = new_doc(); m = d.modelspace(); emit(m, idx)
    ext = bbox.extents(m)
    for e in m:
        e.translate(-ext.extmin.x, -ext.extmin.y, 0)
    d.saveas(name + '.dxf')
    print(name, 'size %.1f x %.1f mm' % (ext.size.x, ext.size.y), 'entities', len(m))
