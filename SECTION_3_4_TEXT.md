## Section 3 (link)
<PASTE shared folder link here: upload this whole folder (or the zip), set "Anyone with the link can view">

## Section 4 (how to run/assess)
**What it is.** An agent in EcoStruxure Automation Expert that runs a mine tailings facility's water through the
whole life of the mine: operation, care & maintenance, closure and post-closure.
- It controls pumps and valves only: reclaim pumps, decant, spigots, seepage sump pumps, treatment feed and
  make-up water.
- It does not replace the design basis, GISTM, the OMS manual or the engineer of record. It carries them out
  continuously, so nothing waits for the next round, and it asks a person before anything unusual.

**The folder contains:**
- a Python model of the facility: pond, beach and spigots, decant, seepage and toe sump, treatment within a
  discharge permit, spillway, dam-wall pore-pressure stand-in, 3-pump reclaim station, plant water tank;
- a manual-routine baseline: today's OMS rounds, with the hours they take;
- a forecast optimizer;
- the EAE application as 33 function blocks in Structured Text, with a build guide and HMI mock-ups for EAE 25;
- pre-generated results.

No login needed. All graphs are already in `results/`.

**To run it** you need Python 3.9 or newer.
- On Windows, double-click `run_windows.bat`.
- On macOS or Linux, run `sh run_mac_linux.sh` in a terminal.

The script creates a local `.venv` and installs numpy, matplotlib and asyncua. It then runs 99 self-checks, the
16 storm scenarios and the 17 life-stage runs, and draws the graphs (about 8 minutes in total). `README.md` also
gives the manual venv steps.

**What to look at:**
1. **`results/life/life_workload.png`.** People's hours per week, manual routine against the agent: 25 → 14 in
   operation, 12 → 4 in care & maintenance, 19 → 10 in closure. The hours are assumptions to validate against an
   OMS manual.
2. **`results/life/life_detection.png` and `docs/FAILURE_CATALOGUE.md`.** Twelve ordinary slips, the kind that
   precede most real failures, each with a story card. Examples:
   - A seepage pump fails at night: found in 0.1 h instead of 11 h.
   - The crew is away when it fails: found in 0.1 h instead of 264 h, avoiding 26,000 m³ of untreated release.
   - A drain clogs years after closure: found in 4 days instead of 5 weeks.
3. **`results/storm_capacity.png`.** The real March 2015 Atacama storm (105 mm in 48 h at Tierra Amarilla),
   scaled up until each strategy lets the pond cross its 8.0 m limit.
   - Fixed rules survive 173 mm, EAE alone 178 mm, EAE with the forecast optimizer 220 mm.
   - Only ours survives the 200 mm design storm.
4. **`results/strengths_A1_atacama_2015.png`, the real 2015 storm.**
   - Peak level 6.80 m against 7.29 m.
   - 0 h with dam-wall water pressure above its amber trigger, against 132 h.
   - A dam-inspection request 35 h before the rain, against none.
5. **`eae/HMI_SPEC.md`.** The nine HMI screens, each element mapped to the block output it shows.

**The EAE side.** `eae/BUILD_GUIDE.md` builds the application in EAE 25 (Soft dPAC).
- EAE replays the weather list and drives the Python model over OPC UA.
- It gates every recommendation through its limits, interlocks and operator approval.
- The self-test proves the Structured Text reproduces the Python reference on every 5-minute step, in all 49
  storm and life runs.
- `run_windows.bat --rehearse --live-scenario A2_atacama_2015_design --speed 1200` runs the same loop live, with a
  Python stand-in for EAE.

**Known limits:**
- Pore pressure is a simplified stand-in, not a geotechnical model.
- The inspection score prioritises surveillance; it does not predict liquefaction.
- Limits, weights and routine-task hours are assumptions for the engineer of record and the site to set.
- When a closure schedule is pushed past the slope limit, the agent keeps to the limit and falls behind schedule.
- Pumping ahead of a storm uses more energy.
- In this model, make-up water differences mostly reflect where water is stored, so we do not claim the 2/5/10 %
  savings figures.
