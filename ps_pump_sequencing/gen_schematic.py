#!/usr/bin/env python3
"""Generate the power-steering pump sequencer schematic as SVG + HTML."""
import os

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.environ.get("PS_DOC_OUT", SRC_DIR)  # build.py --check writes to a temp dir and compares
W, H = 1640, 1060
els = []
S = 'stroke="#1d1d1f" stroke-width="2" fill="none"'


def wire(*pts):
    p = " ".join(f"{x},{y}" for x, y in pts)
    els.append(f'<polyline points="{p}" {S}/>')


def dot(x, y):
    els.append(f'<circle cx="{x}" cy="{y}" r="4" fill="#1d1d1f"/>')


def text(x, y, s, anchor="start", size=14, color="#1d1d1f", weight="normal"):
    els.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
               f'fill="{color}" font-weight="{weight}">{s}</text>')


DRAWN = set()  # component references that appear in the drawing


def label2(x, y, ref, val, anchor="start"):
    DRAWN.add(ref)
    text(x, y - 2, ref, anchor, 14, "#1d1d1f", "bold")
    text(x, y + 14, val, anchor, 12, "#555")


def net(x, y, name, up=True):
    """Net label with a short stub (flag)."""
    dy = -14 if up else 14
    wire((x, y), (x, y + dy))
    ty = y + dy - 6 if up else y + dy + 16
    text(x, ty, name, "middle", 13, "#0a5bd8", "bold")


def gnd(x, y):
    wire((x, y), (x, y + 12))
    for i, w in enumerate((14, 9, 4)):
        yy = y + 12 + i * 5
        els.append(f'<line x1="{x-w}" y1="{yy}" x2="{x+w}" y2="{yy}" {S}/>')


def res_v(x, y1, y2, ref, val):
    m = (y1 + y2) / 2
    wire((x, y1), (x, m - 21))
    pts = [(x, m - 21)]
    for i in range(6):
        pts.append((x + (8 if i % 2 == 0 else -8), m - 17.5 + i * 7))
    pts.append((x, m + 21))
    wire(*pts)
    wire((x, m + 21), (x, y2))
    label2(x + 14, m, ref, val)


def res_h(x1, x2, y, ref, val):
    m = (x1 + x2) / 2
    wire((x1, y), (m - 21, y))
    pts = [(m - 21, y)]
    for i in range(6):
        pts.append((m - 17.5 + i * 7, y + (8 if i % 2 == 0 else -8)))
    pts.append((m + 21, y))
    wire(*pts)
    wire((m + 21, y), (x2, y))
    label2(m, y - 26, ref, val, "middle")


def cap_v(x, y1, y2, ref, val, polar=False):
    m = (y1 + y2) / 2
    wire((x, y1), (x, m - 5))
    wire((x, m + 5), (x, y2))
    els.append(f'<line x1="{x-15}" y1="{m-5}" x2="{x+15}" y2="{m-5}" stroke="#1d1d1f" stroke-width="3"/>')
    els.append(f'<line x1="{x-15}" y1="{m+5}" x2="{x+15}" y2="{m+5}" stroke="#1d1d1f" stroke-width="3"/>')
    if polar:
        text(x - 24, m - 8, "+", "middle", 14)
    label2(x + 20, m, ref, val)


def diode_v(x, y1, y2, ref, val, down=True, tvs=False, lx=14):
    m = (y1 + y2) / 2
    a, k = (m - 9, m + 9) if down else (m + 9, m - 9)
    wire((x, y1), (x, min(a, k)))
    wire((x, max(a, k)), (x, y2))
    els.append(f'<polygon points="{x-11},{a} {x+11},{a} {x},{k}" fill="#1d1d1f"/>')
    if tvs:
        d = 5 if down else -5
        wire((x - 15, k + d), (x - 11, k), (x + 11, k), (x + 15, k - d))
    else:
        els.append(f'<line x1="{x-11}" y1="{k}" x2="{x+11}" y2="{k}" stroke="#1d1d1f" stroke-width="3"/>')
    if lx >= 0:
        label2(x + lx, m, ref, val)
    else:
        label2(x + lx, m, ref, val, "end")


def diode_h(x1, x2, y, ref, val, right=True):
    m = (x1 + x2) / 2
    a, k = (m - 9, m + 9) if right else (m + 9, m - 9)
    wire((x1, y), (min(a, k), y))
    wire((max(a, k), y), (x2, y))
    els.append(f'<polygon points="{a},{y-11} {a},{y+11} {k},{y}" fill="#1d1d1f"/>')
    els.append(f'<line x1="{k}" y1="{y-11}" x2="{k}" y2="{y+11}" stroke="#1d1d1f" stroke-width="3"/>')
    label2(m, y - 28, ref, val, "middle")


def fuse_h(x1, x2, y, ref, val, below=False):
    m = (x1 + x2) / 2
    wire((x1, y), (m - 20, y))
    wire((m + 20, y), (x2, y))
    els.append(f'<rect x="{m-20}" y="{y-8}" width="40" height="16" {S}/>')
    wire((m - 20, y), (m + 20, y))
    label2(m, y + 24 if below else y - 26, ref, val, "middle")





