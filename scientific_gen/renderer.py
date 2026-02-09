"""SVG rendering engine for scientific diagrams.

Takes a DiagramSpec and produces an SVG string. Three layout algorithms:
flowchart (vertical DAG), cycle (circular), pathway (layered compartments).
"""

from __future__ import annotations
import math
from collections import defaultdict, deque
from .schemas import DiagramSpec, Node, Edge


# -- color palette keyed on node category --

COLORS = {
    "enzyme": ("#DBEAFE", "#2563EB"),       # light blue / blue
    "substrate": ("#D1FAE5", "#059669"),     # light green / green
    "product": ("#FEF3C7", "#D97706"),       # light yellow / amber
    "intermediate": ("#EDE9FE", "#7C3AED"),  # light purple / purple
    "signal": ("#FFEDD5", "#EA580C"),        # light orange / orange
    "receptor": ("#FCE7F3", "#DB2777"),      # light pink / pink
    "cofactor": ("#F0FDFA", "#0D9488"),      # light teal / teal
}
DEFAULT_COLOR = ("#F3F4F6", "#374151")       # gray


def _color(node: Node):
    return COLORS.get(node.category, DEFAULT_COLOR)


# -- SVG primitives --

def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _rounded_rect(x, y, w, h, fill, stroke, rx=10):
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
    )


def _ellipse(cx, cy, rx, ry, fill, stroke):
    return (
        f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
    )


def _diamond(cx, cy, size, fill, stroke):
    s = size / 2
    pts = f"{cx},{cy - s} {cx + s},{cy} {cx},{cy + s} {cx - s},{cy}"
    return (
        f'<polygon points="{pts}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
    )


def _text(content, x, y, size=13, anchor="middle", weight="normal", fill="#1F2937"):
    escaped = _escape(content)
    # wrap long labels
    if len(content) > 18:
        words = content.split()
        mid = len(words) // 2
        line1 = " ".join(words[:mid])
        line2 = " ".join(words[mid:])
        return (
            f'<text x="{x}" y="{y}" font-family="Inter, Helvetica, Arial, sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">'
            f'<tspan x="{x}" dy="-0.4em">{_escape(line1)}</tspan>'
            f'<tspan x="{x}" dy="1.2em">{_escape(line2)}</tspan>'
            f'</text>'
        )
    return (
        f'<text x="{x}" y="{y}" font-family="Inter, Helvetica, Arial, sans-serif" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">'
        f'{escaped}</text>'
    )


def _line(x1, y1, x2, y2, stroke="#6B7280", marker=None, dashed=False):
    dash = ' stroke-dasharray="6,4"' if dashed else ""
    m = f' marker-end="url(#{marker})"' if marker else ""
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
        f'stroke="{stroke}" stroke-width="2"{dash}{m}/>'
    )


def _path(d, stroke="#6B7280", marker=None, dashed=False, fill="none"):
    dash = ' stroke-dasharray="6,4"' if dashed else ""
    m = f' marker-end="url(#{marker})"' if marker else ""
    return (
        f'<path d="{d}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="2"{dash}{m}/>'
    )


def _arrow_markers():
    return """
  <defs>
    <marker id="arrowhead" viewBox="0 0 10 7" refX="10" refY="3.5"
            markerWidth="10" markerHeight="7" orient="auto-start-reverse">
      <polygon points="0 0, 10 3.5, 0 7" fill="#6B7280"/>
    </marker>
    <marker id="inhibit" viewBox="0 0 2 10" refX="1" refY="5"
            markerWidth="2" markerHeight="10" orient="auto">
      <line x1="1" y1="0" x2="1" y2="10" stroke="#6B7280" stroke-width="2"/>
    </marker>
  </defs>"""


def _marker_for_edge(edge: Edge) -> str | None:
    if edge.edge_type == "inhibition":
        return "inhibit"
    return "arrowhead"


def _wrap_svg(width, height, content):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}">\n'
        f'  <style>\n'
        f'    text {{ dominant-baseline: central; }}\n'
        f'  </style>\n'
        f'{_arrow_markers()}\n'
        f'{content}\n'
        f'</svg>'
    )


# -- node rendering --

NODE_W = 150
NODE_H = 50


def _render_node(node: Node, cx, cy):
    fill, stroke = _color(node)
    parts = []

    if node.shape == "ellipse" or node.shape == "circle":
        rx = NODE_W / 2 if node.shape == "ellipse" else NODE_H / 2
        ry = NODE_H / 2
        parts.append(_ellipse(cx, cy, rx, ry, fill, stroke))
    elif node.shape == "diamond":
        parts.append(_diamond(cx, cy, NODE_H, fill, stroke))
    else:
        x = cx - NODE_W / 2
        y = cy - NODE_H / 2
        rx = 10 if node.shape == "rounded" else 3
        parts.append(_rounded_rect(x, y, NODE_W, NODE_H, fill, stroke, rx))

    parts.append(_text(node.label, cx, cy, weight="600", fill=stroke))

    if node.description:
        parts.append(_text(node.description, cx, cy + NODE_H / 2 + 14, size=11, fill="#6B7280"))

    return "\n".join(parts)


