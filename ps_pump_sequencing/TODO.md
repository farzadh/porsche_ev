# PS pump sequencer — open tasks

_Last updated: 2026-12-04 (after the user finished routing)_

## Open — connector change (2026-12-04)
- [ ] Buy the wire side: 2 × housing 43645-0300, ~10–15 × tin terminals 43030-0007 (20–24 AWG; confirm against
      Molex's mating-parts list), optional crimper 63819-0000 / extractor 11-03-0044.

## Open — PCB clean-up (optional / cosmetic)
- [ ] Run DRC once more after the U1 SOT-89 re-placement (not checked yet).
- [ ] Remaining harmless silk warnings: F1 / F3 dots sit on their own pad 1 (JLC footprint definition; PTCs are
      unpolarised — ignore or delete), Micro-Fit outlines past the board edge (connector overhang — ignore).
- [ ] Board Setup → Constraints: minimum clearance / track width are 0 — optionally set JLC's 4-layer minimums
      (~0.1 mm) so DRC flags anything JLC can't make.


## Open — installation (from the datasheet review, 2026-12-04)
- [ ] **Reverse polarity is only partly protected**: a reversed, stiff 12 V supply drives TVS1 (forward) and the
      D6 + U3 body-diode path far beyond F1's 40 A Imax. Check the polarity before the first power-up (ideally use
      a bench supply with current limit), and feed IGN through a small inline fuse (2–5 A) on the vehicle side.

## Open — at order time
- [ ] JLC stackup (4-layer, e.g. JLC04161H-7628, 1.6 mm).

## Done (2026-12-04)
- [x] All F8 updates applied (D2–D4 SOD-123FL, R9 removed, U3/R11/R20, F1 2920, C7, D6, net rename
      OUT1 → `Start_latched`, OUT2 → `Delayed_Start_latched`); PCB in sync with the schematic. Parts list final.
- [x] Routing finished by the user; DRC: 0 unconnected pads, no clearance errors or shorts; zones filled
      and up to date; GND planes (In1, B.Cu) solid.
- [x] Track widths: IGN_IN 1.5 mm, VBAT F1 → U3 1.0 mm, Start_latched 0.75 / 1.25 mm, Delayed_Start_latched 0.6 mm.
- [x] OUT2 channel placed; Q2/R16 fed from VBAT via a bottom-layer track; D6 tied straight to J2-1.
- [x] +5V island (now x 83.3–107.0) filled; U3 exposed pad has 2 vias to the In2 VBAT copper.
- [x] Back-silkscreen pin labels match the pins (J1 IGN/START/GND, J2 Start-latched/Delayed-start-latch/GND).
- [x] Capacitor discharge at power-off → R20 10 k bleed. Transients → C7 100 nF (C8 declined).
- [x] U1 load dump / temperature grade — not applicable / accepted.
- [x] **Datasheet review (U3, F1, F3, U2)** — see DESIGN_REQUIREMENTS.md §9. U3 pinout / IN levels / current
      limit / clamp energy OK; F1 / F3 ratings confirmed (F1 hold derates to 0.73 A at 60 °C, 0.50 A at 85 °C:
      fine for ~155 mA, the 1 A headroom only holds below ~35 °C); TLC555 delay-on behaviour confirmed, trigger
      level spread gives roughly −20 / +25 % delay over temperature (RV1 trims the nominal value). D5 lets VT go
      ~−0.5 V at power-off (abs max −0.3 V, < 0.5 mA, chip unpowered) — accepted, kept.
- [x] J2-2 back-silkscreen label changed to "Delayed_Start_latched" (moved 0.5 mm left to clear the pad; PCB edit
      at the user's request, backup `backups/2026-12-04_before_j2_label/`).
- [x] J2-1 label changed to "Start_latched" (same backup folder as below).
- [x] Power net class fixed (`.kicad_pro` + `circuit.merge_netclasses`): exact patterns VBAT, IGN_IN, Start_latched,
      each with and without "/"; 1.0 mm tracks, 0.2 mm clearance; GND / Delayed_Start_latched stay Default.
      DRC unchanged. Backup `backups/2026-12-04_before_netclass_fix/`.
- [x] J1/J2 → Molex Micro-Fit 3.0 43650-0303: F8 done, placed with the mating face at the board edges, rerouted;
      DRC 0 errors (board 53.6 × 19.5 mm). Silk fixes done by the user: J1 ref, C6, R18, C2, R20.
- [x] Basic-part swaps applied by F8 (C1/C3 C13585, U1 78L05G-AB3-R SOT-89, Q2 AO3401A, R18 68k); RV1 assembled by JLC.
- [x] JLC assembly preview checked 2026-12-05: every polarised part correct (U1, U2, U3, Q2, Q4, RV1 pin 1 on
      pad 1; all diode cathodes on pad 1). Plugin corrections used: `^78L05$` → 0, `^AO3401A$` → 90,
      `NCE2309`/`2N7002` → 180 (`^SOIC-` deleted). BOM lists R18 68k / C17801.
- [x] Dropped by the user: JLC stock re-check, 2-layer option, heat-shrink size check, filled vias under U3.
- [x] ERC run in the KiCad GUI by the user: no errors.
- [x] NCE2309 pinout confirmed (1 = G, 2 = S, 3 = D).

## Workflow reminder
The user owns the PCB (routed in KiCad). `python3 build.py` regenerates schematic + HTML + PDF and skips a
GUI-edited PCB; `python3 build.py --check` verifies sync. Schematic changes → user runs F8 in KiCad.
