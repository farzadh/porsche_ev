#!/usr/bin/env python3
"""Build everything for the PS-pump sequencer so the KiCad project and the HTML always match.

  python3 build.py           regenerate: KiCad schematic -> PCB -> checks -> HTML + PDF
  python3 build.py --check   change nothing; report whether KiCad, PCB and HTML are in sync
  python3 build.py --force   also overwrite a schematic that was edited in the KiCad GUI
  python3 build.py --regen-pcb   also regenerate a PCB that was edited in the KiCad GUI
                                 (only after its edits were carried into kicad_gen/gen_pcb.py)

Safety rules:
  * refuses to run while KiCad has the project open (lock files present);
  * never overwrites a schematic edited in KiCad (port the change to kicad_gen/circuit.py, or --force);
  * never overwrites a PCB edited in KiCad (e.g. routed) - it only checks it against the schematic;
    push schematic changes into it with KiCad's "Update PCB from Schematic" (F8).
"""
import filecmp
import glob
import hashlib
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(ROOT, "kicad_gen")
KDIR = os.path.join(ROOT, "kicad")
sys.path.insert(0, GEN)
import circuit  # noqa: E402
import kicad_netlist  # noqa: E402
from sexp import parse, find, find1  # noqa: E402

KICAD_PY = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3"
SCH = os.path.join(KDIR, circuit.PROJECT + ".kicad_sch")
PCB = os.path.join(KDIR, circuit.PROJECT + ".kicad_pcb")
PDF = os.path.join(KDIR, circuit.PROJECT + "_schematic.pdf")
STAMP = os.path.join(KDIR, ".generated_hashes.json")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest() if os.path.exists(path) else None


def stamps():
    return json.load(open(STAMP)) if os.path.exists(STAMP) else {}


def save_stamps(st):
    with open(STAMP, "w") as f:
        json.dump(st, f, indent=2)


def edited_in_gui(path):
    """True if the file exists and differs from what the generator last wrote."""
    st = stamps().get(os.path.basename(path))
    return st is not None and sha(path) != st


def run(cmd, env=None):
    print("  $", " ".join(os.path.basename(c) if i == 0 else c for i, c in enumerate(cmd)))
    r = subprocess.run(cmd, cwd=GEN, env=env, capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    if out:
        print("    " + out.replace("\n", "\n    "))
    if r.returncode != 0:
        sys.exit("build stopped: %s failed" % os.path.basename(cmd[1] if len(cmd) > 1 else cmd[0]))


def pcb_vs_schematic(pins):
    """Differences between PCB pad nets and the KiCad schematic netlist."""
    if not os.path.exists(PCB):
        return ["PCB file missing"]
    pcb = parse(open(PCB).read())
    issues, seen = [], set()
    for fp in find(pcb, "footprint"):
        refs = [t[2] for t in find(fp, "fp_text") if t[1] == "reference"]
        ref = refs[0] if refs else {p[1]: p[2] for p in find(fp, "property")}.get("Reference")
        seen.add(ref)
        for pad in find(fp, "pad"):
            want = pins.get((ref, pad[1]))
            net = find1(pad, "net")
            got = net[2].lstrip("/") if net else None  # KiCad prefixes root-sheet nets with "/" on F8
            if want and not want.startswith("unconnected") and got != want:
                issues.append("%s pad %s: PCB net %r, schematic net %r" % (ref, pad[1], got, want))
    for ref in sorted({r for r, _ in pins} - seen):
        issues.append("%s is in the schematic but not on the PCB" % ref)
    return issues


def check_only():
    ok = True
    comps, pins = kicad_netlist.load()
    d = kicad_netlist.diff_against_circuit(comps, pins)
    print("KiCad schematic vs kicad_gen/circuit.py:", "in sync" if not d else "DIFFERENT")
    for x in d:
        print("   -", x)
    ok &= not d
    p = pcb_vs_schematic(pins)
    print("PCB vs KiCad schematic:", "in sync" if not p else "DIFFERENT (use Update PCB from Schematic)")
    for x in p:
        print("   -", x)
    ok &= not p
    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ, PS_DOC_OUT=td)
        r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "gen_schematic.py")], env=env,
                           capture_output=True, text=True)
        if r.returncode != 0:
            print("HTML: cannot be generated:", (r.stdout + r.stderr).strip())
            ok = False
        else:
            same = all(os.path.exists(os.path.join(ROOT, f)) and filecmp.cmp(os.path.join(td, f), os.path.join(ROOT, f), False)
                       for f in ("ps_pump_sequencer.html", "ps_pump_sequencer_schematic.svg"))
            print("HTML vs KiCad schematic:", "up to date" if same else "OUT OF DATE (run python3 build.py)")
            ok &= same
    sys.exit(0 if ok else 1)


def build(force, regen_pcb=False):
    locks = glob.glob(os.path.join(KDIR, "~*.lck"))
    if locks:
        sys.exit("KiCad has the project open (%s). Save your work in KiCad, close it, and run again."
                 % ", ".join(os.path.basename(x) for x in locks))
    if edited_in_gui(SCH) and not force:
        sys.exit("The schematic was edited in KiCad since it was generated. Port the change to "
                 "kicad_gen/circuit.py (and the HTML drawing), or run with --force to discard the KiCad edit.")
    pcb_owned_by_gui = edited_in_gui(PCB) and not regen_pcb

    print("1. KiCad schematic + project")
    run([sys.executable, "-I", os.path.join(GEN, "gen_sch.py")])
    st = stamps()
    st[os.path.basename(SCH)] = sha(SCH)
    save_stamps(st)  # record immediately, so a later failure can't make our own output look like a GUI edit

    print("2. PCB")
    if pcb_owned_by_gui:
        print("    skipped: the PCB was edited in KiCad (e.g. routed) and is not overwritten.")
    else:
        run([KICAD_PY, "-I", "-u", os.path.join(GEN, "gen_pcb.py")])
        st[os.path.basename(PCB)] = sha(PCB)
        save_stamps(st)

    print("3. Checks")
    comps, pins = kicad_netlist.load()
    d = kicad_netlist.diff_against_circuit(comps, pins)
    if d:
        sys.exit("    schematic does not match circuit.py:\n      - " + "\n      - ".join(d))
    print("    schematic matches circuit.py (%d parts, %d pins)" % (len(comps), len(pins)))
    p = pcb_vs_schematic(pins)
    if p:
        print("    PCB differs from the schematic - run Update PCB from Schematic (F8) in KiCad:")
        for x in p:
            print("      -", x)
    else:
        print("    PCB pads match the schematic")

    print("4. HTML (from the KiCad netlist) + schematic PDF")
    run([sys.executable, "-I", os.path.join(ROOT, "gen_schematic.py")])
    run([kicad_netlist.KICAD_CLI, "sch", "export", "pdf", "-o", PDF, SCH])

    save_stamps(st)
    print("done: KiCad schematic, PCB%s, HTML and PDF are in sync." % (" (GUI-owned)" if pcb_owned_by_gui else ""))


if __name__ == "__main__":
    if "--check" in sys.argv:
        check_only()
    build("--force" in sys.argv, "--regen-pcb" in sys.argv)
