#!/usr/bin/env python3
"""Generate the KiCad 7 schematic (.kicad_sch) and project (.kicad_pro) from circuit.py."""
import copy
import math
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import Q, parse, dump, find, find1  # noqa: E402
import circuit  # noqa: E402

LIBDIR = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/"
OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/kicad"
uid = circuit.uid


ROOT = uid("root")
_libs = {}


def load_lib_symbol(lib_id):
    lib, name = lib_id.split(":")
    if lib not in _libs:
        _libs[lib] = parse(open(LIBDIR + lib + ".kicad_sym").read())
    syms = {s[1]: s for s in find(_libs[lib], "symbol")}
    s = copy.deepcopy(syms[name])
    ext = find1(s, "extends")
    if ext:  # flatten derived symbol: parent's body + child's properties
        parent = copy.deepcopy(syms[ext[1]])
        child_props = {p[1]: p for p in find(s, "property")}
        flat = [parent[0], Q(name)]
        for e in parent[2:]:
            if isinstance(e, list) and e[0] == "property" and e[1] in child_props:
                flat.append(child_props.pop(e[1]))
            elif isinstance(e, list) and e[0] == "symbol":
                e[1] = Q(e[1].replace(ext[1], name, 1))
                flat.append(e)
            else:
                flat.append(e)
        # child-only properties go before the sub-symbols
        idx = next(i for i, e in enumerate(flat) if isinstance(e, list) and e[0] == "symbol")
        for p in child_props.values():
            flat.insert(idx, p)
        s = flat
    s[1] = Q(lib_id)
    return s


def lib_pins(sym, unit):
    """Return [(number, name, type, (x, y), angle)] for the given unit (plus common unit 0)."""
    name = sym[1].split(":")[1]
    res = []
    for sub in find(sym, "symbol"):
        parts = sub[1][len(name) + 1:].split("_")
        u = int(parts[0])
        if u not in (0, unit):
            continue
        for p in find(sub, "pin"):
            at = find1(p, "at")
            res.append((find1(p, "number")[1], find1(p, "name")[1], p[1],
                        (float(at[1]), float(at[2])), float(at[3])))
    return res


def eff(size=1.27, justify=None, hide=False):
    e = ["effects", ["font", ["size", size, size]]]
    if justify:
        e.append(["justify"] + justify.split())
    if hide:
        e.append("hide")
    return e


def fmt(v):
    v = round(v, 4)
    return str(int(v)) if v == int(v) else str(v)


items = []
lib_symbols = {}
X0, Y0, DX, DY = 38.1, 50.8, 40.64, 45.72


def place(p):
    lib_id = p["lib"]
    if lib_id not in lib_symbols:
        lib_symbols[lib_id] = load_lib_symbol(lib_id)
    sym = lib_symbols[lib_id]
    col, row = p["cell"]
    sx, sy = X0 + col * DX, Y0 + row * DY
    ref, unit = p["ref"], p["unit"]
    pins = lib_pins(sym, unit)
    is_power = lib_id.startswith("power:")
    is_2pin_vertical = lib_id in ("Device:R", "Device:C", "Device:Fuse")

    if is_2pin_vertical:
        rpos, vpos, just = (sx + 2.54, sy - 1.27), (sx + 2.54, sy + 1.27), "left"
    elif lib_id.startswith("Device:D"):
        rpos, vpos, just = (sx, sy - 3.81), (sx, sy + 3.81), None
    elif is_power:
        rpos, vpos, just = (sx, sy + 5.08), (sx, sy - 6.35), None
    elif lib_id.startswith("Connector:"):
        rpos, vpos, just = (sx - 2.54, sy - 6.35), (sx - 2.54, sy + 7.62), None
    elif lib_id.startswith("Mechanical:"):
        rpos, vpos, just = (sx + 3.81, sy - 1.27), (sx + 3.81, sy + 1.27), "left"
    else:
        rpos, vpos, just = (sx + 1.27, sy - 13.97), (sx + 1.27, sy + 13.97), "left"

    props = [
        ["property", Q("Reference"), Q(ref), ["at", fmt(rpos[0]), fmt(rpos[1]), 0], eff(1.27, just, hide=is_power)],
        ["property", Q("Value"), Q(p["val"]), ["at", fmt(vpos[0]), fmt(vpos[1]), 0], eff(1.27, just)],
        ["property", Q("Footprint"), Q(p["fp"]), ["at", fmt(sx), fmt(sy), 0], eff(1.27, None, True)],
        ["property", Q("Datasheet"), Q("~"), ["at", fmt(sx), fmt(sy), 0], eff(1.27, None, True)],
    ]
    if ref in circuit.LCSC:
        lcsc, mpn = circuit.LCSC[ref]
        props.append(["property", Q("LCSC Part"), Q(lcsc), ["at", fmt(sx), fmt(sy), 0], eff(1.27, None, True)])
        props.append(["property", Q("MPN"), Q(mpn), ["at", fmt(sx), fmt(sy), 0], eff(1.27, None, True)])
    elif circuit.in_bom(ref):
        raise SystemExit(f"{ref}: missing LCSC part number")
    node = ["symbol", ["lib_id", Q(lib_id)], ["at", fmt(sx), fmt(sy), 0], ["unit", unit],
            ["in_bom", "yes" if circuit.in_bom(ref) else "no"], ["on_board", "no" if is_power else "yes"],
            ["dnp", "no"], ["fields_autoplaced"], ["uuid", Q(uid(ref, unit))]] + props
    node += [["pin", Q(num), ["uuid", Q(uid(ref, unit, "pin", num))]] for num, *_ in pins]
    node.append(["instances", ["project", Q(circuit.PROJECT),
                 ["path", Q("/" + ROOT), ["reference", Q(ref)], ["unit", unit]]]])
    items.append(node)

    done = set()
    for num, name, ptype, (px, py), ang in pins:
        ax, ay = sx + px, sy - py  # lib Y-up -> sheet Y-down
        key = (round(ax, 3), round(ay, 3))
        if num in p["nc"]:
            if ptype != "no_connect":
                items.append(["no_connect", ["at", fmt(ax), fmt(ay)], ["uuid", Q(uid(ref, unit, "nc", num))]])
            continue
        if num not in p["nets"]:
            if ptype == "no_connect":
                continue
            raise SystemExit(f"{ref} unit {unit}: pin {num} ({name}) has no net")
        if key in done:
            continue
        done.add(key)
        net = p["nets"][num]
        # outward direction = opposite of the pin's (lib) direction; convert to sheet coords
        dx, dy = -math.cos(math.radians(ang)), math.sin(math.radians(ang))
        stub = 2.54
        ex, ey = ax + dx * stub, ay + dy * stub
        items.append(["wire", ["pts", ["xy", fmt(ax), fmt(ay)], ["xy", fmt(ex), fmt(ey)]],
                      ["stroke", ["width", 0], ["type", "default"]], ["uuid", Q(uid(ref, unit, "w", num))]])
        if abs(dx) > 0.5:
            la, lj = (0, "left bottom") if dx > 0 else (180, "right bottom")
        else:
            la, lj = (90, "left bottom") if dy < 0 else (270, "right bottom")
        items.append(["label", Q(net), ["at", fmt(ex), fmt(ey), la], ["fields_autoplaced"],
                      eff(1.27, lj), ["uuid", Q(uid(ref, unit, "l", num))]])