def terminal(x, y, name, sub, left=False):
    els.append(f'<circle cx="{x}" cy="{y}" r="6" fill="white" stroke="#1d1d1f" stroke-width="2.5"/>')
    if left:
        text(x - 14, y + 5, name, "end", 15, "#c4120a", "bold")
        text(x - 14, y + 21, sub, "end", 12, "#555")
    else:
        text(x + 14, y + 5, name, "start", 15, "#c4120a", "bold")
        text(x + 14, y + 21, sub, "start", 12, "#555")




def regulator(x, y, ref, val):
    DRAWN.add(ref)
    els.append(f'<rect x="{x}" y="{y-24}" width="80" height="48" {S}/>')
    text(x + 40, y - 3, ref, "middle", 14, "#1d1d1f", "bold")
    text(x + 40, y + 13, val, "middle", 12, "#555")
    text(x + 6, y - 28, "IN", "start", 10, "#777")
    text(x + 74, y - 28, "OUT", "end", 10, "#777")
    return {"in": (x, y), "out": (x + 80, y), "gnd": (x + 40, y + 24)}


def section(x, y, w, h, title):
    els.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="none" '
               f'stroke="#c9c9ce" stroke-width="1.5" stroke-dasharray="4,4"/>')
    text(x + 12, y + 20, title, "start", 13, "#8a8a8e", "bold")



def ic_box(x, y, w, h, ref, val, left, right, top, bottom):
    """Generic IC: pins given as {name: offset}. Returns dict of pin coords."""
    DRAWN.add(ref)
    els.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#fafafc" stroke="#1d1d1f" stroke-width="2"/>')
    text(x + w / 2, y + h / 2 - 6, ref, "middle", 15, "#1d1d1f", "bold")
    for i, line in enumerate(val.split("|")):
        text(x + w / 2, y + h / 2 + 12 + i * 15, line, "middle", 12, "#555")
    pins = {}
    for n, o in left.items():
        pins[n] = (x, y + o); text(x + 6, y + o + 4, n, "start", 11, "#777")
    for n, o in right.items():
        pins[n] = (x + w, y + o); text(x + w - 6, y + o + 4, n, "end", 11, "#777")
    for n, o in top.items():
        pins[n] = (x + o, y); text(x + o, y + 14, n, "middle", 11, "#777")
    for n, o in bottom.items():
        pins[n] = (x + o, y + h); text(x + o, y + h - 6, n, "middle", 11, "#777")
    return pins


def netflag(x, y, name, side="left"):
    """Horizontal net label at a wire end."""
    if side == "left":
        text(x - 6, y + 5, name, "end", 13, "#0a5bd8", "bold")
    else:
        text(x + 6, y + 5, name, "start", 13, "#0a5bd8", "bold")


# ------------------------------------------------------------------ values from the KiCad netlist source
import sys as _sys
_sys.path.insert(0, os.path.join(SRC_DIR, "kicad_gen"))
import circuit  # noqa: E402
import kicad_netlist  # noqa: E402

# The design as KiCad sees it (netlist exported from kicad/ps_pump_sequencer.kicad_sch).
KCOMPS, KPINS = kicad_netlist.load()
_issues = kicad_netlist.diff_against_circuit(KCOMPS, KPINS)
if _issues:
    _sys.exit("NOT generating the HTML: the KiCad schematic differs from kicad_gen/circuit.py, "
              "which this drawing mirrors:\n  - " + "\n  - ".join(_issues) +
              "\nUpdate circuit.py (and the drawing in gen_schematic.py if the topology changed), then rebuild.")


def V(ref):
    """Value of a part, read from the KiCad schematic."""
    return KCOMPS[ref]["value"].replace("uF", "µF")


def mos(xc, yc, ref, val, p=False):
    """MOSFET symbol, vertical channel at xc. Gate on the left. Returns pin coords:
    G (gate), T (top terminal), B (bottom terminal). P-FET: T = source, B = drain; N-FET: T = drain, B = source."""
    DRAWN.add(ref)
    gx = xc - 20
    els.append(f'<line x1="{gx}" y1="{yc-16}" x2="{gx}" y2="{yc+16}" stroke="#1d1d1f" stroke-width="3"/>')
    wire((xc - 34, yc), (gx, yc))
    cx = gx + 7
    for yy in (yc - 18, yc - 4, yc + 10):
        els.append(f'<line x1="{cx}" y1="{yy}" x2="{cx}" y2="{yy+8}" stroke="#1d1d1f" stroke-width="3"/>')
    wire((cx, yc - 14), (xc, yc - 14), (xc, yc - 40))
    wire((cx, yc + 14), (xc, yc + 14), (xc, yc + 40))
    wire((cx, yc), (xc, yc))
    src_y = yc - 14 if p else yc + 14          # body tied to source
    wire((xc, yc), (xc, src_y))
    if p:   # arrow pointing out of the channel
        els.append(f'<polygon points="{cx+12},{yc} {cx+3},{yc-5} {cx+3},{yc+5}" fill="#1d1d1f"/>')
    else:   # arrow pointing into the channel
        els.append(f'<polygon points="{cx+2},{yc} {cx+11},{yc-5} {cx+11},{yc+5}" fill="#1d1d1f"/>')
    label2(xc + 12, yc + 4, ref, val)
    return {"G": (xc - 34, yc), "T": (xc, yc - 40), "B": (xc, yc + 40)}


