"""Single source of truth for the PS-pump sequencer netlist.

Used by gen_sch.py (system python) and gen_pcb.py (KiCad's bundled python 3.9),
so keep this file free of python >= 3.10 syntax.
"""

PROJECT = "ps_pump_sequencer"

FP_R = "Resistor_SMD:R_0805_2012Metric_Pad1.20x1.40mm_HandSolder"
FP_C0805 = "Capacitor_SMD:C_0805_2012Metric_Pad1.18x1.45mm_HandSolder"
FP_C1206 = "Capacitor_SMD:C_1206_3216Metric_Pad1.33x1.80mm_HandSolder"
FP_SMA = "Diode_SMD:D_SMA"
FP_SOD123FL = "ps_pump_lcsc:SOD-123F_L2.8-W1.8-LS3.7-RD"  # JLC footprint for C64898 (SM4007PL), pad 1 = cathode
FP_SMB = "Diode_SMD:D_SMB"
FP_SOD123 = "Diode_SMD:D_SOD-123"
FP_SOIC8 = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"
FP_SOT89 = "ps_pump_lcsc:SOT-89-3_L4.5-W2.5-P1.50-LS4.2-BR"  # JLC footprint for C71136 (UTC 78L05G-AB3-R): 1 OUT, 2 GND/tab, 3 IN
FP_DSO8 = "ps_pump_lcsc:PG-DSO-8_L4.9-W3.9-P1.27-LS6.0-BL-EP"  # JLC footprint for C534811 (BTS5090-1EJA)
FP_TB3 = "ps_pump_lcsc:CONN-TH_436500303"  # Molex Micro-Fit 3.0 43650-0303 (1x3, 3.0 mm, right angle, 2 solder pegs), via easyeda2kicad
# project-local footprint libraries: nickname -> path relative to the kicad/ project dir
LOCAL_FP_LIBS = {"ps_pump_lcsc": "lib/ps_pump_lcsc.pretty"}
FP_FUSE = "ps_pump_lcsc:F1206"  # JLC 1206 fuse footprint (also used for the 1206 PTCs)
FP_SOT23 = "Package_TO_SOT_SMD:SOT-23"  # Q2/Q4: pin 1 = G, 2 = S, 3 = D
FP_FUSE2920 = "ps_pump_lcsc:FUSE-SMD_L7.4-W5.1"  # JLC footprint + 3D model for C3020148 (F1, 1.1 A hold, 60 V PTC)
FP_HOLE = "MountingHole:MountingHole_3.2mm_M3"
FP_555 = "ps_pump_lcsc:SOIC-8_L4.9-W3.9-P1.27-LS6.0-BL"  # JLC footprint for C130208 (TLC555QDRQ1)
FP_TRIM = "ps_pump_lcsc:RES-ADJ-SMD_3P-L4.5-W4.5-P2.30-BL-FS"  # JLC footprint for C124643 (Bourns 3314J)


def C(ref, lib, val, fp, cell, nets, unit=1, nc=(), sect=""):
    return dict(ref=ref, lib=lib, val=val, fp=fp, cell=cell, nets=nets, unit=unit, nc=list(nc), sect=sect)