for part in circuit.PARTS:
    place(part)

for r, title in enumerate(circuit.ROW_TITLES):
    items.append(["text", Q(title), ["at", fmt(X0 - 12.7), fmt(Y0 + r * DY - 22.86), 0],
                  ["effects", ["font", ["size", 2, 2], "bold"], ["justify", "left", "bottom"]],
                  ["uuid", Q(uid("title", r))]])
notes = ("Notes: Start_latched drives the pump wire (~2.5 mA) plus a small relay (~150 mA), designed for up to ~1 A: U3 BTS5090 "
         "limits short-circuit current, shuts down when hot; D6 = relay freewheel diode.\\n"
         "Delayed_Start_latched drives only the pump wire: Q2 AO3401A P-FET (SOT-23 1=G 2=S 3=D), R16/R18 47k/68k give Vgs = -0.41 VBAT, F3 PTC trips "
         "on a shorted wire. F1 PTC holds 1.1 A. TVS1 = SMBJ24A unidirectional (cathode to VBAT).")
items.append(["text", Q(notes.replace("\\n", "\n")), ["at", fmt(X0 - 12.7), fmt(Y0 + 5 * DY - 22.86), 0],
              ["effects", ["font", ["size", 1.5, 1.5]], ["justify", "left", "bottom"]], ["uuid", Q(uid("notes"))]])

sch = ["kicad_sch", ["version", "20230121"], ["generator", "eeschema"], ["uuid", Q(ROOT)],
       ["paper", Q("A3")],
       ["title_block", ["title", Q("Power-steering pump sequencer")], ["date", Q("2026-12-02")],
        ["rev", Q("1")], ["comment", 1, Q("START -> Start_latched; Delayed_Start_latched after 0.24-2.4 s; IGN off resets")]],
       ["lib_symbols"] + list(lib_symbols.values())] + items + [
       ["sheet_instances", ["path", Q("/"), ["page", Q("1")]]]]

os.makedirs(OUT, exist_ok=True)
with open(f"{OUT}/{circuit.PROJECT}.kicad_sch", "w") as f:
    f.write(dump(sch) + "\n")

with open(f"{OUT}/fp-lib-table", "w") as f:
    f.write("(fp_lib_table\n  (version 7)\n")
    for nick, rel in circuit.LOCAL_FP_LIBS.items():
        # easyeda2kicad writes absolute 3D-model paths; make them project-relative
        libdir = f"{OUT}/{rel}"
        for fn in os.listdir(libdir):
            if fn.endswith(".kicad_mod"):
                txt = open(f"{libdir}/{fn}").read()
                fixed = txt.replace(f'(model "{OUT}/', '(model "${KIPRJMOD}/')
                if fixed != txt:
                    open(f"{libdir}/{fn}", "w").write(fixed)
                    print("made 3D model path project-relative:", fn)
        f.write(f'  (lib (name "{nick}")(type "KiCad")(uri "${{KIPRJMOD}}/{rel}")(options "")'
                f'(descr "LCSC parts downloaded with easyeda2kicad"))\n')
    f.write(")\n")
circuit.merge_netclasses(f"{OUT}/{circuit.PROJECT}.kicad_pro")
print("wrote", OUT)