# -- layout helpers --

def _topo_sort(nodes: list[Node], edges: list[Edge]) -> list[str]:
    """Kahn's algorithm. Falls back to input order if graph has cycles."""
    graph = defaultdict(list)
    in_deg = defaultdict(int)
    ids = [n.id for n in nodes]
    for nid in ids:
        in_deg[nid] = 0
    for e in edges:
        graph[e.source].append(e.target)
        in_deg[e.target] += 1

    q = deque(nid for nid in ids if in_deg[nid] == 0)
    result = []
    while q:
        n = q.popleft()
        result.append(n)
        for nb in graph[n]:
            in_deg[nb] -= 1
            if in_deg[nb] == 0:
                q.append(nb)

    # if we didn't get everything, there's a cycle — just use input order
    if len(result) != len(ids):
        return ids
    return result


def _edge_positions(spec: DiagramSpec, positions: dict[str, tuple[float, float]]):
    """Yield (edge, x1, y1, x2, y2) with shortened lines so arrows don't overlap nodes."""
    for e in spec.edges:
        if e.source not in positions or e.target not in positions:
            continue
        sx, sy = positions[e.source]
        tx, ty = positions[e.target]
        # shorten by half node height at each end
        dx, dy = tx - sx, ty - sy
        dist = math.sqrt(dx * dx + dy * dy)
        if dist < 1:
            continue
        ux, uy = dx / dist, dy / dist
        margin = NODE_H / 2 + 4
        yield e, sx + ux * margin, sy + uy * margin, tx - ux * margin, ty - uy * margin


# -- flowchart renderer --

def render_flowchart(spec: DiagramSpec) -> str:
    order = _topo_sort(spec.nodes, spec.edges)
    node_map = {n.id: n for n in spec.nodes}

    pad = 60
    gap_y = 100
    width = max(400, NODE_W + pad * 2)
    cx = width / 2

    positions = {}
    for i, nid in enumerate(order):
        positions[nid] = (cx, pad + NODE_H / 2 + i * gap_y)

    height = pad * 2 + len(order) * gap_y

    parts = []
    # title
    parts.append(_text(spec.title, cx, 24, size=18, weight="700", fill="#111827"))

    # edges first (behind nodes)
    for e, x1, y1, x2, y2 in _edge_positions(spec, positions):
        marker = _marker_for_edge(e)
        parts.append(_line(x1, y1, x2, y2, marker=marker, dashed=e.style == "dashed"))
        if e.label:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            parts.append(_text(e.label, mx + 10, my, size=11, anchor="start", fill="#6B7280"))

    # nodes
    for nid in order:
        cx_n, cy_n = positions[nid]
        parts.append(_render_node(node_map[nid], cx_n, cy_n))

    return _wrap_svg(width, height, "\n".join(parts))


# -- cycle renderer --

