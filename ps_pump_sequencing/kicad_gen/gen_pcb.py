#!/usr/bin/env python3
"""Generate the KiCad 7 PCB (.kicad_pcb) from circuit.py.

Must run with KiCad's bundled python (it needs the pcbnew module):
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 gen_pcb.py
Footprints are placed and connected (ratsnest); traces are NOT routed.
"""
import os
import sys

import wx  # noqa: E402
_APP = wx.App(False)  # pcbnew needs a wx app for some operations
import pcbnew  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import circuit  # noqa: E402

FPDIR = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/"
PROJ_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/kicad"
OUT = os.environ.get("PS_PCB_OUT", PROJ_DIR)  # trial boards can be written elsewhere
MM = pcbnew.FromMM
BW, BH = (float(os.environ["PS_BW"]), float(os.environ["PS_BH"])) if "PS_BW" in os.environ else (94.5, 19.0)  # board size, mm: narrow strip for heat-shrink tubing (opt_place.py PS_PACK=1)

# (x, y, rotation_deg, side)  — board origin at top-left, +y down
PLACE = {  # opt_place.py PS_PACK=1, 19 mm strip for heat-shrink; connector labels on B.SilkS
    "C1": (42, 15.5, 90),
    "C2": (48.5, 4, 270),
    "C3": (65.25, 4.75, 0),
    "C4": (21.75, 14.25, 180),
    "C5": (76.25, 15, 180),
    "C6": (60.75, 6.5, 90),
    "D2": (18.25, 8.75, 270),
    "D3": (28.75, 15, 180),
    "D4": (43, 4.5, 0),
    "D5": (56, 3.25, 90),
    "F1": (12.39, 4.42, 0),
    "J1": (4.25, 9.5, 270),
    "J2": (90, 9.5, 90),
    "R1": (54.75, 9, 90),
    "R10": (26.75, 4, 90),
    "R11": (31.25, 4.25, 90),
    "R12": (72.75, 10.5, 90),
    "R13": (40.75, 9.75, 270),
    "R14": (81.75, 7.75, 270),
    "R6": (71, 5, 0),
    "R8": (20.75, 3.25, 0),
    "R9": (23.75, 9.75, 270),
    "RV1": (60, 12.25, 180),
    "TVS1": (13.25, 10.25, 90),
    "U1": (47, 11, 270),
    "U2": (66.75, 10.75, 180),
    "U3": (35.75, 10, 180),
    "U4": (77.25, 8.5, 0),
    "Z1": (29.75, 8.75, 180),
}

# 4-layer stackup: F.Cu signals | In1.Cu GND plane | In2.Cu VBAT + 5V split plane | B.Cu signals + GND pour
COPPER_LAYERS = 4
PLANES = [  # (layer, net, area, priority). area "board" = whole board 0.5 mm in from the edge;
            # area ("around", NET, margin) = bounding box of NET's pads + margin. Higher priority fills
            # first; lower-priority zones on the same layer keep their clearance from it (= the split).
    ("In1.Cu", "GND", "board", 0),
    ("In2.Cu", "VBAT", "board", 0),
    ("In2.Cu", "+5V", ("around", "+5V", 2.5), 1),
    ("B.Cu", "GND", "board", 0),
]

# tracks kept across regeneration: ((ref, pad), (ref, pad), width mm, layer) - follows the parts when they move
TRACKS = [
    (("J1", "1"), ("F1", "1"), 1.5, "F.Cu"),  # IGN: J1-1 -> F1, drawn by the user in KiCad (pad to pad)
]


def load_fp(fpid):
    lib, name = fpid.split(":")
    libpath = (PROJ_DIR + "/" + circuit.LOCAL_FP_LIBS[lib]) if lib in circuit.LOCAL_FP_LIBS else FPDIR + lib + ".pretty"
    fp = pcbnew.FootprintLoad(libpath, name)
    if fp is None:
        raise SystemExit("footprint not found: " + fpid)
    return fp