def trim_v(x, y1, y2, ref, val):
    """Trimmer drawn as a resistor with a T-bar adjust arrow (wiper tied to one end)."""
    res_v(x, y1, y2, ref, val)
    m = (y1 + y2) / 2
    wire((x - 16, m + 16), (x + 14, m - 14))
    wire((x + 8, m - 20), (x + 20, m - 8))


# ------------------------------------------------------------------ sections
DY = 140  # extra height of the top row (two discrete switch channels); the delay section moves down by DY
section(20, 30, 410, 580, "POWER INPUT  (J1)")
section(445, 150, 560, 320, "LATCH  (START pulse → IN1, held by Start_latched feedback)")
section(1020, 30, 600, 580, "OUTPUT SWITCHES  (BTS5090 · P-FET)  →  J2")

# ------------------------------------------------------------------ power
RAIL = 80
terminal(50, RAIL, "", "")
DRAWN.update(("J1", "J2"))  # connector pins are drawn as terminals labelled J1-x / J2-x
text(36, RAIL + 30, "IGN +12V  (J1-1)", "start", 15, "#c4120a", "bold")
text(36, RAIL + 46, "switched ignition", "start", 12, "#555")
text(36, RAIL + 66, "GND = J1-3, J2-3", "start", 12, "#555")
wire((56, RAIL), (170, RAIL))
fuse_h(170, 260, RAIL, "F1", V("F1"))
wire((260, RAIL), (1175, RAIL), (1175, 110))
text(700, RAIL - 8, "VBAT", "middle", 12, "#0a5bd8", "bold")
dot(290, RAIL)
diode_v(290, RAIL, 170, "TVS1", V("TVS1"), down=False, tvs=True, lx=-18)
gnd(290, 170)
dot(335, RAIL)
cap_v(335, RAIL, 170, "", "")
DRAWN.add("C4")
gnd(335, 170)
text(355, 125, "C4", "start", 14, "#1d1d1f", "bold")
text(355, 141, V("C4"), "start", 12, "#555")

# ------------------------------------------------------------------ output switches (two identical channels)
def channel(y0, n, pf, nf, r_up, r_dn, ptc, j2pin, vbat_label):
    """VBAT -> R_up -> gate node -> P-FET; gate node -> R_dn -> N-FET drain; N-FET gate = input.
    P-FET drain -> PTC -> output terminal. Returns the N-FET gate input point."""
    rail = y0 + 20
    if vbat_label:
        wire((1220, rail), (1300, rail))
        text(1260, rail - 8, "VBAT", "middle", 12, "#0a5bd8", "bold")
    dot(1220, rail)
    res_v(1220, rail, rail + 60, r_up, V(r_up))
    pg = rail + 70
    wire((1220, rail + 60), (1220, rail + 80))
    dot(1220, pg)
    q = mos(1300, pg, pf, V(pf), p=True)
    wire((1220, pg), q["G"])
    wire(q["T"], (1300, rail))
    dot(1300, rail) if not vbat_label else None
    res_v(1220, pg, pg + 60, r_dn, V(r_dn))
    qn = mos(1220, pg + 100, nf, V(nf), p=False)
    wire((1220, pg + 60), qn["T"])
    gnd(*qn["B"])
    oy = q["B"][1]
    wire(q["B"], (1320, oy))
    fuse_h(1320, 1390, oy, ptc, V(ptc), below=True)  # below: the FET label sits above the wire
    wire((1390, oy), (1410, oy))
    terminal(1416, oy, n, "→ pump wire (J2-%d)" % j2pin)
    return qn["G"]


# Start_latched: BTS5090 smart high-side switch (pump wire + small relay, up to ~1 A)
u3 = ic_box(1100, 110, 150, 110, "U3", V("U3") + "|smart switch, 90 mΩ",
            left={"IN": 40}, right={"OUT": 40}, top={"VS": 75},
            bottom={"GND": 25, "DEN": 75, "IS": 125})
gnd(*u3["GND"])
gnd(*u3["DEN"])
res_v(u3["IS"][0], u3["IS"][1], u3["IS"][1] + 45, "R11", V("R11"))
gnd(u3["IS"][0], u3["IS"][1] + 45)
text(1268, 292, "DEN = GND: diagnostics off", "start", 11, "#777")
dot(1320, 150)  # D6: freewheel diode for the relay on Start_latched (cathode to Start_latched)
diode_v(1320, 150, 230, "D6", V("D6"), down=False)
gnd(1320, 230)
wire(u3["OUT"], (1410, 150))
terminal(1416, 150, "Start_latched", "→ pump wire + relay (J2-1)")
dot(1360, 150)
wire((1360, 150), (1360, 128))
text(1360, 120, "Start_latched", "middle", 13, "#0a5bd8", "bold")
g3 = u3["IN"]
g4 = channel(330, "Delayed_Start_latched", "Q2", "Q4", "R16", "R18", "F3", 2, vbat_label=True)
wire((1060, g4[1]), g4)
netflag(1060, g4[1], "IN2")
dot(1120, g4[1])
res_v(1120, g4[1], g4[1] + 60, "R19", V("R19"))
gnd(1120, g4[1] + 60)