# cell = (column, row) on the schematic grid
PARTS = [
    # ---------------- power input / connectors
    C("J1", "Connector_Generic:Conn_01x03", "IN: IGN / START / GND", FP_TB3, (0, 0),
      {"1": "IGN_IN", "2": "START", "3": "GND"}),
    C("F1", "Device:Polyfuse", "PTC 1.1A 60V", FP_FUSE2920, (1, 0), {"1": "IGN_IN", "2": "VBAT"}),
    C("TVS1", "Device:D_Zener", "SMBJ24A", FP_SMB, (2, 0), {"1": "VBAT", "2": "GND"}),
    C("C4", "Device:C", "100nF 50V", FP_C0805, (3, 0), {"1": "VBAT", "2": "GND"}),
    C("F3", "Device:Polyfuse", "PTC 50mA 60V", FP_FUSE, (4, 0), {"1": "SW2", "2": "Delayed_Start_latched"}),
    C("J2", "Connector_Generic:Conn_01x03", "OUT: Start_latched / Delayed_Start_latched / GND", FP_TB3, (5, 0),
      {"1": "Start_latched", "2": "Delayed_Start_latched", "3": "GND"}),
    C("#FLG01", "power:PWR_FLAG", "PWR_FLAG", "", (6, 0), {"1": "VBAT"}),
    C("#FLG02", "power:PWR_FLAG", "PWR_FLAG", "", (7, 0), {"1": "GND"}),
    C("#FLG03", "power:PWR_FLAG", "PWR_FLAG", "", (8, 0), {"1": "VCC_T"}),

    # ---------------- output switches
    # Start_latched (pump wire + small relay, up to ~1 A): BTS5090 smart high-side switch - current limit, thermal
    # shutdown and inductive (relay coil) clamp built in.
    C("U3", "Power_Management:BTS5090-1EJA", "BTS5090-1EJA", FP_DSO8, (0, 1),
      {"1": "GND", "2": "IN1", "3": "GND", "4": "IS1", "6": "Start_latched", "7": "Start_latched", "8": "Start_latched", "9": "VBAT"},
      nc=("5",)),
    C("R11", "Device:R", "1k", FP_R, (1, 1), {"1": "IS1", "2": "GND"}),
    # freewheel diode for the relay on Start_latched: keeps the coil's turn-off spike from driving Start_latched (and the pump's
    # control wire 1) negative; cathode (pin 1) to Start_latched, anode to GND
    C("D6", "Device:D", "SM4007PL", FP_SOD123FL, (2, 1), {"1": "Start_latched", "2": "GND"}),
    # Delayed_Start_latched (pump wire only, ~2.5 mA): P-FET high side, 2N7002 driver, 47k/68k divider (Vgs ~ -0.41 VBAT, AO3401A gate is only +-12 V -> limit at ~29 V, matches its 30 V Vds), PTC in the output.
    C("Q4", "Device:Q_NMOS_GSD", "2N7002", FP_SOT23, (5, 1), {"1": "IN2", "2": "GND", "3": "ND2"}),
    C("R18", "Device:R", "68k", FP_R, (6, 1), {"1": "PG2", "2": "ND2"}),
    C("R16", "Device:R", "47k", FP_R, (7, 1), {"1": "VBAT", "2": "PG2"}),
    C("Q2", "Device:Q_PMOS_GSD", "AO3401A", FP_SOT23, (8, 1), {"1": "PG2", "2": "VBAT", "3": "SW2"}),

    # ---------------- latch
    C("D2", "Device:D", "SM4007PL", FP_SOD123FL, (0, 2), {"2": "START", "1": "N_D2"}),
    C("R8", "Device:R", "10k", FP_R, (1, 2), {"1": "N_D2", "2": "IN1"}),
    C("D3", "Device:D", "SM4007PL", FP_SOD123FL, (2, 2), {"2": "Start_latched", "1": "N_D2"}),  # diode-OR with D2 into R8
    C("C7", "Device:C", "100nF 50V", FP_C0805, (3, 2), {"1": "IN1", "2": "GND"}),  # START filter with R8 (~1 ms)
    C("Z1", "Device:D_Zener", "MMSZ5231B 5.1V", FP_SOD123, (4, 2), {"1": "IN1", "2": "GND"}),
    C("R10", "Device:R", "100k", FP_R, (5, 2), {"1": "IN1", "2": "GND"}),

    # ---------------- timer supply
    C("D4", "Device:D", "SM4007PL", FP_SOD123FL, (0, 3), {"2": "Start_latched", "1": "VCC_T"}),
    C("C1", "Device:C", "10uF 50V X5R", FP_C1206, (1, 3), {"1": "VCC_T", "2": "GND"}),
    C("U1", "Regulator_Linear:MC78L05_SOT89", "78L05", FP_SOT89, (2, 3),
      {"3": "VCC_T", "1": "+5V", "2": "GND"}),
    C("C2", "Device:C", "1uF", FP_C0805, (3, 3), {"1": "+5V", "2": "GND"}),
    C("R19", "Device:R", "100k", FP_R, (4, 3), {"1": "IN2", "2": "GND"}),  # keeps Q4 off at power-up/down
    # bleed: pulls +5V (and, through D5, the timing cap C3) down at power-off, so a quick restart starts
    # with C3 nearly empty: correct 555 reset state and a delay within ~10 %
    C("R20", "Device:R", "10k", FP_R, (5, 3), {"1": "+5V", "2": "GND"}),

    # ---------------- timer
    # delay-on: C3 from +5V to the timing node VT, R1 + RV1 from VT to GND. VT starts at 5 V
    # (> 2/3 -> latch reset, OUT low), decays, and sets the latch when it drops below 1/3 of 5 V.
    C("C3", "Device:C", "10uF 50V X5R", FP_C1206, (0, 4), {"1": "+5V", "2": "VT"}),
    C("R1", "Device:R", "22k 1%", FP_R, (1, 4), {"1": "VT", "2": "N_RT"}),
    C("RV1", "Device:R_Potentiometer_Trim", "200k trim", FP_TRIM, (2, 4), {"1": "N_RT", "2": "GND", "3": "GND"}),
    C("D5", "Device:D", "1N4148W", FP_SOD123, (3, 4), {"1": "VT", "2": "GND"}),  # clamps VT at power-off
    C("U2", "Timer:TLC555xD", "TLC555QDRQ1", FP_555, (5, 4),
      {"1": "GND", "2": "VT", "3": "T_OUT", "4": "+5V", "5": "N_CV", "6": "VT", "8": "+5V"}, nc=("7",)),
    C("C6", "Device:C", "10nF 50V", FP_C0805, (6, 4), {"1": "N_CV", "2": "GND"}),
    C("R6", "Device:R", "4.7k", FP_R, (7, 4), {"1": "T_OUT", "2": "IN2"}),

    # (no mounting holes: the board is sealed in heat-shrink tubing)
]

