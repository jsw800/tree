"""Write what detection found: per-LED table, re-shoot lists, 3D plot, optional overlays."""
from __future__ import annotations

import csv
import os

import numpy as np

from . import view as view_mod
from .fuse import Fused

STATUS_COLORS = {'measured': '#9aa0a6', 'partial': '#f29900', 'estimated': '#d93025'}


def write_report(report_dir: str, fused: Fused, normalized: np.ndarray, views: dict, images_root: str,
                 overlays: bool = False):
    os.makedirs(report_dir, exist_ok=True)
    n = len(fused.status)

    with open(os.path.join(report_dir, 'leds.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['index', 'x', 'y', 'z', 'status', 'views_used'] + [f'{v}_note' for v in views] + ['notes'])
        for i in range(n):
            w.writerow([i, *np.round(normalized[i], 4), fused.status[i], ' '.join(fused.used[i])]
                       + [views[v].notes.get(i, '') for v in views] + ['; '.join(fused.notes[i])])

    flagged = [i for i in range(n) if fused.status[i] != 'measured' or fused.notes[i]]
    lines = [
        f'LEDs: {n}',
        f'measured in 3D: {fused.status.count("measured")}',
        f'partly estimated: {fused.status.count("partial")}',
        f'estimated from neighbours: {fused.status.count("estimated")}',
        f'string-length limit: {fused.max_step:.0f}px between neighbouring LEDs',
        '',
        'Camera timing stretches relabelled: ' + (', '.join(
            f'{v} frames {a}-{b - 1} ({s:+d})' for v, runs in fused.shifts.items() for a, b, s in runs) or 'none'),
        '',
        'Per view (frames worth re-shooting; "not visible" from one side is often just branches):',
    ]
    for name, v in views.items():
        lines.append(f'  {name}: limit {v.max_step:.0f}px')
        for reason, idx in view_mod.reshoot_list(v).items():
            lines.append(f'    {reason}: {",".join(map(str, idx))}')
    lines += ['', f'Worth a look on the tree ({len(flagged)}): ' + ','.join(map(str, flagged)), '']
    for i in flagged:
        lines.append(f'  {i} [{fused.status[i]}] ' + '; '.join(fused.notes[i]))
    with open(os.path.join(report_dir, 'summary.txt'), 'w') as f:
        f.write('\n'.join(lines) + '\n')

    _plot(os.path.join(report_dir, 'plot.html'), normalized, fused)
    if overlays and flagged:
        _overlays(os.path.join(report_dir, 'overlays'), flagged, views, images_root)
    return flagged


def _plot(path, pts, fused: Fused):
    try:
        import plotly.graph_objects as go
    except ImportError:
        return
    traces = [go.Scatter3d(x=pts[:, 0], y=pts[:, 1], z=pts[:, 2], mode='lines',
                           line=dict(color='#dadce0', width=2), hoverinfo='skip', name='string')]
    for status, color in STATUS_COLORS.items():
        idx = [i for i, s in enumerate(fused.status) if s == status]
        if not idx:
            continue
        traces.append(go.Scatter3d(
            x=pts[idx, 0], y=pts[idx, 1], z=pts[idx, 2], mode='markers', name=status,
            marker=dict(size=4 if status == 'measured' else 6, color=color),
            text=[f'LED {i}<br>{"<br>".join(fused.notes[i])}' for i in idx], hoverinfo='text'))
    fig = go.Figure(traces)
    fig.update_layout(scene=dict(aspectmode='data'), margin=dict(l=0, r=0, t=30, b=0),
                      title='LED positions (hover for notes)')
    fig.write_html(path, include_plotlyjs='cdn')


def _overlays(out_dir, indices, views, images_root):
    """One image per flagged LED: the four views, candidates in blue, chosen in green."""
    from PIL import Image, ImageDraw
    os.makedirs(out_dir, exist_ok=True)
    tile_w, tile_h = 480, 270
    for i in indices:
        sheet = Image.new('RGB', (tile_w * 2, tile_h * 2))
        for k, (name, v) in enumerate(views.items()):
            path = os.path.join(images_root, name, f'{i}.png')
            if not os.path.exists(path):
                continue
            with Image.open(path) as im:
                im = im.convert('RGB').point(lambda p: min(255, p * 3))
            d = ImageDraw.Draw(im)
            fr = v.frames.get(i)
            for r, c, _, _ in (fr.candidates if fr else []):
                d.ellipse([c - 25, r - 25, c + 25, r + 25], outline=(0, 160, 255), width=4)
            ch = v.chosen.get(i)
            if ch:
                d.ellipse([ch[1] - 40, ch[0] - 40, ch[1] + 40, ch[0] + 40], outline=(0, 255, 0), width=6)
            tile = im.resize((tile_w, tile_h))
            ImageDraw.Draw(tile).text((5, 5), f'{name} {v.notes.get(i, "")}', fill=(255, 255, 255))
            sheet.paste(tile, ((k % 2) * tile_w, (k // 2) * tile_h))
        sheet.save(os.path.join(out_dir, f'{i}.png'))