# ------------------------------------------------------------------ latch
terminal(560, 220, "START", "12 V pulse (J1-2)", left=True)
wire((566, 220), (580, 220))
diode_h(580, 650, 220, "D2", V("D2"))
res_h(650, 760, 220, "R8", V("R8"))
wire((760, 220), (820, 220))
dot(800, 220)  # C7: START filter with R8 (label on the left, Z1's label sits to the right)
cap_v(800, 220, 300, "", "")
DRAWN.add("C7")
gnd(800, 300)
text(788, 252, "C7", "end", 14, "#1d1d1f", "bold")
text(788, 268, V("C7"), "end", 12, "#555")
wire((566, 330), (580, 330))
netflag(566, 330, "Start_latched (feedback)")
diode_h(580, 650, 330, "D3", V("D3"))
wire((650, 330), (650, 220))  # diode-OR: D3's cathode joins D2's at R8
dot(650, 220)
wire((820, 220), (1060, 220), (1060, g3[1]), g3)
text(1000, 212, "IN1", "middle", 13, "#0a5bd8", "bold")
dot(870, 220)
_z = V("Z1").split(" ", 1)  # part number on one line, voltage on the next
diode_v(870, 220, 320, "Z1", _z[0], down=False)
if len(_z) > 1:
    text(884, 298, _z[1], "start", 12, "#555")
gnd(870, 320)
dot(965, 220)
res_v(965, 220, 320, "R10", V("R10"))
gnd(965, 320)

_g0 = len(els)  # everything below is the delay section, drawn DY lower
section(20, 482, 1600, 560, "ADJUSTABLE DELAY  (TLC555 delay-on, powered from Start_latched)  →  drives IN2")
# ------------------------------------------------------------------ timer supply
Y = 250
wire((520, 520), (520, 530))
text(520, 514, "Start_latched", "middle", 13, "#0a5bd8", "bold")
diode_v(520, 530, 330 + Y, "D4", V("D4"), down=True)
wire((520, 330 + Y), (520, 350 + Y))
dot(520, 350 + Y)
wire((520, 350 + Y), (640, 350 + Y))
dot(580, 350 + Y)
cap_v(580, 350 + Y, 430 + Y, "C1", V("C1"))
gnd(580, 430 + Y)
text(520, 372 + Y, "VCC_T", "middle", 13, "#0a5bd8", "bold")
reg = regulator(640, 350 + Y, "U1", V("U1"))
wire(reg["gnd"], (680, 400 + Y))
gnd(680, 400 + Y)
wire(reg["out"], (820, 350 + Y))
dot(780, 350 + Y)
cap_v(780, 350 + Y, 430 + Y, "C2", V("C2"))
gnd(780, 430 + Y)
net(820, 350 + Y, "+5V")
wire((820, 350 + Y), (850, 350 + Y))
dot(820, 350 + Y)
res_v(850, 350 + Y, 410 + Y, "R20", V("R20") + " bleed")
gnd(850, 410 + Y)

# RC timing (delay-on): +5V -> C3 -> VT;  VT -> R1 -> RV1 -> GND;  D5 clamps VT to GND at power-off
net(880, 700, "+5V")
cap_v(880, 700, 780, "C3", V("C3"))
wire((880, 780), (880, 800))
dot(880, 790)
res_v(880, 800, 870, "R1", V("R1"))
trim_v(880, 870, 950, "RV1", V("RV1"))
gnd(880, 950)
dot(960, 790)
diode_v(960, 790, 870, "D5", V("D5"), down=False)
gnd(960, 870)

u2 = ic_box(1060, 750, 170, 150, "U2", V("U2") + "|CMOS 555",
            left={"TRIG": 40, "THRES": 80}, right={"OUT": 40, "DIS": 100},
            top={"VDD": 40, "RESET": 120}, bottom={"GND": 40, "CONT": 120})
wire((880, 790), u2["TRIG"])
text(1005, 782, "VT", "middle", 13, "#0a5bd8", "bold")
dot(1030, 790)
wire((1030, 790), (1030, 830), u2["THRES"])
net(*u2["VDD"], "+5V")
net(*u2["RESET"], "+5V")
gnd(*u2["GND"])
cx, cy = u2["CONT"]
cap_v(cx, cy, cy + 70, "C6", V("C6"))
gnd(cx, cy + 70)
dx, dy = u2["DIS"]
wire((dx, dy), (dx + 14, dy))
wire((dx + 8, dy - 6), (dx + 20, dy + 6))
wire((dx + 8, dy + 6), (dx + 20, dy - 6))
text(dx + 26, dy + 4, "NC", "start", 11, "#777")
text(1250, 880, "VT &lt; ⅓·VDD → OUT high (latched)", "start", 11, "#777")
ox, oy = u2["OUT"]
wire((ox, oy), (1270, oy))
res_h(1270, 1370, oy, "R6", V("R6"))
wire((1370, oy), (1400, oy))
netflag(1400, oy, "IN2", side="right")
text(560, 1025, "t ≈ 1.1 · (R1 + RV1) · C3 ≈ 1.1 × (22k … 222k) × 10 µF ≈ 0.24 … 2.4 s   (RV1 clockwise = longer)",
     "start", 13, "#c4120a", "bold")