# JLCPCB / LCSC part numbers (looked up in the kicad-jlcpcb-tools parts DB, snapshot 2025-06).
# ref -> (LCSC, manufacturer part). Mounting holes are mechanical only (not in BOM).
LCSC = {
    "J1": ("C587661", "Molex 43650-0303"), "J2": ("C587661", "Molex 43650-0303"),  # mates with 43645-0300 + 43030-0007
    "F1": ("C3020148", "BHFUSE BSMD2920-100-60V"),
    "F3": ("C315892", "Littelfuse 1206L005/60WR"),
    "U3": ("C534811", "Infineon BTS5090-1EJA"),
    "R11": ("C17513", "UNI-ROYAL 0805W8F1001T5E"),
    "Q2": ("C15127", "AOS AO3401A"),  # JLC Basic; 30 V, Vgs +-12 V
    "Q4": ("C8545", "CJ 2N7002"),
    "R16": ("C17713", "UNI-ROYAL 0805W8F4702T5E"), "R18": ("C17801", "UNI-ROYAL 0805W8F6802T5E"),
    "R19": ("C149504", "UNI-ROYAL 0805W8F1003T5E"),
    "R20": ("C17414", "UNI-ROYAL 0805W8F1002T5E"),
    "TVS1": ("C123819", "MDD SMBJ24A"),
    "C4": ("C49678", "Yageo CC0805KRX7R9BB104"), "C7": ("C49678", "Yageo CC0805KRX7R9BB104"),
    "C1": ("C13585", "Samsung CL31A106KBHNNNE"), "C3": ("C13585", "Samsung CL31A106KBHNNNE"),  # JLC Basic, 50 V X5R
    "C2": ("C28323", "Samsung CL21B105KBFNNNE"),
    "U1": ("C71136", "UTC 78L05G-AB3-R"),  # JLC Basic, SOT-89, -40..85 C
    "U2": ("C130208", "TI TLC555QDRQ1"),
    "C6": ("C1710", "Samsung CL21B103KBANNNC"),
    "R1": ("C17560", "UNI-ROYAL 0805W8F2202T5E"), "R10": ("C149504", "UNI-ROYAL 0805W8F1003T5E"),
    "RV1": ("C124643", "Bourns 3314J-1-204E"),
    "R8": ("C17414", "UNI-ROYAL 0805W8F1002T5E"),
    "R6": ("C17673", "UNI-ROYAL 0805W8F4701T5E"),
    "D2": ("C64898", "MDD SM4007PL"), "D3": ("C64898", "MDD SM4007PL"), "D4": ("C64898", "MDD SM4007PL"),
    "D6": ("C64898", "MDD SM4007PL"),
    "D5": ("C81598", "Semtech 1N4148W"),
    "Z1": ("C85181", "Diodes Inc MMSZ5231B-7-F"),
}
NOT_IN_BOM_PREFIX = ("H",)  # mounting holes


