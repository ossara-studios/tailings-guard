## Section 3 (link)
<PASTE shared folder link here: upload this whole folder (or the zip), set "Anyone with the link can view">

## Section 4 (how to run/assess)
The folder contains:
- a Python model of a mine tailings pond (water balance, pore-pressure stand-in, 3-pump station, plant water
  tank and make-up valve);
- a forecast optimizer;
- the EAE control application as 20 function blocks in Structured Text, with a build guide for EAE 25;
- pre-generated results.

No login needed. All graphs are already in `results/`.

To run it you need Python 3.9 or newer. On Windows, double-click `run_windows.bat`. On macOS or Linux, run
`sh run_mac_linux.sh` in a terminal. The script creates a local `.venv`, installs numpy, matplotlib and asyncua,
runs 36 self-checks, then runs 16 scenarios × 3 strategies and draws the graphs (about 3 minutes in total).
`README.md` also gives the manual venv steps.

What to look at:
1. **`results/storm_capacity.png`.** We took the real March 2015 Atacama storm (105 mm in 48 h at Tierra
   Amarilla) and scaled it up until each strategy let the pond cross its 8.0 m limit. Fixed rules survive 173 mm,
   EAE alone 178 mm, and EAE with the forecast optimizer 220 mm. Only ours survives the 200 mm design storm.
2. **`results/strengths_A1_atacama_2015.png`, the real 2015 storm.**
   - Peak level 6.80 m against 7.30 m.
   - 0 h with dam-wall water pressure above its amber trigger, against 132 h.
   - A dam-inspection request 35 h before the rain, against none.
3. **`results/strengths_A2_atacama_2015_design.png`.** The same storm scaled to 200 mm: 0 h above the limit and
   0 h above the red pressure trigger, against 64-75 h and 125-127 h.
4. **`results/overview_hours_above_limit.png`.** Ten fault and human-factor scenarios: frozen or lost level
   sensors, pump trips, a shut discharge valve, an earthquake, an optimizer crash, a slow operator, and an
   operator who rejects the drawdown.

The EAE side: `eae/BUILD_GUIDE.md` builds the application in EAE 25 (Soft dPAC). EAE replays the weather list,
drives the Python model over OPC UA, and gates every recommendation through its limits, interlocks and operator
approval. The self-test proves the Structured Text reproduces the Python reference on every 5-minute step.
`run_windows.bat --rehearse --live-scenario A2_atacama_2015_design --speed 1200` runs the same loop live with a
Python stand-in for EAE.

Known limits:
- Pore pressure is a simplified stand-in, not a geotechnical model.
- The inspection score prioritises surveillance; it does not predict liquefaction.
- Limits and weights are assumptions for the engineer of record to set.
- Pumping ahead of a storm uses more energy.
- In this model, make-up water differences mostly reflect where water is stored, so we do not claim the 2/5/10 %
  savings figures.