els[_g0:] = ['<g transform="translate(0,%d)">' % DY] + els[_g0:] + ['</g>']
H += DY
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
       f'font-family="-apple-system, Helvetica, Arial, sans-serif">'
       f'<rect width="{W}" height="{H}" fill="white"/>' + "".join(els) + "</svg>")

# ------------------------------------------------------------------ timing diagram
def timing():
    tw, th = 980, 230
    x0, x1 = 200, 940
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {tw} {th}" width="{tw}" height="{th}" '
           f'font-family="-apple-system, Helvetica, Arial, sans-serif"><rect width="{tw}" height="{th}" fill="white"/>']
    def px(t):  # t in seconds, 0..4
        return x0 + (x1 - x0) * t / 4.0
    rows = [("IGN", [(0, 0), (0.3, 1), (3.6, 0)]),
            ("START", [(0, 0), (0.8, 1), (1.0, 0)]),
            ("Start_latched", [(0, 0), (0.8, 1), (3.6, 0)]),
            ("Delayed_Start_latched", [(0, 0), (1.8, 1), (3.6, 0)])]
    for i, (name, ev) in enumerate(rows):
        yb = 50 + i * 45
        out.append(f'<text x="20" y="{yb}" font-size="14" font-weight="bold">{name}</text>')
        pts, lvl = [], 0
        for t, v in ev:
            pts += [(px(t), yb - lvl * 22), (px(t), yb - v * 22)]
            lvl = v
        pts.append((px(4), yb - lvl * 22))
        p = " ".join(f"{a},{b}" for a, b in pts)
        out.append(f'<polyline points="{p}" stroke="#0a5bd8" stroke-width="2.5" fill="none"/>')
    y = 50 + 3 * 45 + 18
    a, b = px(0.8), px(1.8)
    out.append(f'<line x1="{a}" y1="{y}" x2="{b}" y2="{y}" stroke="#c4120a" stroke-width="1.5"/>')
    out.append(f'<line x1="{a}" y1="20" x2="{a}" y2="{y+4}" stroke="#aaa" stroke-dasharray="3,3"/>')
    out.append(f'<line x1="{b}" y1="20" x2="{b}" y2="{y+4}" stroke="#aaa" stroke-dasharray="3,3"/>')
    out.append(f'<text x="{(a+b)/2}" y="{y+16}" font-size="13" fill="#c4120a" text-anchor="middle">0.24 … 2.4 s (set by RV1)</text>')
    c = px(3.6)
    out.append(f'<text x="{c}" y="{y+16}" font-size="12" fill="#555" text-anchor="middle">ignition off → all reset</text>')
    out.append("</svg>")
    return "".join(out)


tsvg = timing()