def keepout_box(fp, pad_margin=0.25, with_ref=False):
    """Footprint extent in mm (l, t, r, b): courtyard united with all pads (+margin).

    JLC/EasyEDA footprints draw the courtyard around the body only, while the pads stick out
    beyond it, so the courtyard alone under-estimates the space a part needs.
    """
    fp.BuildCourtyardCaches()
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False, False)
    l, t, r, b = (pcbnew.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
    for pad in fp.Pads():
        pb = pad.GetBoundingBox()
        l = min(l, pcbnew.ToMM(pb.GetLeft()) - pad_margin)
        t = min(t, pcbnew.ToMM(pb.GetTop()) - pad_margin)
        r = max(r, pcbnew.ToMM(pb.GetRight()) + pad_margin)
        b = max(b, pcbnew.ToMM(pb.GetBottom()) + pad_margin)
    if with_ref and fp.Reference().IsVisible():  # keep the silkscreen reference readable
        rb = fp.Reference().GetBoundingBox()
        l, t = min(l, pcbnew.ToMM(rb.GetLeft())), min(t, pcbnew.ToMM(rb.GetTop()))
        r, b = max(r, pcbnew.ToMM(rb.GetRight())), max(b, pcbnew.ToMM(rb.GetBottom()))
    return l, t, r, b


def add_text(board, s, x, y, size=1.2, layer=pcbnew.F_SilkS, thick=0.18):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(thick))
    board.Add(t)


