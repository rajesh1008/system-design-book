"""Grounding computer-use actions on the accessibility tree versus screen coordinates.

A small page is an accessibility tree of nodes with role, accessible name and bounding box. A layout
shift (banner inserted, font scaling) moves boxes. Coordinate replay clicks a remembered point; semantic
grounding finds the node by role and name, then clicks its current center.
"""
import random

def page(shift_y=0, scale=1.0, extra_banner=False):
    y0 = 60 if extra_banner else 0
    nodes = [("heading", "Change your flight", (20, 20 + y0, 400, 40)),
             ("button", "Keep current flight", (20, 120 + y0, 180, 36)),
             ("button", "Accept new flight", (220, 120 + y0, 180, 36)),
             ("button", "Request refund", (420, 120 + y0, 160, 36)),
             ("link", "Fare rules", (20, 180 + y0, 90, 20))]
    return [(r, n, (int(x * scale), int((y + shift_y) * scale), int(w * scale), int(h * scale))) for r, n, (x, y, w, h) in nodes]

def hit(nodes, pt):
    for r, n, (x, y, w, h) in nodes:
        if x <= pt[0] <= x + w and y <= pt[1] <= y + h: return (r, n)
    return None

def by_role_name(nodes, role, name):
    m = [(r, n, b) for r, n, b in nodes if r == role and n == name]
    if len(m) != 1: return None
    x, y, w, h = m[0][2]; return (x + w // 2, y + h // 2)

def trial(n=5_000, seed=47):
    rng = random.Random(seed); base = page(); target = ("button", "Request refund")
    remembered = by_role_name(base, *target)
    res = {"coordinate_correct": 0, "coordinate_wrong_button": 0, "coordinate_nothing": 0, "semantic_correct": 0}
    for _ in range(n):
        p = page(shift_y=rng.choice([0, 0, 8, 24, 60]), scale=rng.choice([1.0, 1.0, 1.1, 1.25]), extra_banner=rng.random() < 0.2)
        h = hit(p, remembered)
        if h == target: res["coordinate_correct"] += 1
        elif h is None: res["coordinate_nothing"] += 1
        else: res["coordinate_wrong_button"] += 1
        res["semantic_correct"] += hit(p, by_role_name(p, *target)) == target
    return res
