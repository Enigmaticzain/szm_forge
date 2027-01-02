"""Orthographic mesh sections. Same scale across each row, positive Y up."""
import math

from shapely import box

from test_gear_placement import roll

INK, RED, BLUE, TEAL = "#102d40", "#d32843", "#3d64a6", "#008175"


def draw(path, before, aligned, after, risk):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1420 1050" width="1420" height="1050">',
             '<title>Driven shaft placement and sampled interference in extruded spur gears</title>',
             '<rect width="1420" height="1050" fill="#f3f6f8"/>']
    add = parts.append

    def label(x, y, s, size=16, color=INK, weight=400):
        add(f'<text x="{x}" y="{y}" font-family="DejaVu Sans,sans-serif" font-weight="{weight}"'
            f' font-size="{size}" fill="{color}">{s}</text>')

    def rect(x, y, width, height, fill):
        add(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{fill}"/>')

    def scene(data, angle, x, y, width, height, scale, focus, axes=False):
        pair, center, z = data[:3]
        a, b = roll(pair, center, z, math.radians(angle))
        hit = a.intersection(b)
        dx, dy = x + width / 2 - scale * focus[0], y + height / 2 + scale * focus[1]
        clip = box((x - dx) / scale, (dy - y - height) / scale,
                   (x + width - dx) / scale, (dy - y) / scale)
        for shape, fill, stroke in [(a, "#b8ceed", BLUE), (b, "#9cdbd2", TEAL), (hit, RED, RED)]:
            clipped = shape.intersection(clip)
            for p in getattr(clipped, "geoms", [clipped]):
                if p.is_empty or p.geom_type != "Polygon":
                    continue
                rings = [p.exterior, *p.interiors]
                d = " ".join("M" + " ".join(f"{dx+u*scale:.4f},{dy-v*scale:.4f}"
                                            for u, v in ring.coords) + "Z" for ring in rings)
                add(f'<path d="{d}" fill="{fill}" fill-rule="evenodd" stroke="{stroke}" stroke-width="1"/>')
        if axes:
            add(f'<path d="M{x+15} {dy} h{width-30}" stroke="{INK}" stroke-dasharray="7 5"/>')
            for u, v in [(0, 0), (80, 0)]:
                cx = dx + u * scale
                add(f'<path d="M{cx-9} {dy}h18 M{cx} {dy-9}v18" stroke="{INK}" stroke-width="2"/>')
            cx, cy = dx + scale * center[0], dy - scale * center[1]
            color = RED if abs(center[1]) > .01 else INK
            add(f'<circle cx="{cx}" cy="{cy}" r="5" fill="{color}" stroke="white"/>')
            rect(x+20, y+height-20, scale*20, 3, INK)
            label(x+20, y+height-28, "20 mm", 14)
        return hit

    label(40, 55, "Where the driven gear actually runs", 34, INK, 700)
    label(40, 88, "External spur pair   /   2 mm module    ·    20° pressure angle    ·    10 mm face    ·    zero backlash", 18)
    for x, data, title in [(40, before, "01    Original"), (720, after, "02    Local phase and radial roots")]:
        rect(x, 114, 660, 498, "white")
        label(x+20, 149, title, 22, INK, 700)
        u, v = data[1]
        label(x+20, 179, f"Driven axis   ({u:.5f}, {v:+.5f}) mm", 17, RED if x == 40 else TEAL, 700)
        scene(data, before[4], x, 183, 660, 399, 2.96, (59, 2), axes=True)
        label(x+20, 598, f"Peak sampled overlap    {data[3]:.8g} mm²", 17, INK, 700)
    label(40, 642, f"Both at +{before[4]:.5f}° driver rotation. Crosses mark design axes. The dot marks the measured driven axis.", 17)
    label(40, 691, "Root detail", 24, INK, 700)
    label(226, 691, "Red marks intersecting material. Each window is 1 mm wide and shows one contact site.", 17)
    for x, data, title in [(40, aligned, "Placement alone  /  20–60"),
                           (490, after, "Both changes  /  20–60"),
                           (940, risk, "Undercut risk  /  20–12")]:
        rect(x, 714, 440, 276, "white")
        label(x+12, 742, title, 18, INK, 700)
        ref = risk if data is risk else aligned
        a, b = roll(ref[0], ref[1], ref[2], math.radians(ref[4]))
        hits = a.intersection(b)
        site = max(getattr(hits, "geoms", [hits]), key=lambda p: p.area)
        scene(data, ref[4], x+12, 758, 416, 175, 416, site.centroid.coords[0])
        label(x+12, 959, f"{data[3]:.8g} mm²   at   +{ref[4]:.5f}°", 17, RED if data[3] else TEAL, 700)
        label(x+12, 981, "Whole-section overlap", 14)
    label(40, 1028, "512 stations over one pitch plus local probes. Zero sampled area does not establish continuous clearance.", 17)
    add("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")