def render_cycle(spec: DiagramSpec) -> str:
    node_map = {n.id: n for n in spec.nodes}
    ring = spec.cycle_nodes or [n.id for n in spec.nodes]

    n = len(ring)
    r = max(160, n * 35)  # scale radius with node count
    pad = 100
    cx, cy = r + pad, r + pad + 30
    size = int((r + pad) * 2)

    positions = {}
    for i, nid in enumerate(ring):
        # start from top, go clockwise
        angle = -math.pi / 2 + (2 * math.pi * i / n)
        positions[nid] = (cx + r * math.cos(angle), cy + r * math.sin(angle))

    # place non-ring nodes outside the circle near their connected ring node
    for node in spec.nodes:
        if node.id not in positions:
            # find a connected ring node
            connected_to = None
            for e in spec.edges:
                if e.source == node.id and e.target in positions:
                    connected_to = e.target
                    break
                if e.target == node.id and e.source in positions:
                    connected_to = e.source
                    break
            if connected_to:
                rx, ry = positions[connected_to]
                # push outward from center
                dx, dy = rx - cx, ry - cy
                dist = math.sqrt(dx * dx + dy * dy)
                if dist > 0:
                    positions[node.id] = (rx + dx / dist * 80, ry + dy / dist * 80)
                else:
                    positions[node.id] = (rx + 80, ry)
            else:
                positions[node.id] = (cx, cy)

    parts = []
    parts.append(_text(spec.title, cx, 24, size=18, weight="700", fill="#111827"))

    # arc edges between consecutive ring nodes
    for i in range(n):
        src = ring[i]
        tgt = ring[(i + 1) % n]
        sx, sy = positions[src]
        tx, ty = positions[tgt]

        # find the matching edge for label
        label = None
        for e in spec.edges:
            if e.source == src and e.target == tgt:
                label = e.label
                break

        # curved arc
        dx, dy = tx - sx, ty - sy
        dist = math.sqrt(dx * dx + dy * dy)
        if dist < 1:
            continue

        ux, uy = dx / dist, dy / dist
        margin = NODE_H / 2 + 4
        ax1, ay1 = sx + ux * margin, sy + uy * margin
        ax2, ay2 = tx - ux * margin, ty - uy * margin

        # arc radius — slight curve
        arc_r = dist * 0.8
        d = f"M {ax1},{ay1} A {arc_r},{arc_r} 0 0,1 {ax2},{ay2}"
        parts.append(_path(d, marker="arrowhead"))

        if label:
            mx = (sx + tx) / 2
            my = (sy + ty) / 2
            # offset label outward from center
            ldx, ldy = mx - cx, my - cy
            ldist = math.sqrt(ldx * ldx + ldy * ldy)
            if ldist > 0:
                offset = 20
                lx = mx + ldx / ldist * offset
                ly = my + ldy / ldist * offset
            else:
                lx, ly = mx, my - 20
            parts.append(_text(label, lx, ly, size=10, fill="#6B7280"))

    # non-ring edges (side reactions)
    ring_set = set(ring)
    for e in spec.edges:
        is_ring_edge = False
        for i in range(n):
            if e.source == ring[i] and e.target == ring[(i + 1) % n]:
                is_ring_edge = True
                break
        if is_ring_edge:
            continue
        if e.source in positions and e.target in positions:
            sx, sy = positions[e.source]
            tx, ty = positions[e.target]
            dx, dy = tx - sx, ty - sy
            dist = math.sqrt(dx * dx + dy * dy)
            if dist < 1:
                continue
            ux, uy = dx / dist, dy / dist
            margin = NODE_H / 2 + 4
            parts.append(_line(
                sx + ux * margin, sy + uy * margin,
                tx - ux * margin, ty - uy * margin,
                stroke="#9CA3AF", marker="arrowhead", dashed=e.style == "dashed"
            ))
            if e.label:
                mx = (sx + tx) / 2
                my = (sy + ty) / 2
                parts.append(_text(e.label, mx, my - 8, size=10, fill="#9CA3AF"))

    # nodes on top
    for node in spec.nodes:
        if node.id in positions:
            parts.append(_render_node(node, *positions[node.id]))

    return _wrap_svg(size, size, "\n".join(parts))


# -- pathway renderer --

def render_pathway(spec: DiagramSpec) -> str:
    node_map = {n.id: n for n in spec.nodes}

    if spec.layers and spec.layer_labels:
        layer_list = spec.layers
        labels = spec.layer_labels
    else:
        # auto-assign: one layer per node, top to bottom
        order = _topo_sort(spec.nodes, spec.edges)
        layer_list = [[nid] for nid in order]
        labels = []

    pad = 60
    band_h = 120
    width = max(500, max(len(layer) for layer in layer_list) * (NODE_W + 40) + pad * 2)
    height = pad + len(layer_list) * band_h + pad

    positions = {}
    parts = []

    # title
    parts.append(_text(spec.title, width / 2, 28, size=18, weight="700", fill="#111827"))

    # draw compartment bands
    band_colors = ["#F9FAFB", "#F3F4F6", "#E5E7EB", "#D1D5DB"]
    for i, layer in enumerate(layer_list):
        by = pad + i * band_h
        bc = band_colors[i % len(band_colors)]
        parts.append(
            f'<rect x="0" y="{by}" width="{width}" height="{band_h}" fill="{bc}" opacity="0.5"/>'
        )
        if i < len(labels):
            parts.append(_text(labels[i], 50, by + 20, size=11, weight="600",
                              fill="#6B7280", anchor="start"))

        # position nodes within this band
        n_in_layer = len(layer)
        spacing = width / (n_in_layer + 1)
        for j, nid in enumerate(layer):
            nx = spacing * (j + 1)
            ny = by + band_h / 2 + 10
            positions[nid] = (nx, ny)

    # edges
    for e, x1, y1, x2, y2 in _edge_positions(spec, positions):
        marker = _marker_for_edge(e)
        parts.append(_line(x1, y1, x2, y2, marker=marker, dashed=e.style == "dashed"))
        if e.label:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            parts.append(_text(e.label, mx + 12, my, size=10, anchor="start", fill="#6B7280"))

    # nodes
    for node in spec.nodes:
        if node.id in positions:
            parts.append(_render_node(node, *positions[node.id]))

    return _wrap_svg(width, height, "\n".join(parts))


# -- dispatcher --

def render(spec: DiagramSpec) -> str:
    if spec.diagram_type == "cycle":
        return render_cycle(spec)
    elif spec.diagram_type == "pathway":
        return render_pathway(spec)
    else:
        return render_flowchart(spec)
