#!/usr/bin/env python3
"""Placement optimiser for the PS-pump PCB (run with KiCad's bundled python; writes NOTHING to kicad/).

Keeps the anchor footprints fixed and searches positions/rotations of all other footprints to minimise
the total airwire length (per-net minimum spanning tree over pad centres, GND excluded because it is the
bottom pour), plus a few weighted pairs that matter electrically (decoupling caps next to their pins,
the IN1 clamp next to U3's IN pin). Courtyards must not overlap (0.5 mm margin) and must stay on the board.

Prints a PLACE block to paste into gen_pcb.py.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_pcb  # noqa: E402  (no side effects on import)
import circuit  # noqa: E402
import pcbnew  # noqa: E402

BW, BH = gen_pcb.BW, gen_pcb.BH
MARGIN = 1.0      # part-to-part spacing (pads, courtyard and reference label), mm
EDGE = 0.6        # courtyard-to-board-edge spacing, mm
GRID = 0.25
SEEDS = tuple(int(x) for x in os.environ.get("PS_SEEDS", "1,2,3,4").split(","))
ITERS = int(os.environ.get("PS_ITERS", "40000"))
T0 = float(os.environ.get("PS_T0", "8.0"))
W0 = float(os.environ.get("PS_W0", "2.0"))  # start overlap-penalty weight (400 = strict from the start)  # start temperature (lower = refine a warm start)

# Narrow strip for heat-shrink tubing: J1 / J2 at the two ends, centred across the width, wires exiting
# along the tube axis. F1 stays on J1's IGN row (user placement).
J1Y = BH / 2
J2X, J2Y = BW - 4.5, BH / 2
ANCHORS = {
    "J1": (4.25, J1Y, 270), "F1": (12.39, J1Y - 5.08, 0),
    "J2": (J2X, J2Y, 90),
}
def keepouts(bw):
    """(x0, y0, x1, y1) top-side keep-outs. None: the J1/J2 pin labels are on the bottom silkscreen."""
    return []


KEEPOUT = keepouts(BW)
# signal-flow order for the narrow-strip packer (PS_PACK=1)
FLOW = ["TVS1", "D2", "R8", "Z1", "R10", "R9", "D3",
        "R11", "C4", "U3", "R13",
        "D4", "C1", "U1", "C2", "C3", "R1", "RV1", "D5", "C6", "U2", "R6",
        "R12", "C5", "U4", "R14"]
PAIRS = [  # (refA, padA, refB, padB, weight): extra cost = weight * distance
    ("C4", "1", "U3", "9", 3), ("C5", "1", "U4", "9", 3),
    ("Z1", "1", "U3", "2", 3), ("R10", "1", "U3", "2", 1.5),
    ("C6", "1", "U2", "5", 3), ("C2", "1", "U1", "1", 3), ("C1", "1", "U1", "8", 3),
    ("TVS1", "1", "F1", "2", 3), ("R11", "1", "U3", "4", 1.5), ("R12", "1", "U4", "4", 1.5),
]


def geometry():
    """Per ref and rotation: courtyard bbox offsets and pad offsets (relative to the footprint origin)."""
    parts = circuit.footprint_parts()
    geo = {}
    scratch = pcbnew.BOARD()  # courtyard caches need the footprint to belong to a board
    for ref, d in parts.items():
        fp = gen_pcb.load_fp(d["fp"])
        if ref.startswith("J"):
            fp.Reference().SetVisible(False)  # hidden on the board (see gen_pcb.py)
        scratch.Add(fp)
        geo[ref] = {}
        for rot in (0, 90, 180, 270):
            fp.SetOrientationDegrees(rot)
            fp.SetPosition(pcbnew.VECTOR2I(0, 0))
            fp.BuildCourtyardCaches()
            cy = fp.GetCourtyard(pcbnew.F_CrtYd)
            box = gen_pcb.keepout_box(fp, with_ref=True)
            pads = [(p.GetNumber(), pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for p in fp.Pads()]
            geo[ref][rot] = (box, pads)
    return parts, geo


def pack(state0):
    """Greedy left-to-right packing of FLOW parts into the strip (anchors J1/F1 already fixed)."""
    parts, geo = GEO
    st = {r: list(v) for r, v in state0.items()}
    placed = [geo_box(r, st) for r in ("J1", "F1")]
    kos = keepouts(1000.0)
    netof = {}
    for r in parts:
        for num, net in parts[r]["nets"].items():
            if net not in {n for _, n, *_ in gen_pcb.PLANES}:
                netof.setdefault(net, []).append(r)
    done = {"J1", "F1"}
    for r in FLOW:
        best = None
        for rot in (0, 90, 180, 270):
            l, t, rr, b = geo[r][rot][0]
            y = math.ceil((EDGE - t) / GRID) * GRID
            while y + b <= BH - EDGE + 1e-9:
                x = 8.0 - l
                for (pl, pt, pr, pb) in placed + kos:
                    if y + t < pb + MARGIN and y + b > pt - MARGIN:
                        x = max(x, pr + MARGIN - l)
                x = math.ceil(x / GRID) * GRID
                st[r] = [x, y, rot]
                # stay close to already-placed parts it connects to
                near = 0.0
                for num, net in parts[r]["nets"].items():
                    for o in netof.get(net, []):
                        if o in done and o != r:
                            near += math.dist((x, y), (st[o][0], st[o][1]))
                c = (x + rr) * 3.0 + 0.15 * near
                if best is None or c < best[0]:
                    best = (c, [x, y, rot])
                y += 0.5
        st[r] = best[1]
        placed.append(geo_box(r, st))
        done.add(r)
    right = max(bx[2] for bx in placed)
    bw = math.ceil((right + MARGIN + 9.0) * 2) / 2  # + J2 body (8.55 mm from the board edge)
    return st, bw


def geo_box(r, st):
    x, y, rot = st[r]
    l, t, rr, b = GEO[1][r][rot][0]
    return x + l, y + t, x + rr, y + b


GEO = None


def main():
    global GEO
    parts, geo = geometry()
    GEO = (parts, geo)
    refs = sorted(parts)
    movable = [r for r in refs if r not in ANCHORS]
    # start layout: PS_START=<file with a PLACE block> found on a PS_START_W x PS_START_H board
    # (warm start, e.g. the previous size's result), else the current gen_pcb.PLACE; scaled into this board
    start_place, w0, h0 = gen_pcb.PLACE, gen_pcb.BW, gen_pcb.BH
    if os.environ.get("PS_START"):
        import re
        txt = open(os.environ["PS_START"]).read()
        blk = txt[txt.index("PLACE = {"):]
        blk = blk[:blk.index("}") + 1]
        start_place = {m.group(1): (float(m.group(2)), float(m.group(3)), int(m.group(4)))
                       for m in re.finditer(r'"(\w+)": \(([-\d.]+), ([-\d.]+), (-?\d+)\)', blk)}
        w0, h0 = float(os.environ["PS_START_W"]), float(os.environ["PS_START_H"])
    state = {}
    for r in refs:
        if r in ANCHORS:
            x, y, rot = ANCHORS[r]
        else:
            x, y, rot = start_place[r]
            x, y = min(max(x * BW / w0, 3), BW - 3), min(max(y * BH / h0, 3), BH - 3)
        state[r] = [float(x), float(y), int(rot) % 360]
    neighbours = {r: set() for r in refs}  # parts sharing a (non-plane) net

    plane_nets = {net for _, net, *_ in gen_pcb.PLANES}  # reached through vias, not traces
    nets = {}
    for r in refs:
        for num, net in parts[r]["nets"].items():
            if net not in plane_nets:
                nets.setdefault(net, []).append((r, num))
    # split-plane islands ("around" areas): keep them compact and keep other plane nets' pads out of them
    islands = [(net, area[2]) for _, net, area, _ in gen_pcb.PLANES if area != "board"]
    pads_of = {}
    for r in refs:
        for num, net in parts[r]["nets"].items():
            pads_of.setdefault(net, []).append((r, num))
    same_layer_others = {net: [n for l2, n, a2, _ in gen_pcb.PLANES
                               if n != net and l2 == next(l for l, n1, *_ in gen_pcb.PLANES if n1 == net)]
                         for net, _ in islands}
    nets = {n: v for n, v in nets.items() if len(v) > 1}
    padoff = {r: {rot: {num: (dx, dy) for num, dx, dy in geo[r][rot][1]} for rot in geo[r]} for r in refs}
    for members in nets.values():
        rs = {r for r, _ in members}
        for r in rs:
            neighbours[r] |= rs - {r}
    for a, _, b, _, _ in PAIRS:
        neighbours[a].add(b)
        neighbours[b].add(a)

    def padxy(r, num, st):
        x, y, rot = st[r]
        dx, dy = padoff[r][rot][num]
        return x + dx, y + dy

    def box(r, st):
        x, y, rot = st[r]
        l, t, rr, b = geo[r][rot][0]
        return x + l, y + t, x + rr, y + b

    def mst(pts):
        done, rest, tot = [pts[0]], pts[1:], 0.0
        while rest:
            d, k = min((math.dist(a, b), i) for i, b in enumerate(rest) for a in done)
            tot += d
            done.append(rest.pop(k))
        return tot

    def wirelen(st):
        return sum(mst([padxy(r, num, st) for r, num in members]) for members in nets.values())

    def overlap(a, b, m):
        w = min(a[2], b[2]) - max(a[0], b[0]) + m
        h = min(a[3], b[3]) - max(a[1], b[1]) + m
        return w * h if w > 0 and h > 0 else 0.0

    def penalty(st):
        boxes = {r: box(r, st) for r in refs}
        pen = 0.0
        for i, a in enumerate(refs):
            ba = boxes[a]
            for b in refs[i + 1:]:
                if a in ANCHORS and b in ANCHORS:
                    continue
                pen += overlap(ba, boxes[b], MARGIN)
            if a not in ANCHORS:
                for k in KEEPOUT:
                    pen += overlap(ba, k, MARGIN)
                pen += max(0, EDGE - ba[0]) + max(0, EDGE - ba[1]) + max(0, ba[2] - (BW - EDGE)) + max(0, ba[3] - (BH - EDGE))
        return pen

    def island_cost(st):
        """Island area (mm^2 / 20) + heavy penalty for foreign plane pads inside an island."""
        c = 0.0
        for net, margin in islands:
            pts = [padxy(r, num, st) for r, num in pads_of[net]]
            x0, y0 = min(p[0] for p in pts) - margin, min(p[1] for p in pts) - margin
            x1, y1 = max(p[0] for p in pts) + margin, max(p[1] for p in pts) + margin
            c += (x1 - x0) * (y1 - y0) / 20.0
            for other in same_layer_others[net]:
                for r, num in pads_of.get(other, []):
                    x, y = padxy(r, num, st)
                    if x0 - 1 < x < x1 + 1 and y0 - 1 < y < y1 + 1:
                        c += 200.0
        return c

    def pairs_cost(st):
        return sum(w * math.dist(padxy(a, pa, st), padxy(b, pb, st)) for a, pa, b, pb, w in PAIRS)

    def cost(st, w=400.0):
        return wirelen(st) + pairs_cost(st) + island_cost(st) + w * penalty(st)

    if os.environ.get("PS_PACK") == "1":
        state, bw = pack(state)
        print("packed length: %.2f mm" % bw)
        globals()["BW"] = bw
        ANCHORS["J2"] = (bw - 4.5, J2Y, 90)
        state["J2"] = [bw - 4.5, J2Y, 90]
        KEEPOUT[:] = keepouts(bw)

    best_overall = None
    for seed in SEEDS:
        rnd = random.Random(seed)
        st = {r: list(v) for r, v in state.items()}
        cur = cost(st)
        best, best_c = {r: list(v) for r, v in st.items()}, cur
        n_it = ITERS
        for it in range(n_it):
            T = T0 * (0.002 / T0) ** (it / n_it)
            if it % 500 == 0:  # overlap penalty ramps up: parts can slide past each other early on
                w = W0 + (400.0 - W0) * (it / n_it) ** 2
                cur = cost(st, w)
            r = rnd.choice(movable)
            old = {r: list(st[r])}
            mv = rnd.random()
            if mv < 0.12 and neighbours[r]:  # pull towards a connected part
                nb = rnd.choice(sorted(neighbours[r]))
                f = rnd.uniform(0.1, 0.5)
                st[r][0] = round((st[r][0] + f * (st[nb][0] - st[r][0])) / GRID) * GRID
                st[r][1] = round((st[r][1] + f * (st[nb][1] - st[r][1])) / GRID) * GRID
            elif mv < 0.7:
                s = 0.5 + 6.0 * T / 8.0
                st[r][0] = round((st[r][0] + rnd.gauss(0, s)) / GRID) * GRID
                st[r][1] = round((st[r][1] + rnd.gauss(0, s)) / GRID) * GRID
            elif mv < 0.9:
                st[r][2] = rnd.choice((0, 90, 180, 270))
            else:
                r2 = rnd.choice(movable)
                old[r2] = list(st[r2])
                st[r][0], st[r2][0] = st[r2][0], st[r][0]
                st[r][1], st[r2][1] = st[r2][1], st[r][1]
            for rr in old:  # board edge is a hard limit: clamp the moved part(s) onto the board
                if rr in ANCHORS:
                    continue
                l, t, r2, b2 = geo[rr][st[rr][2]][0]
                lo_x, hi_x = EDGE - l, BW - EDGE - r2
                lo_y, hi_y = EDGE - t, BH - EDGE - b2
                lo_x, hi_x = math.ceil(lo_x / GRID) * GRID, math.floor(hi_x / GRID) * GRID  # round inwards
                lo_y, hi_y = math.ceil(lo_y / GRID) * GRID, math.floor(hi_y / GRID) * GRID
                if lo_x <= hi_x:
                    st[rr][0] = min(max(st[rr][0], lo_x), hi_x)
                if lo_y <= hi_y:
                    st[rr][1] = min(max(st[rr][1], lo_y), hi_y)
            c = cost(st, w)
            if c < cur or rnd.random() < math.exp((cur - c) / T):
                cur = c
                cf = c if w >= 400.0 else cost(st)
                if cf < best_c:
                    best_c, best = cf, {k: list(v) for k, v in st.items()}
            else:
                st.update(old)
        print("seed %d: cost %.1f  wire %.0f mm  pairs %.1f  island %.1f  penalty %.3f" % (
            seed, best_c, wirelen(best), pairs_cost(best), island_cost(best), penalty(best)))
        if best_overall is None or best_c < best_overall[0]:
            best_overall = (best_c, best)

    best = best_overall[1]
    print("\nstart: wire %.0f mm, island %.1f, penalty %.3f  ->  best: wire %.0f mm, island %.1f, penalty %.3f" % (
        wirelen(state), island_cost(state), penalty(state), wirelen(best), island_cost(best), penalty(best)))
    bx = {r: box(r, best) for r in refs}
    for i, a in enumerate(refs):
        for b in refs[i + 1:]:
            if not (a in ANCHORS and b in ANCHORS) and overlap(bx[a], bx[b], MARGIN) > 0:
                print("  overlap: %s / %s" % (a, b))
        if a not in ANCHORS:
            for k in KEEPOUT:
                if overlap(bx[a], k, MARGIN) > 0:
                    print("  overlap: %s / keep-out %s" % (a, k))
            l, t, r_, b_ = bx[a]
            if l < EDGE or t < EDGE or r_ > BW - EDGE or b_ > BH - EDGE:
                print("  off-board: %s %s (%.1f x %.1f mm)" % (a, tuple(round(v, 1) for v in bx[a]), r_ - l, b_ - t))
    print("\nBOARD = %g x %g mm" % (BW, BH))
    print("\nPLACE = {")
    for r in refs:
        x, y, rot = best[r]
        print('    "%s": (%g, %g, %d),' % (r, x, y, rot))
    print("}")


if __name__ == "__main__":
    main()
