"""Read the design as KiCad sees it: export the netlist of the .kicad_sch with kicad-cli and parse it.

Used by gen_schematic.py (HTML) and build.py so that documents are produced from the real KiCad
schematic, not from a copy of the design.
"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, find, find1  # noqa: E402
import circuit  # noqa: E402

KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
KICAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kicad")
SCH = os.path.join(KICAD_DIR, circuit.PROJECT + ".kicad_sch")


def load(sch=SCH):
    """Return (comps, pins): comps[ref] = dict(value, footprint, fields, in_bom); pins[(ref, pin)] = net."""
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "design.net")
        r = subprocess.run([KICAD_CLI, "sch", "export", "netlist", "-o", out, sch],
                           capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(out):
            raise SystemExit("kicad-cli could not export the netlist of %s:\n%s%s" % (sch, r.stdout, r.stderr))
        n = parse(open(out).read())
    comps = {}
    for c in find(find1(n, "components"), "comp"):
        ref = find1(c, "ref")[1]
        flds = find1(c, "fields")
        fields = {f[1][1]: (f[2] if len(f) > 2 else "") for f in find(flds, "field")} if flds else {}
        props = {find1(p, "name")[1] for p in find(c, "property")}
        comps[ref] = dict(value=find1(c, "value")[1],
                          footprint=find1(c, "footprint")[1] if find1(c, "footprint") else "",
                          fields=fields, in_bom="exclude_from_bom" not in props)
    pins = {}
    for net in find(find1(n, "nets"), "net"):
        name = find1(net, "name")[1].lstrip("/")
        for node in find(net, "node"):
            pins[(find1(node, "ref")[1], find1(node, "pin")[1])] = name
    return comps, pins


def diff_against_circuit(comps, pins):
    """List the differences between the KiCad schematic and circuit.py (empty list = in sync)."""
    issues = []
    want_refs = {p["ref"] for p in circuit.PARTS if not p["ref"].startswith("#")}
    for r in sorted(want_refs - set(comps)):
        issues.append("part %s is in circuit.py but not in the KiCad schematic" % r)
    for r in sorted(set(comps) - want_refs):
        issues.append("part %s is in the KiCad schematic but not in circuit.py" % r)
    want_val = {}
    for p in circuit.PARTS:
        want_val.setdefault(p["ref"], p["val"])
    for r in sorted(want_refs & set(comps)):
        if comps[r]["value"] != want_val[r]:
            issues.append("%s value: KiCad %r, circuit.py %r" % (r, comps[r]["value"], want_val[r]))
        fp = circuit.footprint_parts().get(r, {}).get("fp")
        if fp and comps[r]["footprint"] != fp:
            issues.append("%s footprint: KiCad %r, circuit.py %r" % (r, comps[r]["footprint"], fp))
        lcsc = circuit.LCSC.get(r, ("",))[0]
        if comps[r]["fields"].get("LCSC Part", "") != lcsc:
            issues.append("%s LCSC: KiCad %r, circuit.py %r" % (r, comps[r]["fields"].get("LCSC Part"), lcsc))
    want_pins = {(p["ref"], pin): net for p in circuit.PARTS for pin, net in p["nets"].items()
                 if not p["ref"].startswith("#")}
    for k in sorted(set(want_pins) | {k for k, v in pins.items() if not v.startswith("unconnected")}):
        a, b = pins.get(k), want_pins.get(k)
        if a != b and not (b is None and a and a.startswith("unconnected")):
            issues.append("%s pin %s: KiCad net %r, circuit.py net %r" % (k[0], k[1], a, b))
    return issues