# ------------------------------------------------------------------ signal-voltage diagram
def voltages():
    """Voltage of each key signal over one ignition cycle (levels from the design, typical drops)."""
    import math
    import re
    VBAT = 13.8                          # engine running (alternator)
    V_SW = 0.1                           # U3 (90 mOhm) at ~150 mA / Q2 + PTC at ~2.5 mA: ~0.1 V or less
    V_D = 0.7                            # US1M forward drop at a few mA
    VZ = float(re.search(r"(\d+(?:\.\d+)?)\s*V", V("Z1")).group(1))   # Z1 clamp, from KiCad value
    VDD = 5.0                            # 78L05 output
    VTH_LO, VTH_HI = VDD / 3, 2 * VDD / 3
    T_IGN, T_START, T_START_END, T_D, T_OFF, T_END = 0.3, 0.8, 1.1, 1.2, 3.6, 4.2
    tau = T_D / math.log(3)

    def vt(t):
        if t < T_START: return 0.0
        if t < T_OFF: return VDD * math.exp(-(t - T_START) / tau)
        return -0.6 * math.exp(-(t - T_OFF) / 0.05)      # D5 clamps the negative swing at power-off

    on1 = lambda t: T_START <= t < T_OFF
    on2 = lambda t: T_START + T_D <= t < T_OFF
    rows = [  # (name, note, vmax, f(t), level labels, colour, thresholds)
        ("IGN / VBAT", "switched ignition", 15, lambda t: VBAT if T_IGN <= t < T_OFF else 0.0, [VBAT], "#555", []),
        ("START", "trigger pulse from vehicle", 15, lambda t: VBAT if T_START <= t < T_START_END else 0.0, [VBAT], "#555", []),
        ("IN1 (U3 IN)", "clamped by Z1, held by Start_latched via D3/R8", 15, lambda t: VZ if on1(t) else 0.0, [VZ], "#0a5bd8", []),
        ("Start_latched", "pump wire 1 + relay (J2-1)", 15, lambda t: VBAT - V_SW if on1(t) else 0.0, [VBAT - V_SW], "#c4120a", []),
        ("VCC_T", "timer supply = Start_latched − D4", 15, lambda t: VBAT - V_SW - V_D if on1(t) else 0.0, [VBAT - V_SW - V_D], "#555", []),
        ("+5V", "78L05 output", 6, lambda t: VDD if on1(t) else 0.0, [VDD], "#555", []),
        ("VT (C3/R1/RV1)", "timing node, U2 TRIG + THRES", 6, vt, [VDD], "#0a5bd8",
         [(VTH_HI, "⅔ VDD = %.2f V" % VTH_HI), (VTH_LO, "⅓ VDD = %.2f V (trigger)" % VTH_LO)]),
        ("U2 OUT → IN2 (Q4 gate)", "555 output via R6", 6, lambda t: VDD if on2(t) else 0.0, [VDD], "#0a5bd8", []),
        ("Delayed_Start_latched", "pump control wire 2 (J2-2)", 15, lambda t: VBAT - V_SW if on2(t) else 0.0, [VBAT - V_SW], "#c4120a", []),
    ]
    W, LBL, RGT, RH, TOP = 1500, 250, 150, 74, 40
    H = TOP + RH * len(rows) + 60
    x0, x1 = LBL, W - RGT
    px = lambda t: x0 + (x1 - x0) * t / T_END
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
           f'font-family="-apple-system, Helvetica, Arial, sans-serif"><rect width="{W}" height="{H}" fill="white"/>']
    # event markers
    for t, lab in ((T_IGN, "IGN on"), (T_START, "START"), (T_START + T_D, "delay ends"), (T_OFF, "IGN off")):
        out.append(f'<line x1="{px(t):.1f}" y1="{TOP - 14}" x2="{px(t):.1f}" y2="{TOP + RH * len(rows)}" stroke="#bbb" stroke-dasharray="4,4"/>')
        out.append(f'<text x="{px(t):.1f}" y="{TOP - 20}" font-size="12" fill="#777" text-anchor="middle">{lab}</text>')
    for i, (name, note, vmax, f, levels, col, ths) in enumerate(rows):
        yb = TOP + RH * (i + 1) - 14            # 0 V baseline of this row
        sc = (RH - 26) / vmax                   # px per volt
        y = lambda v: yb - v * sc
        out.append(f'<line x1="{x0}" y1="{yb}" x2="{x1}" y2="{yb}" stroke="#e1e1e6"/>')
        out.append(f'<text x="16" y="{yb - 22}" font-size="14" font-weight="bold" fill="#1d1d1f">{name}</text>')
        out.append(f'<text x="16" y="{yb - 6}" font-size="11" fill="#777">{note}</text>')
        out.append(f'<text x="{x0 - 8}" y="{yb + 4}" font-size="10" fill="#999" text-anchor="end">0 V</text>')
        for v, lab in ths:
            out.append(f'<line x1="{x0}" y1="{y(v):.1f}" x2="{x1}" y2="{y(v):.1f}" stroke="#e8a33d" stroke-dasharray="5,4"/>')
            out.append(f'<text x="{x1 + 6}" y="{y(v) + 4:.1f}" font-size="10" fill="#c27a14">{lab}</text>')
        n = 900
        pts = []
        for k in range(n + 1):
            t = T_END * k / n
            pts.append(f"{px(t):.1f},{y(f(t)):.1f}")
        out.append(f'<polyline points="{" ".join(pts)}" stroke="{col}" stroke-width="2.4" fill="none"/>')
        for v in levels:
            out.append(f'<text x="{x1 + 6}" y="{y(v) + 4:.1f}" font-size="12" font-weight="bold" fill="{col}">{v:.1f} V</text>')
    # delay annotation on the VT row
    iv = [r[0] for r in rows].index("VT (C3/R1/RV1)")
    ya = TOP + RH * (iv + 1) - 4
    a, b = px(T_START), px(T_START + T_D)
    out.append(f'<line x1="{a:.1f}" y1="{ya}" x2="{b:.1f}" y2="{ya}" stroke="#c4120a" stroke-width="1.5"/>')
    out.append(f'<text x="{(a + b) / 2:.1f}" y="{ya + 14}" font-size="12" fill="#c4120a" text-anchor="middle">'
               f't_d = 1.1·(R1+RV1)·C3 ≈ 0.24 … 2.4 s (set by RV1)</text>')
    out.append(f'<text x="{W / 2}" y="{H - 14}" font-size="12" fill="#777" text-anchor="middle">Not to scale in time. '
               f'VBAT {VBAT} V (engine running); drops: U3 / Q2 + PTC ≲ {V_SW} V, D4 ≈ {V_D} V; Z1 = {VZ:g} V; VDD = {VDD:g} V. '
               f'At power-off D5 limits VT to ≈ −0.6 V.</text>')
    out.append("</svg>")
    return "".join(out)


vsvg = voltages()

