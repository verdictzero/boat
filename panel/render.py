#!/usr/bin/env python3
"""Render PNG previews of the DXFs written by make_panel.py."""
import ezdxf, numpy as np, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from ezdxf import path as ep

# existing holes measured from the photos (as-photographed frame), shown dashed in the preview only
HOLES = [((94.5, 291), 4), ((137.5, 291), 4), ((94.5, 209.5), 4), ((137.5, 209.5), 4), ((115.5, 250.5), 28),
         ((208.5, 56.5), 25.4), ((208.5, 107.0), 25.4), ((143.0, 401.3), 25.4), ((128.8, 359.6), 25.4)]
SX, SY = 9.125 * 25.4 / 236.5, 24.75 * 25.4 / 636.0   # same per-axis scaling as make_panel.py
rot = lambda p: (p[1] * SY, p[0] * SX)

def draw(ax, f):
    d = ezdxf.readfile(f); assert not d.audit().errors
    for e in d.modelspace():
        if e.dxftype() == 'CIRCLE':
            ax.add_patch(Circle((e.dxf.center.x, e.dxf.center.y), e.dxf.radius, fill=False, ec='red'))
        else:
            assert e.closed
            p = np.array([(v.x, v.y) for v in ep.make_path(e).flattening(0.05)]); ax.plot(p[:, 0], p[:, 1], 'r', lw=1)
    ax.set_aspect('equal')

for f, holes in (('panel_assembled', False), ('panel_3pieces_cut', False), ('panel_assembled', True)):
    fig, ax = plt.subplots(figsize=(14, 5.6)); draw(ax, f + '.dxf'); ax.axis('off')
    if holes:
        for c, dia in HOLES:
            ax.add_patch(Circle(rot(c), dia / 2, fill=False, ec='#12a012', lw=1.3, ls=(0, (4, 3))))
    out = 'panel_holes_preview.png' if holes else ('panel_cut_red.png' if f == 'panel_3pieces_cut' else f + '.png')
    fig.savefig(out, dpi=150, bbox_inches='tight', facecolor='white'); plt.close(fig)

fig, axs = plt.subplots(1, 3, figsize=(15, 6))
for ax, f in zip(axs, ('panel_1_left', 'panel_2_middle', 'panel_3_right')):
    draw(ax, f + '.dxf'); ax.set_title(f + '.dxf', fontsize=10); ax.grid(True, lw=0.3, alpha=0.5); ax.tick_params(labelsize=7)
fig.savefig('panel_final_pieces.png', dpi=110, bbox_inches='tight', facecolor='white')
