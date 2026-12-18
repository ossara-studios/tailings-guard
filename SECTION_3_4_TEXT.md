## Section 3 (link)
Section 3 link: (team adds the shared folder link at upload; set "Anyone with the link can view")

## Section 4 (how to run/assess)
**What it is.** An agent in EcoStruxure Automation Expert that runs a mine tailings facility's water through the
whole life of the mine: operation, care & maintenance, closure and post-closure.
- It controls pumps and valves only: reclaim pumps, decant, spigots, seepage sump pumps, treatment feed and
  make-up water.
- It does not replace the design basis, GISTM, the OMS manual or the engineer of record. It carries them out
  continuously, so nothing waits for the next round, and it asks a person before anything unusual.

**The folder contains:**
- the EAE application (the product, below) and a Python model of the facility it controls: pond, beach and spigots, decant, seepage and toe sump, treatment within a
  discharge permit, spillway, dam-wall pore-pressure stand-in, 3-pump reclaim station, plant water tank;
- a manual-routine baseline: today's OMS rounds, with the hours they take;
- a forecast optimizer;
- three real failures replayed on our facility, one per life stage (Sino-Metals 2025 in operation, Brumadinho
  2019 in care & maintenance, Chinchorro 2024 in closure), with the
  real weather before each and the environmental damages prevented;
- the EAE solution (`EAE_Solution/`), ready to open, deploy and run in EAE 25: the simulated storm, with its HMI;
- the 38 function blocks in Structured Text, a setup guide (`SETUP.md`), a build guide and HMI mock-ups;
- pre-generated results.

No login is needed to open the folder. All graphs are already in `results/`. The EAE HMI signs in as `tester` (the
password is given with the submission).

**To run the product** you need EcoStruxure Automation Expert 25 and Python 3.9 or newer. The EAE solution is ready in
the folder: `SETUP.md` installs the dependencies, then you open the solution, deploy and run, all in EAE. TailingsGuard runs only in EAE; there is no other way to
run it.

**To reproduce the analysis** (no EAE needed) you need Python 3.9 or newer. This runs the Python reference model the
results come from, not TailingsGuard.
- On Windows, double-click `run_windows.bat`.
- On macOS or Linux, run `sh run_mac_linux.sh` in a terminal.

The script creates a local `.venv` and installs numpy, matplotlib and asyncua. It then runs 143 self-checks, the
17 storm scenarios, the 17 life-stage runs and the 3 real failures, and draws the graphs (about 10 minutes in
total). `README.md` also
gives the manual venv steps.

**What to look at:**
1. **`docs/INCIDENTS.md` and `results/incidents/*.png`: three real failures, replayed.** Each uses the real
   weather of the weeks before the failure and the documented triggers and slips, on our facility (not the real
   dam). The question is whether today's routine reproduces the condition that came before the real failure, and
   whether the agent does.
   - **Brumadinho (2019, care & maintenance):** wall pressure reaches the emergency level under today's routine (179 h, never
     reported). The agent reports the rise within 7 days; at the chosen rate the wall never reaches red (at a
     faster rise it does, after the report).
   - **Sino-Metals (2025, operation):** internal erosion is found in 22 h instead of 6.8 days. The untreated release falls
     from 108,828 m³ to 9,344 m³.
   - **Chinchorro (2024, closure):** with the forecast as it was actually issued, the agent keeps the pond 0.64 m
     below the crest. Today's closure routine overtops and releases 137,389 m³. The gain is level control
     (with no forecast the agent still holds 0.53 m below); with an 18 % larger catchment today's routine releases
     576,147 m³ and the agent still nothing. It does lower the pond faster than the closure slope limit for 56 h,
     a weakness we disclose.
   - **Damages prevented:** 237,000 m³ of untreated release avoided across the three, about US$0.5-25 M at real
     clean-up costs of US$2-104 per m³ (the high end includes managing the site afterwards). What was at stake in the real events: 270 lives and a US$7 bn settlement
     (Brumadinho); US$420 M claimed (Sino-Metals). These are not predictions.
2. **`results/life/life_workload.png`.** People's hours per week, manual routine against the agent: 25 → 14 in
   operation, 12 → 3 in care & maintenance, 19 → 10 in closure. The hours are assumptions to validate against an
   OMS manual.
3. **`results/life/life_detection.png` and `docs/FAILURE_CATALOGUE.md`.** Twelve ordinary slips, the kind that
   precede most real failures, each with a story card. Examples:
   - A seepage pump fails at night: found in 0.1 h instead of 11 h.
   - The crew is away when it fails: found in 0.1 h instead of 264 h, avoiding 26,000 m³ of untreated release.
   - A drain clogs years after closure: found in 4 days instead of 5 weeks.
4. **`results/storm_capacity.png`.** The real March 2015 Atacama storm (105 mm in 48 h at Tierra Amarilla),
   scaled up until each strategy lets the pond cross its 8.0 m limit.
   - Fixed rules survive 173 mm, EAE alone 177 mm, EAE with the forecast optimizer 220 mm.
   - Only ours survives the 200 mm design storm.
   - In the storm scenarios the forecast is the rain that actually fell, with added error in amount (exact timing, one random seed); S3 and S4 show a missed and a 24 h late forecast. The Chinchorro replay is the test on a forecast as actually issued.
5. **`results/strengths_A1_atacama_2015.png`, the real 2015 storm.**
   - Peak level 6.80 m against 7.29 m.
   - 0 h with dam-wall water pressure above its amber trigger, against 132 h.
   - A dam-inspection request 35 h before the rain, against none.
6. **`eae/HMI_SPEC.md`.** The nine HMI screens, each element mapped to the block output it shows.

**The EAE side.** `SETUP.md` installs it in EAE 25 (Soft dPAC); `eae/BUILD_GUIDE.md` explains it block by block.
- EAE replays the weather list and drives the Python model over OPC UA.
- It gates every recommendation through its limits, interlocks and operator approval.
- `--st-check` drives every storm, life and real-failure run from the Structured Text files and matches the
  Python reference on every 5-minute step.
- If the optimizer outputs nonsense (NaN, negative, zero, too high), EAE raises an alarm and falls back to level
  control: the 200 mm storm then gives exactly the EAE-alone result, never worse.
- On EAE's own runtime, the 14-day storm demo with an operator approving from the HMI matched the Python reference
  on every scan.

**Known limits:**
- Pore pressure is a simplified stand-in, not a geotechnical model.
- The inspection score prioritises surveillance; it does not predict liquefaction.
- Limits, weights and routine-task hours are assumptions for the engineer of record and the site to set.
- When a closure schedule is pushed past the slope limit, the agent keeps to the limit and falls behind schedule.
- Pumping ahead of a storm uses more energy.
- The real-failure replays run on our facility, with some site settings chosen so the documented trigger can
  occur (listed under "chosen" in `docs/INCIDENTS.md`). They show the condition before each failure being caught
  early. They do not show that the real dams would have survived, and Brumadinho's liquefaction is not modelled.
- In this model, make-up water differences mostly reflect where water is stored, so we do not claim the 2/5/10 %
  savings figures.