NOTES = {
    "U3": "Start_latched switch (pump + relay, up to ~1 A): current limit, thermal shutdown, inductive clamp",
    "R11": "IS (current-sense) pin load",
    "Q2": "Delayed_Start_latched high-side P-FET (30 V, 4 A, Vgs ±12 V, SOT-23 1=G 2=S 3=D)",
    "Q4": "Gate driver for Q2 (from the 555 output)",
    "R16": "Gate divider R16/R18 (47k/68k): Vgs ≈ −0.41·VBAT, within Q2's ±12 V up to ~29 V (= its 30 V drain rating)",
    "F3": "Resettable: trips on a shorted Delayed_Start_latched wire",
    "R19": "IN2 pull-down: keeps Q4 off at power-up/down",
    "R20": "Bleed: empties +5V and C3 at power-off (quick restart: correct 555 reset, delay within ~10 %)",
    "U2": "CMOS 555 delay-on timer; internal latch, so the output switches once (no chatter)",
    "C6": "CONT pin decoupling",
    "D2": "D2/D3 latch diode-OR · D4 timer supply · D6 Start_latched freewheel (relay)",
    "C4": "C4: VBAT decoupling · C7: START-line filter with R8 (~1 ms)",
    "RV1": "Sealed SMD trimmer; sets the delay",
    "C1": "C1 = timer supply bulk; C3 = timing capacitor",
    "F1": "Resettable input fuse, holds 1.1 A (Start_latched up to ~1 A incl. relay)",
    "TVS1": "Unidirectional, cathode to VBAT",
    "Z1": "Clamps IN1 to logic level",
    "D5": "Clamps VT to GND at power-off and resets C3",
}
groups = {}
BOM_REFS = sorted(r for r, c in KCOMPS.items() if c["in_bom"])
for ref in BOM_REFS:
    c = KCOMPS[ref]
    lcsc = c["fields"].get("LCSC Part", "")
    if not lcsc.startswith("C"):
        _sys.exit("NOT generating the HTML: %s has no LCSC Part number in the KiCad schematic" % ref)
    g = groups.setdefault(lcsc, dict(refs=[], vals=[], mpn=c["fields"].get("MPN", ""),
                                     fp=c["footprint"].split(":")[-1]))
    g["refs"].append(ref)
    if c["value"] not in g["vals"]:
        g["vals"].append(c["value"])

# every BOM part must appear in the hand-drawn schematic (U2A/U2B... count as U2)
_drawn = {r[:-1] if r[-1] in "ABCD" and r[:-1] in KCOMPS else r for r in DRAWN if r}
_missing = sorted(set(BOM_REFS) - _drawn)
_unknown = sorted(_drawn - set(KCOMPS))
if _missing or _unknown:
    _sys.exit("NOT generating the HTML: the drawing is out of date. Not drawn: %s. Drawn but not in KiCad: %s"
              % (_missing or "-", _unknown or "-"))


def _refkey(r):
    import re
    m = re.match(r"([A-Z]+)(\d+)", r)
    return (m.group(1), int(m.group(2))) if m else (r, 0)


rows = ""
for lcsc, g in sorted(groups.items(), key=lambda kv: _refkey(sorted(kv[1]["refs"], key=_refkey)[0])):
    refs = sorted(g["refs"], key=_refkey)
    note = next((NOTES[r] for r in refs if r in NOTES), "")
    rows += (f"<tr><td><b>{', '.join(refs)}</b></td><td>{len(refs)}</td><td>{' / '.join(g['vals'])}</td><td>{g['mpn']}</td>"
             f"<td><code>{lcsc}</code></td><td class='fp'>{g['fp']}</td><td>{note}</td></tr>")
n_bom = sum(len(g["refs"]) for g in groups.values())

