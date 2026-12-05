# PS pump sequencer — design requirements & decisions

_Single source of the requirements agreed in the design conversation (2026-12-02 … 2026-12-04).
Open work items are in `TODO.md`. Keep this file updated when a requirement or decision changes._

## 1. Function
- Vehicle: Porsche EV conversion; drives an electro-hydraulic **power-steering pump** with **two control wires**.
- A **START** signal from the vehicle (12 V trigger **pulse**, active high, **> 500 ms long** — confirmed by the user
  2026-12-05; C7/R8's ~1 ms filter is far shorter) starts the sequence:
  - **OUT1** (control wire 1) goes to battery voltage immediately and **stays on (latched)** after the pulse ends.
  - **OUT2** (control wire 2) goes to battery voltage **after a delay**.
- **Net names (2026-12-04):** OUT1 = **`Start_latched`** (J2-1), OUT2 = **`Delayed_Start_latched`** (J2-2). This file
  still says OUT1 / OUT2 for the two channels.
- Everything resets when the **ignition (IGN) is switched off** — the board is powered from switched ignition.
- **Delay is adjustable**: about **0.24 … 2.4 s** with a trimmer (RV1, Bourns 3314J 200 k, clockwise = longer); originally fixed 1 s.
- OUT2 can never be on without OUT1 (the timer is powered from OUT1).
- Fail-safe: a fault/short on OUT1 releases the latch → pump stays off until the next START.

## 2. Loads and electrical requirements
- Pump control wires: **measured ~5 mA total (~2.5 mA per wire)**; **tested by the user (2026-12-05): each wire
  wants 12 V switched high-side**. The pump's minimum "on" voltage is unknown →
  **assume it needs the full 12 V** (no series resistors in the outputs).
- **OUT1 also drives a small automotive relay (~150 mA)**; OUT1 and its fuse path must handle **up to 1 A**
  ("just in case").
- Originally the user said "less than 3 A per wire"; replaced by the measurement above.
- Automotive environment: 12–14.4 V nominal; **EV conversion — 12 V comes from a DC-DC converter, no alternator,
  so no classic load dump and no cranking dips**; inductive switching spikes and a possible 24 V jump start are
  covered by TVS1 (SMBJ24A) and F1; reverse battery → TVS1 conducts, F1 trips. Temperature grade of U1 (78L05,
  0…125 °C) is accepted by the user.
- Output voltage ≈ VBAT − ~0.1 V.

## 3. Current circuit (as of 2026-12-04)
- **Power input**: J1 (IGN / START / GND) → **F1 PTC 1.1 A hold, 2.2 A trip, 60 V** (BHFUSE BSMD2920-100-60V,
  C3020148, JLC footprint `FUSE-SMD_L7.4-W5.1`) → VBAT; **TVS1 SMBJ24A** (unidirectional, cathode to VBAT);
  **C4 100 nF**.
- **Latch**: **D2/D3 diode-OR** (START via D2, OUT1 feedback via D3) → **R8 10k** → **IN1** (feedback holds it on);
  **Z1 MMSZ5231B 5.1 V** clamps IN1; **R10 100k** pull-down; **C7 100 nF** IN1 → GND (≈1 ms START-line
  filter with R8; holds IN1 low at power-up).
- **OUT1**: **U3 BTS5090-1EJA** smart high-side switch (current limit, thermal shutdown, inductive clamp for the
  relay coil), **R11 1k** on IS, DEN tied to GND; **D6 SM4007PL freewheel diode** OUT1 → GND (cathode to OUT1)
  keeps the relay's turn-off spike off the pump's control wire 1. (Chosen over a P-FET because a
  1 A PTC trips too slowly to protect a SOT-23 MOSFET in a short.)
- **OUT2** (pump wire only): **Q2 AO3401A** P-FET (30 V, 4 A, Vgs ±12 V, SOT-23, pinout 1 = G, 2 = S, 3 = D; JLC Basic C15127),
  driven by **Q4 2N7002**, gate divider **R16/R18 47k/68k** (Vgs ≈ −0.41·VBAT: −5.9 V at 14.4 V, ±12 V reached at ~29 V = its 30 V Vds),
  **F3 PTC 50 mA hold / 150 mA trip, 60 V** (Littelfuse 1206L005/60WR), **R19 100k** IN2 pull-down.
- **Timer supply**: OUT1 → **D4** → VCC_T, **C1 10 µF 50 V X5R**; **U1 78L05** (UTC 78L05G-AB3-R, SOT-89, JLC Basic C71136, −40…85 °C; JLC footprint) →
  +5V, **C2 1 µF**; **R20 10k bleed** +5V → GND (empties +5V and C3 at power-off, so a quick restart starts with
  the 555 reset and a delay within ~10 %).
- **Delay**: **U2 TLC555QDRQ1** (CMOS 555, AEC-Q100) in delay-on mode: **C3 10 µF 50 V X5R** from +5V to VT,
  **R1 22k + RV1 200k trimmer** (Bourns 3314J-1-204E) from VT to GND; t ≈ 1.1·(R1+RV1)·C3. TRIG + THRES on VT,
  RESET to +5V, **C6 10 nF** on CONT, DIS unused. **D5 1N4148W** clamps VT to GND at power-off.
  Output → **R6 4.7k** → IN2. The 555's internal latch gives hysteresis (switches once, no chatter).
- **D2, D3, D4: MDD SM4007PL** (1 A, 1000 V, SOD-123FL, JLC Basic C64898, JLC footprint; pad 1 = cathode) —
  small but keeps 1000 V margin for negative spikes on START and the relay's negative kickback on OUT1.
- **J2**: OUT1 / OUT2 / GND. Connectors J1/J2: **Molex Micro-Fit 3.0 43650-0303** (1×3, 3.0 mm, right angle,
  2 metal solder pegs, 8.5 A/pin, −40…105 °C), LCSC C587661, JLC footprint `CONN-TH_436500303`. Wire side (bought by the
  user outside JLC): housing **43645-0300** + tin crimp terminals **43030-0007** (20–24 AWG; confirm on Molex's
  mating-parts list); tools optional: crimper 63819-0000, extractor 11-03-0044.

## 4. Design history (decisions and why)
1. Relay version → **solid-state** (user: wires draw < 3 A).
2. Dual BTS7040 → **two BTS5090-1EJA** (available in KiCad library; user chose option 1).
3. LM2903 comparator timer → added hysteresis concern → **TLC555QDRQ1** (user chose a chip with built-in
   hysteresis/latch).
4. Fixed 1 s → **adjustable 0.24–2.4 s** (R1 22k + RV1 200k).
5. Fuse: blade holder (no stock) → **SMD**; sized up when currents changed.
6. Measured 5 mA → **MOSFET outputs** on both channels (user approved; assume 12 V needed).
7. OUT1 must also drive a ~150 mA relay with 1 A headroom → **OUT1 back on BTS5090**, OUT2 stays MOSFET;
   F1 → 1.1 A, 60 V PTC.
8. **R20 10k bleed** added for capacitor discharge at power-off (user approved).
9. D2–D4: US1M (SMA) → **SM4007PL (SOD-123FL)** to save space (user request), same 1 A / 1000 V rating.
10. **R9 removed**: D2 and D3 cathodes joined (diode-OR) into the single R8 (user's suggestion).
11. Considered RV1 → the user's 10 k Kyocera AVX 601030 (would need R1 1k, C3 220 µF, R20 1k); **dropped** — the
    Bourns 3314J 200 k already in the PCB stays (no 3D model exists for the 601030 anyway).
12. **C7 100 nF** START-line filter added (user chose C7 only; the optional Q4-gate filter C8 was not wanted).
13. **D6 freewheel diode** on OUT1 (relay) added; parts list declared final before the user's place & route.
14. Nets renamed at the user's request: OUT1 → `Start_latched`, OUT2 → `Delayed_Start_latched` (no circuit change).
15. J1/J2: Phoenix 1729131 screw terminals → **Molex Micro-Fit 3.0 43650-0303** (positive latch, vibration-proof,
    mating parts available everywhere; user's choice over push-in terminal blocks).
16. C1/C3: Samsung CL31B106KAHNNNE (C14860, X7R 25 V, Extended) → **CL31A106KBHNNNE (C13585, X5R 50 V, JLC Basic)**,
    same 1206 footprint (user's choice; X5R rated to 85 °C — above that C3 drops and the delay gets shorter).
17. More JLC Basic parts (user's choice, 2026-12-05): **U1 → UTC 78L05G-AB3-R** (SOT-89, rated −40…85 °C);
    **Q2 → AO3401A** (30 V is enough — no big spikes expected; its ±12 V gate needed **R18 47k → 68k** (JLC Basic C17801; 100k tried first, 68k chosen for more gate drive));
    **RV1 is now assembled by JLC** (no longer fitted by the user).

## 5. PCB / mechanical
- Board sealed in **heat-shrink tubing** → **as narrow as possible**: user chose **19 mm wide** (17 × 132 mm was
  the narrowest possible); current outline **94.5 × 19 mm**. J1 / J2 at the two ends, wires exit along the tube
  axis. **No mounting holes**.
- **4 layers**: F.Cu signals | In1.Cu **GND** plane | In2.Cu **VBAT** plane with a **+5V island** around the timer
  | B.Cu signals + GND pour.
- Connector pin labels (IGN/START/GND, GND/OUT2/OUT1) and the board title on the **bottom silkscreen**; J1/J2
  references hidden.
- **Front-silkscreen texts: 0.8 × 0.8 mm, 0.12 mm thick** (applied 2026-12-04).
- Net class **Power** = VBAT, IGN_IN, Start_latched (patterns with and without the "/" prefix): 1.0 mm tracks,
  0.2 mm clearance. Everything else Default (0.3 mm / 0.2 mm).
- Track widths: IGN_IN / VBAT ≥ 0.9 mm (carry F1's 2.2 A trip current), recommended 1.0 mm; OUT1 0.75–1.0 mm.
- **The user owns and routes the PCB in KiCad.** Do not modify the PCB or schematic files unless the user
  explicitly asks for that specific change; schematic changes reach the PCB via the user's
  *Update PCB from Schematic (F8)*.

## 6. Manufacturing (JLCPCB)
- **Every BOM part has a hidden `LCSC Part` field (value starts with "C")** on the symbol and the footprint, plus
  an `MPN` field — same convention as the user's CAN_Servo project (read-only reference, never modified).
- LCSC numbers come from the kicad-jlcpcb-tools parts DB (June 2025 snapshot) — re-check stock before ordering.
- **Any part whose footprint is not certain uses JLC's own footprint + 3D model**, downloaded by the user with
  `easyeda2kicad --full --lcsc_id <C…> --output ~/Documents/porsche_ev/ps_pump_sequencing/kicad/lib/ps_pump_lcsc`
  (project-local library `ps_pump_lcsc`, 3D model paths made project-relative). JLC footprints in use: J1/J2 (Micro-Fit),
  U2, U3, F1, F3, RV1, D2–D4. Standard parts (0805/1206 R/C, SOD-123, SMA, SMB, SOT-23, SOIC-8) use KiCad footprints.
- Prefer JLC Basic parts where possible.

## 7. Documentation
- `ps_pump_sequencer.html` (the "slide deck"): schematic drawing, timing diagram, **signal-voltage diagram**,
  explanations and BOM — **must always match the KiCad design** (values/LCSC/BOM read from the KiCad netlist;
  `build.py` refuses to write a stale HTML).
- Back up the current HTML/schematic/sources before significant design changes (folder `backups/`).

## 8. Workflow / tooling rules
- Files live in `~/Documents/porsche_ev/ps_pump_sequencing/` (not `~/prj`).
- `kicad_gen/circuit.py` is the netlist source; `python3 build.py` regenerates schematic → (PCB only if not
  GUI-edited) → checks → HTML → PDF; `python3 build.py --check` is read-only.
- `build.py` refuses while KiCad is open (lock files) and never overwrites a GUI-edited schematic/PCB.
- Check lock files and the build stamps before writing anything under `kicad/`; never run `gen_sch.py` /
  `gen_pcb.py` directly.
- Previews: `qlmanage -t -s 1600 -o /tmp/kisvg <file>.svg` (run by the user; square-padded SVGs).

## 9. Datasheet review (2026-12-04; PDFs in `datasheets/`)
- **U3 BTS5090-1EJA**: pinout 1 GND, 2 IN, 3 DEN, 4 IS, 5 NC, 6–8 OUT, cooling tab = VS ✓ (vias to VBAT ✓).
  VS(OP) 5–28 V; IN high ≥ 2 V, abs max 6 V (Z1 5.1 V ✓); RDS(ON) 90 mΩ typ / 180 mΩ max → ≤ 0.18 W at 1 A;
  current limit 20–40 A (VDS 5 V), thermal shutdown with restart only while IN is high → the latch releases on a
  short (fail-safe ✓); EAS 50 mJ, but D6 takes the relay energy. Datasheet suggests RGND 150 Ω and RIN/RDEN 4.7 k
  for reverse-polarity / > 28 V overvoltage robustness — not fitted (TVS1 clamps overvoltage; reverse polarity
  handled by installation care, see TODO).
- **F1 BSMD2920-100-60V**: 1.1 A hold, 2.2 A trip, 60 V, 40 A Imax, trips in 0.5 s at 8 A, R ≤ 0.41 Ω. Hold
  current derates: 0.91 A at 40 °C, 0.73 A at 60 °C, 0.50 A at 85 °C.
- **F3 1206L005/60**: 50 mA hold, 150 mA trip, 60 V, 10 A Imax, R 3.6–20 Ω (≤ 0.05 V drop at 2.5 mA); hold
  23 mA at 85 °C. Its own resistance limits a short to ≤ ~3.5 A (< Imax).
- **U2 TLC555-Q1** (5 V): trigger 1.36–1.96 V (25 °C), 1.26–2.06 V full range; threshold 2.7–3.9 V; input
  currents ≤ 5 nA; VOH ≥ 4.1 V at 1 mA; −40…125 °C. Function table confirms delay-on: VT starts at VDD → output
  low; VT < trigger level → output high, latched. Inputs abs max −0.3 V…VDD: D5 (1N4148W) allows ~−0.5 V for
  a moment at power-off (≤ 0.5 mA, chip unpowered) — accepted.