def in_bom(ref):
    return not ref.startswith("#") and not ref.startswith(NOT_IN_BOM_PREFIX)


ROW_TITLES = [
    "POWER INPUT & CONNECTORS  (IGN -> F1 -> VBAT, TVS1 transient clamp)",
    "OUTPUT SWITCHES  (U3 BTS5090 + D6;  Q2 P-FET + Q4 + F3 PTC)",
    "LATCH  (D2/D3 diode-OR: START pulse or Start_latched feedback -> R8 -> IN1; Z1 clamps IN1 to 5.1 V)",
    "TIMER SUPPLY  (powered from Start_latched, so Delayed_Start_latched can never be on without Start_latched)",
    "ADJUSTABLE DELAY  (TLC555 delay-on: t = 1.1 * (R1 + RV1) * C3 = 0.24 ... 2.4 s, RV1 CW = longer; latched, no chatter)",
]

# Power net class (>= 1 A paths). Each name gets an exact pattern with and without "/", because KiCad prefixes
# root-sheet nets with "/" on F8 (e.g. "/VBAT"); "*NAME" would also catch e.g. "/Delayed_Start_latched".
POWER_NETS = ["VBAT", "IGN_IN", "Start_latched"]


def footprint_parts():
    """Merge multi-unit entries: ref -> dict(val, fp, pad->net)."""
    out = {}
    for p in PARTS:
        if p["ref"].startswith("#") or not p["fp"]:
            continue
        d = out.setdefault(p["ref"], dict(val=p["val"], fp=p["fp"], nets={}))
        d["nets"].update(p["nets"])
    return out


import uuid as _uuid
_NS = _uuid.UUID("6f1c2d1e-9a52-4c7e-9e1a-5b0d3f1a7c11")


def uid(*k):
    """Deterministic UUIDs shared by schematic and PCB generators."""
    return str(_uuid.uuid5(_NS, ":".join(map(str, k))))


def merge_netclasses(pro_path):
    """Merge the Power net class + patterns into an existing (or new) .kicad_pro."""
    import json
    import os
    pro = {}
    if os.path.exists(pro_path):
        with open(pro_path) as f:
            pro = json.load(f)
    pro.setdefault("meta", {"filename": os.path.basename(pro_path), "version": 1})
    ns = pro.setdefault("net_settings", {"meta": {"version": 3}})
    base = dict(bus_width=12, clearance=0.2, diff_pair_gap=0.25, diff_pair_via_gap=0.25,
                diff_pair_width=0.2, line_style=0, microvia_diameter=0.3, microvia_drill=0.1,
                pcb_color="rgba(0, 0, 0, 0.000)", schematic_color="rgba(0, 0, 0, 0.000)",
                track_width=0.3, via_diameter=0.8, via_drill=0.4, wire_width=6)
    classes = {c["name"]: c for c in ns.get("classes", [])}
    dflt = dict(base)
    dflt.update(classes.get("Default", {}))
    dflt["name"] = "Default"
    classes["Default"] = dflt
    classes["Default"]["track_width"] = 0.3
    classes["Power"] = dict(base, name="Power", clearance=0.2, track_width=1.0, via_diameter=1.2, via_drill=0.6)
    ns["classes"] = list(classes.values())
    pats = [p for p in (ns.get("netclass_patterns") or []) if p.get("netclass") != "Power"]
    ns["netclass_patterns"] = pats + [{"netclass": "Power", "pattern": pre + n} for n in POWER_NETS for pre in ("", "/")]
    with open(pro_path, "w") as f:
        json.dump(pro, f, indent=2)