html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Power-Steering Pump Sequencer – Schematic</title>
<style>
 body {{ font-family:-apple-system,Helvetica,Arial,sans-serif; background:#f2f2f5; margin:0; padding:28px; color:#1d1d1f; }}
 .card {{ background:#fff; border-radius:16px; padding:22px 26px; margin:0 auto 22px; max-width:1600px;
          box-shadow:0 1px 3px rgba(0,0,0,.08); }}
 h1 {{ margin:0 0 4px; font-size:26px; }} h2 {{ font-size:18px; margin:0 0 12px; }}
 .sub {{ color:#6e6e73; margin:0 0 4px; }}
 svg {{ max-width:100%; height:auto; }}
 table {{ border-collapse:collapse; width:100%; font-size:14px; }}
 td,th {{ border-bottom:1px solid #e5e5ea; padding:7px 10px; text-align:left; vertical-align:top; }}
 th {{ color:#6e6e73; font-weight:600; }}
 ul {{ margin:6px 0; padding-left:20px; }} li {{ margin:4px 0; }}
 .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:22px; max-width:1600px; margin:0 auto; }}
 .grid .card {{ margin:0; }}
 .note {{ color:#6e6e73; font-size:13px; }}
 td.fp {{ font-size:12px; color:#555; }} code {{ font-size:12px; }}
</style></head><body>
<div class="card">
 <h1>Power-Steering Pump Sequencer</h1>
 <p class="sub">A START pulse latches Start_latched (pump wire 1 + a small relay, up to ~1 A) to battery voltage through a BTS5090 smart switch; Delayed_Start_latched (pump wire 2, ~2.5 mA) uses a small P-MOSFET and follows after a delay set by RV1
 (about 0.22–2.2 s). Both drop out when the ignition is switched off.</p>
 <p class="note">Generated from the KiCad schematic (values, LCSC numbers and BOM read from its netlist). Blue labels are net names: pins with the same label are connected.
 The KiCad schematic (<code>kicad/ps_pump_sequencer_schematic.pdf</code>) is the authoritative drawing.</p>
 {svg}
</div>
<div class="grid">
 <div class="card"><h2>Timing</h2>{tsvg}
  <ul>
   <li><b>Latch:</b> START drives IN1 (U3's IN pin) high via D2/R8, so U3 switches Start_latched to VBAT. Start_latched feeds back through D3 into the same R8 (D2/D3 form a diode-OR), so it stays on after the pulse ends. Z1 clamps IN1 to 5 V. C7 (100 nF) with R8 forms a ~1 ms filter, so short spikes on the START wire can't latch the pump on, and it holds IN1 low at power-up.</li>
   <li><b>Delay:</b> Start_latched powers the timer. At switch-on C3 is empty, so VT starts at 5 V (above ⅔ VDD → U2 latch reset, OUT low). VT then decays through R1 + RV1; when it falls below ⅓ VDD the latch sets and OUT goes high → t ≈ 1.1·(R1 + RV1)·C3 ≈ 0.24–2.4 s. Turning RV1 clockwise lengthens it. The latch means the output switches exactly once — no chatter.</li>
   <li><b>Relay on Start_latched:</b> when U3 switches off, the relay coil would drive Start_latched negative; D6 (freewheel diode, cathode to Start_latched) clamps it to about −0.7 V, so the spike never reaches the pump's control wire 1. The relay just releases a few ms later.</li>
   <li><b>Delayed_Start_latched:</b> U2's push-pull output (0/5 V) drives Q4's gate via R6; Q4 pulls Q2's gate down and Q2 switches Delayed_Start_latched to VBAT. The timer is powered from Start_latched, so Delayed_Start_latched can never be on without Start_latched.</li>
   <li><b>Reset:</b> ignition off → VBAT gone → Start_latched off → latch releases; R20 (10 k bleed) pulls the 5 V rail down within ~0.1–0.3 s, and C3 discharges with it through D5 (which also keeps U2's input from going below ground). A quick restart therefore still starts with U2 reset and a near-correct delay.</li>
   <li><b>Fault behaviour:</b> a short on Start_latched makes U3 limit the current and shut down on over-temperature; Start_latched drops, the latch releases and the pump stays off until the next START — fail-safe. A short on Delayed_Start_latched trips F3 (resets once the short is gone).</li>
  </ul></div>
 </div>
<div class="card"><h2>Signal voltages</h2>
 <p class="sub">What each signal does, in volts, over one ignition cycle — and how the inputs drive the two outputs.</p>
 {vsvg}
 <ul>
  <li><b>START → Start_latched:</b> the 12–14 V START pulse reaches IN1 through D2/R8; Z1 clamps IN1 to a safe {V("Z1").split(" ")[-1]} logic level. Start_latched switches to ≈ VBAT and, through D3/R8, keeps IN1 high after START ends (D2/D3 diode-OR into R8).</li>
  <li><b>Start_latched → timer:</b> Start_latched feeds VCC_T (one diode drop lower) and the 78L05 makes +5V. VT jumps to 5 V with the rail (C3 empty) and decays; crossing ⅓ VDD sets U2's latch.</li>
  <li><b>Timer → Delayed_Start_latched:</b> U2's output goes to 5 V, turns on Q4 (IN2) and through Q2 switches Delayed_Start_latched to ≈ VBAT — t_d after Start_latched.</li>
  <li><b>IGN off:</b> every signal returns to 0 V together; VT briefly swings negative until D5 clamps it.</li>
 </ul>
</div>
<div class="card"><h2>Bill of materials  ({n_bom} parts, all with JLCPCB / LCSC numbers)</h2>
  <table><tr><th>Refs</th><th>Qty</th><th>Value</th><th>Manufacturer part</th><th>LCSC</th><th>Footprint</th><th>Notes</th></tr>{rows}</table>
  <p class="note">LCSC numbers from the JLCPCB parts database snapshot of June 2025 — re-check stock before ordering.
  Set the delay on the car by measuring Start_latched→Delayed_Start_latched (C3 tolerance, X5R temperature and DC-bias shift it by roughly 10–20 %; above ~85 °C the delay gets shorter).
  Cycling the ignition in under ~0.5 s may shorten the next delay slightly. The board is a 19 mm-wide strip meant to be sealed in heat-shrink tubing (no mounting holes).</p></div>
</body></html>"""

with open(os.path.join(OUT_DIR, "ps_pump_sequencer.html"), "w") as f:
    f.write(html)
with open(os.path.join(OUT_DIR, "ps_pump_sequencer_schematic.svg"), "w") as f:
    f.write(svg)
print("written to", OUT_DIR)