def main():
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(COPPER_LAYERS)
    for layer, *_ in PLANES:
        if layer.startswith("In"):  # inner plane layers: mark as power planes (autorouters keep off them)
            board.SetLayerType(board.GetLayerID(layer), pcbnew.LT_POWER)
    parts = circuit.footprint_parts()

    # nets
    nets = {}
    for d in parts.values():
        for n in d["nets"].values():
            if n not in nets:
                ni = pcbnew.NETINFO_ITEM(board, n)
                board.Add(ni)
                nets[n] = ni

    # footprints
    first_unit_uuid = {}
    for p in circuit.PARTS:
        first_unit_uuid.setdefault(p["ref"], circuit.uid(p["ref"], p["unit"]))
    missing = set(parts) - set(PLACE)
    if missing:
        raise SystemExit("no placement for: %s" % sorted(missing))
    for ref, d in sorted(parts.items()):
        fp = load_fp(d["fp"])
        fp.SetFPIDAsString(d["fp"])
        fp.SetReference(ref)
        fp.SetValue(d["val"])
        fp.SetPath(pcbnew.KIID_PATH("/" + first_unit_uuid[ref]))
        if ref in circuit.LCSC:
            fp.SetProperty("LCSC Part", circuit.LCSC[ref][0])
            fp.SetProperty("MPN", circuit.LCSC[ref][1])
        if not circuit.in_bom(ref):
            fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        x, y, rot = PLACE[ref]
        fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        fp.SetOrientationDegrees(rot)
        for pad in fp.Pads():
            n = d["nets"].get(pad.GetNumber())
            if n:
                pad.SetNet(nets[n])
        board.Add(fp)

    padmap = {(f.GetReference(), pd.GetNumber()): pd for f in board.GetFootprints() for pd in f.Pads()}
    for a, b, w, layer in TRACKS:
        pa, pb = padmap[a], padmap[b]
        if pa.GetNetname() != pb.GetNetname():
            raise SystemExit("track %s-%s: pads are on different nets" % (a, b))
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pa.GetPosition())
        t.SetEnd(pb.GetPosition())
        t.SetWidth(MM(w))
        t.SetLayer(board.GetLayerID(layer))
        t.SetNet(pa.GetNet())
        board.Add(t)

    # board outline
    edge = pcbnew.PCB_SHAPE(board)
    edge.SetShape(pcbnew.SHAPE_T_RECT)
    edge.SetStart(pcbnew.VECTOR2I(0, 0))
    edge.SetEnd(pcbnew.VECTOR2I(MM(BW), MM(BH)))
    edge.SetLayer(pcbnew.Edge_Cuts)
    edge.SetWidth(MM(0.1))
    board.Add(edge)

    # copper planes / pours
    for layer, net, area, prio in PLANES:
        x0, y0, x1, y1 = 0.5, 0.5, BW - 0.5, BH - 0.5
        if area != "board":
            _, anet, margin = area
            pts = [(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y))
                   for f in board.GetFootprints() for p in f.Pads() if p.GetNetname() == anet]
            x0 = max(x0, min(x for x, _ in pts) - margin)
            y0 = max(y0, min(y for _, y in pts) - margin)
            x1 = min(x1, max(x for x, _ in pts) + margin)
            y1 = min(y1, max(y for _, y in pts) + margin)
            print("%s area on %s: x %.1f..%.1f, y %.1f..%.1f mm" % (net, layer, x0, x1, y0, y1))
        zone = pcbnew.ZONE(board)
        zone.SetLayer(board.GetLayerID(layer))
        zone.SetNetCode(nets[net].GetNetCode())
        zone.SetAssignedPriority(prio)
        zone.SetLocalClearance(MM(0.5 if area != "board" else 0.3))
        zone.SetMinThickness(MM(0.25))
        zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        ol = zone.Outline()
        ol.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ol.Append(MM(x), MM(y))
        board.Add(zone)

    # silkscreen
    title = pcbnew.PCB_TEXT(board)  # on the back: the top side is full on the narrow board
    title.SetText("PS PUMP SEQUENCER  rev1")
    title.SetPosition(pcbnew.VECTOR2I(MM(BW / 2), MM(BH / 2)))
    title.SetLayer(pcbnew.B_SilkS)
    title.SetMirrored(True)
    title.SetTextSize(pcbnew.VECTOR2I(MM(1.4), MM(1.4)))
    title.SetTextThickness(MM(0.2))
    board.Add(title)
    # connector pin labels on the BOTTOM silkscreen (nothing is mounted there), mirrored so they read
    # correctly from below, right next to each pin - keeps the top side free for parts
    for fp in board.GetFootprints():
        dx = {"J1": 4.6, "J2": -4.6}.get(fp.GetReference())
        if dx is None:
            continue
        fp.Reference().SetVisible(False)  # the pin labels identify J1 / J2
        for pad in fp.Pads():
            pos = pad.GetPosition()
            name = pad.GetNetname().replace("IGN_IN", "IGN")
            t = pcbnew.PCB_TEXT(board)
            t.SetText(name)
            t.SetPosition(pcbnew.VECTOR2I(pos.x + MM(dx), pos.y))
            t.SetLayer(pcbnew.B_SilkS)
            t.SetMirrored(True)
            t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))
            t.SetTextThickness(MM(0.18))
            board.Add(t)

    path = "%s/%s.kicad_pcb" % (OUT, circuit.PROJECT)
    pcbnew.SaveBoard(path, board)
    # Zone filling needs a board attached to a project: reload from disk, fill, save again.
    board = pcbnew.LoadBoard(path)
    if os.environ.get("NO_FILL") != "1":
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(path, board)
    dsn = path.replace(".kicad_pcb", ".dsn")
    try:
        ok = pcbnew.ExportSpecctraDSN(board, dsn)
        print("DSN export (for Freerouting):", "ok" if ok else "failed", dsn)
    except Exception as e:  # API differs between KiCad versions
        print("DSN export not available:", e)

    circuit.merge_netclasses(path.replace(".kicad_pcb", ".kicad_pro"))

    # --- checks: courtyard overlaps, off-board parts, connectivity
    fps = list(board.GetFootprints())
    boxes = {}
    for fp in fps:
        boxes[fp.GetReference()] = keepout_box(fp)
    refs = sorted(boxes)
    issues = 0
    for i, a in enumerate(refs):
        l, t, r, b = boxes[a]
        if l < 0 or t < 0 or r > BW or b > BH:
            print("OFF-BOARD %s %s" % (a, tuple(round(v, 1) for v in boxes[a])))
            issues += 1
        for bref in refs[i + 1:]:
            L, T, R, B = boxes[bref]
            if l < R and L < r and t < B and T < b:
                print("OVERLAP %s / %s" % (a, bref))
                issues += 1
    # airwire length: per net, minimum spanning tree over pad centres (lower = connected parts closer)
    import math
    padpos = {}
    for fp in fps:
        for pad in fp.Pads():
            n = pad.GetNetname()
            if n and not n.startswith("unconnected"):
                q = pad.GetPosition()
                padpos.setdefault(n, []).append((pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)))
    per_net = {}
    for n, pts in padpos.items():
        if n in {net for _, net, *_ in PLANES}:
            continue  # plane nets connect through vias, not traces
        done, rest, tot = [pts[0]], pts[1:], 0.0
        while rest:
            d, k = min((math.dist(a, b), i) for i, b in enumerate(rest) for a in done)
            tot += d
            done.append(rest.pop(k))
        per_net[n] = tot
    print("airwire length (excl. plane nets %s): %.0f mm; longest nets: %s" % (
        "/".join(sorted({net for _, net, *_ in PLANES})),
        sum(per_net.values()), ", ".join("%s %.0f" % kv for kv in sorted(per_net.items(), key=lambda kv: -kv[1])[:5])))
    board.BuildConnectivity()
    conn = board.GetConnectivity()
    print("footprints:", len(fps), " nets:", len(nets), " unrouted connections:", conn.GetUnconnectedCount(False))
    print("placement issues:", issues)
    print("wrote", path)


if __name__ == "__main__":
    main()
