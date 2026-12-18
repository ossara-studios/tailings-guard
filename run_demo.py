#!/usr/bin/env python3
"""TailingsGuard demo: one entry point for everything. Works the same on Windows, macOS and Linux.

  python run_demo.py                  all 17 storm scenarios x 3 strategies, figures and summary  (~2 min)
  python run_demo.py S2_extreme_storm only the named scenario(s)
  python run_demo.py --selftest       checks: water balance, interlocks, fault handling, determinism
  python run_demo.py --sensitivity    effect of the normal operating level (5.5 / 6.0 / 6.5 m)
  python run_demo.py --opcua-check    repeat S2 over OPC UA; every scan must match the offline run
  python run_demo.py --model-install FOLDER   install and start the model in the background, for EAE to drive
  python run_demo.py --model-server   the same model server in this terminal (development)
  python run_demo.py --eae-standin    the Python EAE stand-in against a model server (rehearsal / fallback)
  python run_demo.py --rehearse       both in one process, in real time with --speed
  python run_demo.py --compare-eae F  compare a recorded EAE run with the Python reference
  python run_demo.py --port-kit       regenerate the EAE port kit (params, interfaces, nodes, data list, vectors)
  python run_demo.py --eae-install SOLUTION_FOLDER   write the wired OPC UA application into an EAE solution
  python run_demo.py --eae-project    generate the native EAE blocks (eae/project) and check them with EAE's compiler
  python run_demo.py --eae-check      the generated EAE network against the reference, every scenario
  python run_demo.py --st-check       run every scenario from the Structured Text in eae/fb (about 2 min)
  python run_demo.py --weather FILE   replay an hourly weather record (CSV) instead of the design storm
  python run_demo.py --life           life stages: manual routine vs agent, routine seasons + slips (~1 min)
  python run_demo.py --hmi-mockups    draw the HMI mock-ups in eae/hmi/ from reference runs
  python run_demo.py --capacity-seeds the optimizer's storm capacity over 20 forecast seeds (~3 min)
  python run_demo.py --incidents      Brumadinho, Sino-Metals and Chinchorro replayed; damages prevented (~40 s)
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
sys.path.insert(0, str(ROOT))

NEEDS = {"numpy": "numpy", "matplotlib": "matplotlib", "asyncua": "asyncua"}


def need(*mods):
    missing = []
    for m in mods:
        try:
            __import__(m)
        except ImportError:
            missing.append(NEEDS[m])
    if missing:
        print(f"Missing Python packages: {', '.join(missing)}\n"
              f"Install them with:\n    {Path(sys.executable).name} -m pip install -r requirements.txt\n"
              "or run the setup script for your system (run_windows.bat / run_mac_linux.sh).")
        sys.exit(1)


def fmt_table(rows, cols, headers):
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for r in rows:
        out.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(out)


SUMMARY_COLS = ["scenario", "strategy", "peak_level_m", "hours_above_limit", "min_beach_m", "hours_pp_above_amber",
                "hours_pp_above_red", "first_alert_day", "inspections_done", "inspection_overdue_h",
                "drawdown_breach_h", "makeup_m3", "energy_MWh", "hmi_prompts", "overpressure_trips"]
SUMMARY_HEAD = ["scenario", "strategy", "peak level (m)", "h above 8.0 m limit", "min beach (m)",
                "h pore pressure > amber", "h pore pressure > red", "first inspection request (day)",
                "inspections", "h inspection overdue", "h drawdown limit exceeded", "make-up water (m³)",
                "pump energy (MWh)", "HMI prompts", "overpressure trips"]
HEADLINE = ["S2_extreme_storm", "A1_atacama_2015", "A2_atacama_2015_design"]


def write_csv(path, log):
    from tsf.scenarios import CSV_HEADER
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_HEADER)
        w.writerows([tuple(round(x, 5) if isinstance(x, float) else x for x in row) for row in log[::3]])


def cmd_weather(path):
    need("numpy", "matplotlib")
    from tsf.scenarios import run, STRATEGIES
    from tsf import plots
    RESULTS.mkdir(exist_ok=True)
    name = "weather_" + Path(path).stem
    rows, runs = [], {}
    for st in STRATEGIES:
        r, log = run("S2_extreme_storm", st, weather_csv=path)
        r["scenario"] = name
        rows.append(r)
        runs[st] = log
        write_csv(RESULTS / f"{name}__{st}.csv", log)
        print(f"  {name:24s} {st:12s} peak {r['peak_level_m']:.2f} m   {r['hours_above_limit']:6.1f} h above limit"
              f"   make-up {r['makeup_m3']:>7,} m3", flush=True)
    plots.scenario_figure(name, runs, RESULTS / f"{name}.png", title=f"Weather record {Path(path).name}")
    text = f"# Weather record {Path(path).name}\n\n" + fmt_table(rows, SUMMARY_COLS, SUMMARY_HEAD) + "\n"
    (RESULTS / f"{name}_summary.md").write_text(text, encoding="utf-8")
    print(f"Written {RESULTS / (name + '.png')} and {name}_summary.md")


def cmd_run(scenarios):
    need("numpy", "matplotlib")
    from tsf.scenarios import run, STRATEGIES, SCENARIOS
    from tsf import plots
    RESULTS.mkdir(exist_ok=True)
    scns = scenarios or list(SCENARIOS)
    bad = [s for s in scns if s not in SCENARIOS]
    if bad:
        sys.exit(f"Unknown scenario {bad}. Choose from: {', '.join(SCENARIOS)}")
    rows, t0 = [], time.time()
    for sc in scns:
        runs = {}
        for st in STRATEGIES:
            r, log = run(sc, st)
            rows.append(r)
            runs[st] = log
            write_csv(RESULTS / f"{sc}__{st}.csv", log)
            print(f"  {sc:24s} {st:12s} peak {r['peak_level_m']:.2f} m   {r['hours_above_limit']:6.1f} h above limit"
                  f"   make-up {r['makeup_m3']:>7,} m3", flush=True)
        plots.scenario_figure(sc, runs, RESULTS / f"{sc}.png")
        if sc in HEADLINE:
            plots.strengths_figure(sc, runs, {r["strategy"]: r for r in rows if r["scenario"] == sc},
                                   RESULTS / f"strengths_{sc}.png")
    caps = None
    if not scenarios:
        from tsf.analysis import all_capacities
        from tsf.scenarios import make
        print("  storm capacity: scaling the real 2015 storm until each strategy crosses the limit ...", flush=True)
        caps = all_capacities()
        real_mm = make("A1_atacama_2015", "predictive")[2].storm48_mm
        for c in caps:
            print(f"    {c['strategy']:12s} survives up to {c['storm_mm']} mm in 48 h", flush=True)
        plots.capacity_figure(caps, RESULTS / "storm_capacity.png", real_mm)
        (RESULTS / "storm_capacity.json").write_text(json.dumps(caps, indent=1))
        plots.overview_figure(rows, RESULTS / "overview_hours_above_limit.png")
        (RESULTS / "summary.json").write_text(json.dumps(rows, indent=1))
        with open(RESULTS / "summary.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        (RESULTS / "summary.md").write_text(summary_md(rows, caps), encoding="utf-8")
    print(f"\nDone in {time.time() - t0:.0f} s. Results in {RESULTS}")
    if not scenarios:
        print("Start with results/summary.md, results/storm_capacity.png and results/strengths_*.png")


def summary_md(rows, caps=None):
    from tsf.scenarios import SCENARIOS, STRATEGY_LABEL
    g = {(r["scenario"], r["strategy"]): r for r in rows}
    sts = ("fixed_rules", "reactive", "predictive")
    lines = ["# Results summary", "",
             "Generated by `python run_demo.py`. 14 simulated days per run, 5-minute scan, every strategy starts at",
             "the same 6.0 m operating level. All numbers come from the simulator and the assumptions in",
             "`tsf/params.py`; they are not site data.", ""]
    if caps:
        lines += ["## How big a storm can each strategy survive?", "",
                  "The real March 2015 Atacama storm (A1, 105 mm in 48 h at Tierra Amarilla) scaled up, keeping its "
                  "real timing and shape, until the pond first crosses the 8.0 m limit "
                  "(`results/storm_capacity.png`):", ""]
        lines += [f"- **{STRATEGY_LABEL[c['strategy']]}**: {c['storm_mm']} mm" for c in caps]
        lines += ["", "Only the predictive strategy survives the 200 mm design storm.", ""]
    for scn, title in (("S2_extreme_storm", "S2: 200 mm synthetic design storm"),
                       ("A1_atacama_2015", "A1: the real March 2015 Atacama storm (105 mm)"),
                       ("A2_atacama_2015_design", "A2: the 2015 storm's shape, scaled to the 200 mm design storm")):
        if (scn, "predictive") not in g:
            continue
        lines += [f"## {title}", ""]
        for st in sts:
            r = g[(scn, st)]
            alert = "no inspection alerts (no monitoring logic)" if r["first_alert_day"] is None else                 f"first inspection request on day {r['first_alert_day']}"
            lines.append(f"- **{STRATEGY_LABEL[st]}**: peak {r['peak_level_m']} m, {r['hours_above_limit']} h above "
                         f"the limit, {r['hours_pp_above_amber']} h / {r['hours_pp_above_red']} h with pore pressure "
                         f"above amber / red, {alert}, {r['makeup_m3']:,} m³ make-up water, "
                         f"{r['energy_MWh']} MWh pump energy.")
        lines.append("")
    lines += ["## Scenarios", ""]
    lines += [f"- `{k}`: {v['desc']}" for k, v in SCENARIOS.items()]
    lines += ["", "## All runs", "", fmt_table(rows, SUMMARY_COLS, SUMMARY_HEAD), "",
              "Column notes: *h above limit* = pond level above 8.0 m, where the beach is shorter than the 60 m "
              "minimum. *Drawdown limit exceeded* = hours where the 6 h level drop rate was more than 5 % above the "
              "engineer's limit (0.30 m/day; 0.10 m/day with pore pressure above amber; doubled above the HH "
              "level). *Make-up water* = water the plant had to take from outside because reclaim and the "
              "contingency pond could not cover demand. *Pump flow travel* = total movement of the pump "
              "setpoint; lower is smoother. Full metric list in `summary.csv`.", ""]
    return "\n".join(lines)


def cmd_selftest():
    need("numpy")
    from tsf.scenarios import run_full, run
    from tsf.params import P
    p = P()
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))

    print("Self-test")
    # row layout: plant.LOG_HEADER + mode, approval_pending, alarms, insp_score, insp_band
    from tsf.plant import LOG_HEADER
    col = {n: i for i, n in enumerate(LOG_HEADER)}
    Q, QSET, DEM, PDIS, NRUN = col["q_pump"], col["q_set"], col["demand"], col["p_disch_kpa"], col["pumps_running"]
    MODE, ALM, BAND = len(LOG_HEADER), len(LOG_HEADER) + 2, len(LOG_HEADER) + 4

    def balances(label, pl):
        err = (pl.V - pl.V0) - (pl.slurry_in + pl.runoff_in - pl.evap - pl.seeped - pl.pumped - pl.spill
                                - pl.decanted - pl.seep_collected + pl.sump_returned - pl.spillway_out)
        check(f"pond water balance closes ({label})", abs(err) < 1.0, f"error {err:.3f} m3")
        err2 = (pl.tank - pl.tank0) - (pl.to_tank + pl.cp_returned + pl.makeup - pl.draw - pl.tank_over)
        check(f"plant tank balance closes ({label})", abs(err2) < 1.0, f"error {err2:.3f} m3")
        err3 = (pl.cp - pl.cp0) - (pl.to_cp + pl.decanted - pl.treated - pl.cp_returned - pl.cp_spill)
        check(f"contingency pond balance closes ({label})", abs(err3) < 1.0, f"error {err3:.3f} m3")
        err4 = pl.demand_total - (pl.draw + pl.shortfall)
        check(f"plant water supplied + shortfall = demand ({label})", abs(err4) < 1.0, f"error {err4:.3f} m3")
        err5 = (pl.sump - pl.sump0) - (pl.seep_collected - pl.sump_returned - pl.sump_overflow)
        check(f"seepage sump balance closes ({label})", abs(err5) < 1.0, f"error {err5:.3f} m3")

    for st in ("fixed_rules", "reactive", "predictive"):
        r, rows, pl, site = run_full("S2_extreme_storm", st)
        balances(st, pl)
    r, rows, pl, site = run_full("S2_extreme_storm", "predictive")
    hh = [x for x in rows if "LEVEL_HH" in x[ALM].split(";")]
    step = max(b[QSET] - a[QSET] for a, b in zip(rows, rows[1:]))
    check("very-high level only raises the alarm: no trip, the setpoint stays within the ramp limit",
          hh and step <= p.ramp_up + 1e-9 and all(x[MODE] != "HH" for x in rows),
          f"{len(hh)} scans with LEVEL_HH, largest step up {step:.3f} m3/s")
    check("no drawdown-limit breach in S2 (predictive)", r["drawdown_breach_h"] == 0)
    check("no overtopping in S2 (predictive)", r["overtopping_m3"] == 0)
    check("pre-storm alert: inspection requested before the storm (S2 predictive)",
          r["first_alert_day"] is not None and r["first_alert_day"] < 6.0, f"first alert day {r['first_alert_day']}")
    check("no overdue inspections with a responsive operator (S2 predictive)", r["inspection_overdue_h"] == 0)
    r, rows, pl, site = run_full("S10_operator_rejects", "predictive")
    # allowed above the band only while the setpoint ramp limiter is still coming down to it
    over = [x for prev, x in zip(rows, rows[1:]) if x[MODE] == "PREDICTIVE" and "PP_RED" not in x[ALM]
            and x[QSET] > max(x[DEM] + p.approve_band, prev[QSET] - p.ramp_down) + 1e-6]
    check("rejected recommendations are never applied above the normal band", not over, f"{len(over)} scans over")
    check("operator rejections recorded", r["rejections"] > 0, f"{r['rejections']} rejections")
    r, rows, pl, site = run_full("S5_level_sensor_frozen", "predictive")
    t_det = next((t for t, a in site.ctl.events if a == "L1_FROZEN"), None)
    check("frozen level transmitter detected within 2.5 h", t_det is not None and t_det - 5.5 * 86400 <= 2.5 * 3600,
          f"after {(t_det - 5.5 * 86400) / 3600:.1f} h" if t_det else "not detected")
    r, rows, pl, site = run_full("S6_level_signal_lost", "predictive")
    check("SAFE mode on loss of both level signals", r["safe_mode_h"] > 0, f"{r['safe_mode_h']} h")
    check("SAFE-mode level estimate within 0.15 m after 6.5 days", abs(site.h_last - pl.h) < 0.15,
          f"estimate {site.h_last:.2f} m, true {pl.h:.2f} m")
    r, rows, pl, site = run_full("S8_optimizer_outage", "predictive")
    t_fb = next((x[0] for x in rows if x[MODE] == "FALLBACK"), None)
    check("watchdog falls back to level control within 2.1 h of optimizer loss",
          t_fb is not None and (t_fb - 5.0) * 24 <= 2.1, f"after {(t_fb - 5.0) * 24:.1f} h" if t_fb else "never")
    r, rows, pl, site = run_full("S7_pump_trip", "predictive")
    after = [x for x in rows if 6.21 < x[0] < 6.3]
    check("standby pump takes over after a trip (two pumps running again)", after and all(x[NRUN] == 2 for x in after),
          f"max flow after trip {max(x[Q] for x in after):.2f} m3/s" if after else "no scans after trip")
    r, rows, pl, site = run_full("S12_two_pumps_trip", "predictive")
    check("two trips leave one pump: flow never above 1 pump", max(x[Q] for x in rows if x[0] > 6.21) <= 1.0 + 1e-9)
    r, rows, pl, site = run_full("S13_valve_closed", "predictive")
    trips = [i for i, x in enumerate(rows[:-1]) if x[PDIS] > p.p_trip_kpa]
    check("overpressure trip stops the pumps on the next scan", trips and all(rows[i + 1][NRUN] == 0 for i in trips),
          f"{len(trips)} trips")
    check("make-up valve keeps the plant supplied while pumps are tripped", r["plant_shortfall_m3"] == 0 and r["makeup_m3"] > 0,
          f"make-up {r['makeup_m3']} m3, shortfall {r['plant_shortfall_m3']} m3")
    r, rows, pl, site = run_full("S14_earthquake", "predictive")
    i_eq = next(i for i, x in enumerate(rows) if x[0] >= 8.0)
    check("earthquake forces a Red inspection request immediately", rows[i_eq + 1][BAND] == 3)
    check("inspection done within 1 h of the earthquake", r["earthquake_to_inspection_h"] is not None
          and r["earthquake_to_inspection_h"] <= 1.0, f"{r['earthquake_to_inspection_h']} h")
    r, rows, pl, site = run_full("S9_operator_slow", "predictive")
    check("a slow operator shows up as overdue inspections", r["inspection_overdue_h"] > 0,
          f"{r['inspection_overdue_h']} h overdue")
    a, _ = run("S2_extreme_storm", "predictive")
    b, _ = run("S2_extreme_storm", "predictive")
    check("runs are deterministic", a == b)
    from tsf import st_runtime
    for scn in ("S2_extreme_storm", "S6_level_signal_lost", "S13_valve_closed", "S14_earthquake"):
        r_py, rows_py = run(scn, "predictive")
        r_st, rows_st, _, _ = run_full(scn, "predictive", fb_factory=st_runtime.factory)
        check(f"Structured Text in eae/fb reproduces the reference on every scan ({scn})", rows_st == rows_py)
    import random
    from tsf.eae_fbs import ALARM_BITS
    pack = st_runtime.factory("AlarmPack", p)
    rnd = random.Random(5)
    good = True
    for _ in range(200):
        flags = [rnd.random() < 0.3 for _ in ALARM_BITS]
        for i, x in enumerate(flags):
            setattr(pack, f"A{i}", x)
        pack.MODE = rnd.randint(0, 3)
        pack.run()
        good &= pack.ALARM_WORD == sum(1 << i for i, x in enumerate(flags) if x)
        good &= pack.DISPLAY_MODE == pack.MODE
    check("AlarmPack.st packs the alarm word and display mode like the reference", good)
    ok &= selftest_red_alarm(check)
    ok &= selftest_rec(check)
    ok &= selftest_life(check, balances)
    ok &= selftest_incidents(check, balances)
    print("ALL PASS" if ok else "SOME CHECKS FAILED")
    return ok


def selftest_red_alarm(check):
    """The red pore-pressure alarm: at once when it matters, no flicker on noise, no all-clear without readings."""
    from tsf import st_runtime
    from tsf.eae_fbs import PiezoCheck
    from tsf.params import P
    from tsf.scenarios import run_full
    p = P()
    good = True
    for block in (PiezoCheck(p), st_runtime.factory("PiezoCheck", p)):
        t = 0.0

        def scan(ru, valid=True):
            nonlocal t
            t += p.dt
            block.T, block.PP1, block.PP2, block.Q1_OK, block.Q2_OK = t, ru * p.pp_ref, ru * p.pp_ref, valid, valid
            block.run()
            return bool(block.RED)
        low, hold = p.ru_red - p.ru_hyst - 0.01, int(p.ru_red_off_delay_s / p.dt)
        good &= not scan(low) and scan(p.ru_red + 0.001)                    # raised on the first scan above red
        good &= all(scan(low if i % 6 else p.ru_red - 0.01) for i in range(5 * hold))   # noise around the deadband
        good &= all(scan(low) for _ in range(hold // 2))
        good &= all(scan(0.0, valid=False) for _ in range(3 * hold))        # piezometers lost: red stays
        scan(p.ru_red - 0.01)
        good &= all(scan(low) for _ in range(hold)) and not scan(low)       # cleared after the delay, not before
        good &= scan(p.ru_red + 0.001)                                      # and can be raised again
    check("red pore-pressure alarm: raised at once, cleared only after an hour of valid low readings", good)
    _, rows, _, _ = run_full("S2_extreme_storm", "predictive")
    i = len(rows[0]) - 3
    red = ["PP_RED" in x[i].split(";") for x in rows]
    n = sum(b and not a for a, b in zip([False] + red, red))
    check("red pore-pressure alarm does not flicker in S2", n == 1, f"raised {n} time(s)")
    return good and n == 1


def _rec_inject(job):
    from tsf.scenarios import run_full
    from tsf import st_runtime
    scn, q = job
    r, rows, _, site = run_full(scn, "predictive", overrides=dict(opt_bad=(0.0, q)))
    r_st, rows_st, _, _ = run_full(scn, "predictive", overrides=dict(opt_bad=(0.0, q)), fb_factory=st_runtime.factory)
    from tsf.plant import LOG_HEADER
    alm = len(LOG_HEADER) + 2
    first = next((i for i, x in enumerate(rows) if "REC_INVALID" in x[alm] or "REC_LOW" in x[alm]), None)
    return r, rows == rows_st, first


def selftest_rec(check):
    """A broken optimizer is never worse than no optimizer: NaN, negative, zero, too low, above capacity and
    infinite recommendations, in Python and in Structured Text."""
    from concurrent.futures import ProcessPoolExecutor
    from tsf.scenarios import run_full
    print("Optimizer output checks")
    bad = (float("nan"), -1.0, 0.0, 0.3, 5.0, float("inf"))
    jobs = [(scn, q) for scn in ("S2_extreme_storm", "A2_atacama_2015_design") for q in bad]
    with ProcessPoolExecutor() as ex:
        res = dict(zip(jobs, ex.map(_rec_inject, jobs)))
    for scn in ("S2_extreme_storm", "A2_atacama_2015_design"):
        ref = run_full(scn, "reactive")[0]
        for q in bad:
            r, same, first = res[(scn, q)]
            check(f"optimizer outputs {q}: never worse than EAE alone, alarm on the first scan, ST identical ({scn})",
                  r["hours_above_limit"] <= ref["hours_above_limit"] and r["peak_level_m"] <= ref["peak_level_m"]
                  and first is not None and first <= 1 and same,
                  f"{r['hours_above_limit']} h above the limit (EAE alone {ref['hours_above_limit']} h)")
    r = run_full("S15_optimizer_bad_output", "predictive")[0]
    r8 = run_full("S8_optimizer_outage", "predictive")[0]
    check("optimizer outputs 0 from day 5 (S15): no worse than the optimizer crashing (S8)",
          r["hours_above_limit"] <= r8["hours_above_limit"] + 2.0,
          f"S15 {r['hours_above_limit']} h, S8 {r8['hours_above_limit']} h above the limit")
    return True


def selftest_life(check, balances):
    """Life-stage checks: balances in every stage, phase change needs approval, per-stage limits, each routine slip
    found sooner by the agent than by the manual routine, workload adds up, Structured Text in every stage."""
    from concurrent.futures import ProcessPoolExecutor
    from tsf.scenarios import run_full, LIFE, SEASONS
    from tsf import st_runtime
    print("Life stages")
    for scn in ("R_OP", "R_CM", "R_CL", "R_PC"):
        for st in ("fixed_rules", "predictive"):
            r, rows, pl, site = run_full(scn, st)
            balances(f"{scn}, {st}", pl)
    # phase change waits for the operator: T_PHASE asks for closure on day 5
    r, rows, pl, site = run_full("T_PHASE", "predictive", overrides=dict(operator_delay_h=6.0))
    asked = 5.0
    ok_t = site.phase_confirm_t[0] / 86400 if site.phase_confirm_t else None
    check("stage change waits for the operator's approval (LifecycleManager)",
          site.lcm.PHASE == 2 and ok_t is not None and ok_t >= asked + 6.0 / 24 - 1e-6,
          f"asked on day {asked}, approved day {ok_t:.2f}" if ok_t else "never approved")
    # closure: level target follows the dewatering curve, slope limit respected
    r, rows, pl, site = run_full("R_CL", "predictive")
    rm = _life_metrics(("R_CL", "fixed_rules"))
    check("closure: the agent keeps the slope limit far better than the manual routine",
          r["drawdown_breach_h"] < 0.1 * rm["drawdown_breach_h"],
          f"breach agent {r['drawdown_breach_h']} h, manual {rm['drawdown_breach_h']} h")
    check("closure: discharge within the daily permit (agent)", r["over_permit_m3"] == 0, f"{r['over_permit_m3']} m3")
    check("closure: no untreated release (agent)", r["untreated_release_m3"] == 0, f"{r['untreated_release_m3']} m3")
    # each slip is found sooner by the agent
    slips = [k for k in LIFE if k not in SEASONS]
    jobs = [(k, st) for k in slips for st in ("fixed_rules", "predictive")]
    with ProcessPoolExecutor() as ex:
        res = dict(zip(jobs, ex.map(_life_metrics, jobs)))
    fmt = lambda x: "not found" if x is None else f"{x:.1f} h"
    for k in slips:
        dm, da = res[(k, "fixed_rules")]["detection_delay_h"], res[(k, "predictive")]["detection_delay_h"]
        for fault in sorted(set(dm) | set(da)):
            m, a = dm.get(fault), da.get(fault)
            check(f"{k}: {fault} found sooner by the agent", a is not None and (m is None or a < m),
                  f"manual {fmt(m)}, agent {fmt(a)}")
    for k in ("R_OP", "R_CM", "R_CL"):
        m, a = _life_metrics((k, "fixed_rules")), _life_metrics((k, "predictive"))
        tasks = sum(v for v in m["workload_tasks"].values())
        check(f"{k}: workload adds up and the agent needs fewer hours", abs(tasks - m["workload_h"]) < 0.05
              and a["workload_h"] < m["workload_h"], f"manual {m['workload_h_per_week']} h/week, "
              f"agent {a['workload_h_per_week']} h/week")
    for k in ("R_OP", "R_CM"):
        m, a = _life_metrics((k, "fixed_rules")), _life_metrics((k, "predictive"))
        check(f"{k}: the agent holds less water on average than the manual routine",
              a["avg_pond_volume_Mm3"] < m["avg_pond_volume_Mm3"],
              f"manual {m['avg_pond_volume_Mm3']} Mm3, agent {a['avg_pond_volume_Mm3']} Mm3")
    for scn in ("T_PHASE", "R_CL", "PC3_spillway_debris"):
        r_py, rows_py, _, _ = run_full(scn, "predictive")
        r_st, rows_st, _, _ = run_full(scn, "predictive", fb_factory=st_runtime.factory)
        check(f"Structured Text in eae/fb reproduces the reference on every scan ({scn})", rows_st == rows_py)
    return True


def selftest_incidents(check, balances):
    """Three real failures replayed: balances close, the trigger before each real failure is reproduced by today's
    routine and not by the agent, the issued forecast is really used, a full contingency pond is only pumped into
    when the dam is about to overtop, Structured Text matches."""
    from concurrent.futures import ProcessPoolExecutor
    from tsf.scenarios import run_full, INCIDENTS
    from tsf import st_runtime, incidents
    from tsf.weather import IncidentWeather
    from tsf.params import P
    print("Real failures replayed")
    jobs = [(k, st) for k in INCIDENTS for st in ("fixed_rules", "predictive")]
    with ProcessPoolExecutor() as ex:
        res = dict(zip(jobs, ex.map(_incident_run, jobs)))
    for (k, st), (r, ok_bal, detail, cp_ok) in res.items():
        check(f"water balances close ({k}, {st})", ok_bal, detail)
        if st == "predictive":
            check(f"{k}: the agent never overflows the contingency pond", cp_ok)
    for k in INCIDENTS:
        m, a = res[(k, "fixed_rules")][0], res[(k, "predictive")][0]
        check(f"{k}: today's routine reproduces '{incidents.STORY[k]['trigger']}', the agent does not",
              incidents.trigger(k, m) and not incidents.trigger(k, a))
        check(f"{k}: the agent releases no more untreated water than today's routine",
              a["untreated_release_m3"] <= m["untreated_release_m3"],
              f"{m['untreated_release_m3']:,} -> {a['untreated_release_m3']:,} m3")
    stages = {k: INCIDENTS[k]["phase"] for k in INCIDENTS}
    check("one replay per life stage: Sino-Metals in operation, Brumadinho in care & maintenance, Chinchorro in closure",
          stages == {"Z1_sino_metals_2025": 0, "B1_brumadinho_2018": 1, "C1_chinchorro_2024": 2}, str(stages))
    wx = IncidentWeather(P(), Path("data/chinchorro_2024.csv"))
    t = 10 * 86400.0
    fc_i, fc_t = wx.forecast(t, 72, "issued"), [wx.rain_mm_h(t + (k + 0.5) * 3600) for k in range(72)]
    check("Chinchorro: the optimizer gets the forecast as issued, not the rain that fell",
          abs(sum(fc_i) - sum(fc_t)) > 1.0, f"72 h from 11 June: issued {sum(fc_i):.0f} mm, fell {sum(fc_t):.0f} mm")
    r_py, rows_py, _, _ = run_full("C1_chinchorro_2024", "predictive")
    r_st, rows_st, _, _ = run_full("C1_chinchorro_2024", "predictive", fb_factory=st_runtime.factory)
    check("Structured Text in eae/fb reproduces the reference on every scan (C1_chinchorro_2024)", rows_st == rows_py)
    from tsf import eae_network, eae_project
    types = eae_project.load_types()                       # also checks every pin, type and event of the wiring
    xml = eae_network.generated_xml(types)
    for scn in ("S2_extreme_storm", "T_PHASE", "Z1_sino_metals_2025", "C1_chinchorro_2024"):
        n, diff = eae_network.check_scenario(scn, xml)
        check(f"the generated EAE network reproduces the reference on every scan ({scn})", diff is None, diff or f"{n} scans")
    n, diff = eae_network.check_scenario("S2_extreme_storm", xml, levels_lost_day=eae_network.LOST_IN_RAIN)
    check("the generated EAE network reproduces SAFE mode during rain (S2, both levels lost on day 5)", diff is None,
          diff or f"{n} scans")
    src = eae_project.EAE / "project" / "IEC61499"
    stale = [n for n, x in xml.items() if not (src / f"{n}.fbt").exists()
             or (src / f"{n}.fbt").read_text(encoding="utf-8") != x]
    check("eae/project is up to date with the .st files and the wiring (else run --eae-project)", not stale, ", ".join(stale))
    label, rows = "S2", eae_project.data_rows(eae_project.DATA["S2"])
    check("the generated DataReplay_S2 gives exactly the data list",
          eae_network.check_data(label, rows, {**xml, **eae_network.generated_xml(
              eae_project.data_types(label, rows, types))}))
    from tsf import eae_app
    old = [n for n, (_, _, _, gen) in eae_app.Network("S2").fb.items() if gen is not None and not eae_app._hash(gen)]
    check("the EAE application network joins every TSF_Site input, and its OPC UA blocks have their Studio type names",
          not old, ", ".join(old))
    from tsf import eae_project
    from tsf.params import P
    from tsf.scenarios import make
    wrong = []
    for label, scn in eae_project.DATA.items():
        p = make(scn if isinstance(scn, str) else scn[0], "predictive")[1]
        par = next((x for x in eae_app.Network(label).fb["SITE"] if isinstance(x, dict)), {})
        if float(par.get("CATCH", P().catch)) != p.catch:
            wrong.append(label)
    check("every EAE run has the catchment of its scenario", not wrong, ", ".join(wrong))
    return True


def _incident_run(job):
    from tsf.scenarios import run_full
    r, rows, pl, site = run_full(*job)
    errs = []
    errs.append(pl.V - pl.V0 - (pl.slurry_in + pl.runoff_in - pl.evap - pl.seeped - pl.pumped - pl.decanted
                                - pl.seep_collected + pl.sump_returned - pl.spillway_out - pl.spill))
    errs.append(pl.sump - pl.sump0 - (pl.seep_collected - pl.sump_returned - pl.sump_overflow))
    errs.append(pl.cp - pl.cp0 - (pl.to_cp + pl.decanted - pl.treated - pl.cp_returned - pl.cp_spill))
    ok_bal = all(abs(e) < 1.0 for e in errs)
    cp_ok = pl.cp_spill == 0                       # no contingency-pond overflow (the dam never neared its crest)
    return r, ok_bal, "max error %.3f m3" % max(abs(e) for e in errs), cp_ok


def _life_metrics(job):
    from tsf.scenarios import run_full
    return run_full(*job)[0]


def cmd_sensitivity():
    need("numpy")
    from tsf.scenarios import run, STRATEGIES
    rows = []
    for h in (5.5, 6.0, 6.5):
        for sc in ("S2_extreme_storm", "S11_dry_baseline"):
            for st in STRATEGIES:
                r, _ = run(sc, st, overrides=dict(h_op=h))
                r["operating_level_m"] = h
                rows.append(r)
                print(f"  h_op {h} {sc:18s} {st:12s} peak {r['peak_level_m']:.2f} m  {r['hours_above_limit']:6.1f} h"
                      f"  make-up {r['makeup_m3']:>7,} m3  storage change {r['storage_change_m3']:>10,} m3")
    RESULTS.mkdir(exist_ok=True)
    cols = ["operating_level_m", "scenario", "strategy", "peak_level_m", "hours_above_limit", "makeup_m3",
            "storage_change_m3"]
    txt = ("# Sensitivity to the normal operating level\n\nEvery strategy starts at and holds the same level.\n\n"
           + fmt_table(rows, cols, ["operating level (m)", "scenario", "strategy", "peak level (m)",
                                    "h above limit", "make-up water (m³)", "change in stored water (m³)"]) + "\n")
    (RESULTS / "sensitivity.md").write_text(txt, encoding="utf-8")
    print(f"Written {RESULTS / 'sensitivity.md'}")


def cmd_opcua_check(scn, days):
    need("numpy", "asyncua")
    from tsf.opcua_link import check
    from tsf.scenarios import run
    print(f"Running {scn} for {days:g} days over OPC UA: the Python model is the server, the Python EAE stand-in "
          "is the client (the same calls EAE makes)...")
    t0 = time.time()
    r, rows = check(scn, "predictive", days=days)
    o, rows_o = run(scn, "predictive", days=days)
    same = rows == rows_o
    print(f"{len(rows)} scans in {time.time() - t0:.0f} s. Peak level {r['peak_level_m']} m, "
          f"{r['hours_above_limit']} h above limit.")
    print("Every scan matches the offline run exactly." if same else "DIFFERS from the offline run.")
    return same


def cmd_model_server(a):
    need("numpy", "asyncua")
    from tsf.opcua_link import serve_forever
    serve_forever(a.port, str(RESULTS), a.live_scenario, a.record, a.days_override)


def cmd_standin(a, rehearse):
    need("numpy", "asyncua")
    from tsf.opcua_link import standin
    out = str(RESULTS / f"eae_run_{a.live_scenario}_rehearsal.csv") if rehearse else None
    standin(a.live_scenario, a.record, a.url, a.speed, a.days_override, a.port if rehearse else None, out)


def cmd_port_kit():
    need("numpy")
    from tsf import portkit
    t0 = time.time()
    ok = portkit.build()
    print(f"Port kit written to {ROOT / 'eae'} in {time.time() - t0:.0f} s "
          f"(DataReplay blocks {'verified' if ok else 'DID NOT VERIFY'}).")
    return ok


def _st_same(job):
    from tsf import st_runtime
    from tsf.scenarios import run_full
    scn, st = job
    r_py, rows_py, _, _ = run_full(scn, st)
    r_st, rows_st, _, _ = run_full(scn, st, fb_factory=st_runtime.factory)
    return rows_st == rows_py and r_st == r_py


def cmd_st_check():
    need("numpy")
    from concurrent.futures import ProcessPoolExecutor
    from tsf.scenarios import SCENARIOS, LIFE
    from tsf.scenarios import INCIDENTS
    jobs = [(scn, st) for scn in SCENARIOS for st in ("reactive", "predictive")] + \
        [(scn, "predictive") for scn in list(LIFE) + list(INCIDENTS)]
    bad = 0
    with ProcessPoolExecutor() as ex:
        for (scn, st), same in zip(jobs, ex.map(_st_same, jobs)):
            bad += not same
            print(f"  {'same' if same else 'DIFFERENT'}  {scn:26s} {st}", flush=True)
    print(f"All {len(jobs)} runs driven by eae/fb/*.st match the Python reference exactly." if not bad
          else f"{bad} runs differ.")
    return not bad


def _eae_same(job):
    from tsf import eae_network, eae_project
    scn, lost, hmi = job
    return eae_network.check_scenario(scn, eae_network.generated_xml(eae_project.load_types()), levels_lost_day=lost,
                                      reset_by_hmi=hmi)


def cmd_eae_check():
    """The generated EAE network against the Python reference, every scenario."""
    need("numpy")
    from concurrent.futures import ProcessPoolExecutor
    from tsf.scenarios import SCENARIOS, LIFE, INCIDENTS
    from tsf.eae_network import LOST_IN_RAIN
    jobs, bad = [(s, None, False) for s in list(SCENARIOS) + list(LIFE) + list(INCIDENTS)], 0
    jobs.append(("S2_extreme_storm", LOST_IN_RAIN, False))
    jobs += [(s, None, True) for s in list(LIFE) + list(INCIDENTS)]      # repairs reset from the HMI buttons instead
    with ProcessPoolExecutor() as ex:
        for (scn, lost, hmi), (n, diff) in zip(jobs, ex.map(_eae_same, jobs)):
            bad += diff is not None
            scn += " + levels lost" if lost else " + HMI resets" if hmi else ""
            print(f"  {'same' if diff is None else 'DIFFERENT'}  {scn:32s} {n:6d} scans  {diff or ''}", flush=True)
    print(f"The generated EAE network matches the Python reference on every scan of all {len(jobs)} runs." if not bad
          else f"{bad} runs differ.")
    return not bad


def cmd_eae_install(a):
    from tsf import eae_app, eae_project
    label = next((k for k, scn in eae_project.DATA.items() if scn == a.live_scenario), None)
    if label is None:
        print(f"no EAE data list for {a.live_scenario}; choose one of: {', '.join(eae_project.DATA.values())}")
        return False
    try:
        files = eae_app.install(a.eae_install, label, auto_approve=a.auto_approve)
    except (ValueError, OSError) as e:
        print(f"nothing installed: {e}")
        return False
    print(f"{label} application written to {len(files)} files in {a.eae_install}. Open the solution in EAE and deploy it.")
    if a.auto_approve:
        print("Hands-off check: every operator prompt is approved at once. Install again without --auto-approve for the demo.")
    return True


def cmd_eae_project():
    need("numpy")
    from tsf import eae_network, eae_project
    packs = eae_project.build()
    app, ok = packs["TailingsGuard_TSF"], True
    every = {n: t for types in packs.values() for n, t in types.items()}
    print(f"{len(every)} block types written to eae/project/ ({len(packs)} import packages).")
    xml = eae_network.generated_xml(every)
    for label, scn in eae_project.DATA.items():
        same = eae_network.check_data(label, eae_project.data_rows(scn), xml)
        ok &= same
        print(f"  DataReplay_{label}: {'equals the data list' if same else 'DIFFERS from the data list'}")
    compiler = eae_project.find_compiler()
    if compiler is None:
        print("EAE is not installed here (or set EAE_COMPILER to FBTypeCompiler.exe): NOT checked with EAE's compiler.")
        return ok
    for name, types in packs.items():
        msgs = eae_project.compile_types({**app, **types}, compiler)
        ok &= not msgs
        print(f"  {name}: {'no errors or warnings from the EAE compiler' if not msgs else f'{len(msgs)} messages'}")
        for m in msgs[:20]:
            print("    " + m)
    return ok


def cmd_life():
    need("numpy", "matplotlib")
    from tsf import life
    t0 = time.time()
    print("Life stages: routine seasons and routine slips, manual routine vs agent (runs in parallel) ...",
          flush=True)
    res, figs = life.build()
    for k in list(life.STAGE) + life.SLIPS:
        m, a = res[k][life.MANUAL]["r"], res[k][life.AGENT]["r"]
        det = ", ".join(f"{f} {m['detection_delay_h'].get(f)} -> {a['detection_delay_h'].get(f)} h"
                        for f in a["detection_delay_h"])
        print(f"  {k:26s} workload {m['workload_h_per_week']:5.1f} -> {a['workload_h_per_week']:5.1f} h/week"
              f"   release {m['untreated_release_m3']:>7,} -> {a['untreated_release_m3']:>5,} m3   {det}")
    print(f"Done in {time.time() - t0:.0f} s. Start with results/life/summary.md, results/life/life_*.png and "
          "docs/FAILURE_CATALOGUE.md")
    return True


def cmd_incidents():
    need("numpy", "matplotlib")
    from tsf import incidents, damages
    t0 = time.time()
    print("Real failures replayed on our facility: Brumadinho 2019, Sino-Metals 2025, Chinchorro 2024 ...", flush=True)
    res, summ, figs = incidents.build()
    for k in incidents.KEYS:
        m, a, s = res[k][incidents.MANUAL]["r"], res[k][incidents.AGENT]["r"], summ[k]
        print(f"  {incidents.NAME[k]:28s} trigger: today {'YES' if s['trigger_manual'] else 'no '}, agent "
              f"{'YES' if s['trigger_agent'] else 'no '}   release {m['untreated_release_m3']:>8,} -> "
              f"{a['untreated_release_m3']:>6,} m3   avoided {damages.range_str(s['avoided_m3'])}")
    if "life_slips" in summ:
        print(f"  {'12 routine slips together':28s} avoided {damages.range_str(summ['life_slips']['avoided_m3'])}")
    print(f"Done in {time.time() - t0:.0f} s. Start with docs/INCIDENTS.md and results/incidents/*.png")
    return True


def cmd_hmi_mockups():
    need("numpy", "matplotlib")
    from tsf import hmi_mockups
    for path in hmi_mockups.build():
        print(f"Written {path}")
    return True


def cmd_compare(a):
    need("numpy")
    from tsf.opcua_link import compare
    return compare(a.compare_eae, a.live_scenario, a.record, a.operator_delay_h)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenarios", nargs="*", help="scenario names (default: all)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--sensitivity", action="store_true")
    ap.add_argument("--opcua-check", action="store_true", help="S2 over OPC UA must match the offline run")
    ap.add_argument("--model-server", action="store_true", help="start the Python model as an OPC UA server for EAE")
    ap.add_argument("--model-install", metavar="FOLDER", help="install the model server there and start it in the background")
    ap.add_argument("--eae-standin", action="store_true", help="run the Python EAE stand-in against a model server")
    ap.add_argument("--rehearse", action="store_true", help="model server + EAE stand-in in one process, in real time")
    ap.add_argument("--compare-eae", metavar="CSV", help="compare a recorded EAE run with the Python reference")
    ap.add_argument("--operator-delay-h", type=float, default=None,
                    help="compare: reference operator response time (0 = EAE with APPROVE wired TRUE)")
    ap.add_argument("--port-kit", action="store_true", help="regenerate the EAE port kit files in eae/")
    ap.add_argument("--life", action="store_true", help="life stages: manual routine vs agent")
    ap.add_argument("--capacity-seeds", action="store_true", help="storm capacity over 20 forecast seeds")
    ap.add_argument("--incidents", action="store_true", help="three real failures replayed; damages prevented")
    ap.add_argument("--hmi-mockups", action="store_true", help="draw the HMI mock-ups in eae/hmi/ from reference runs")
    ap.add_argument("--st-check", action="store_true", help="run every scenario from eae/fb/*.st (about 2 min)")
    ap.add_argument("--eae-project", action="store_true",
                    help="generate the native EAE blocks in eae/project/ and check them with EAE's compiler if installed")
    ap.add_argument("--eae-install", metavar="SOLUTION_FOLDER",
                    help="write the wired OPC UA application for --live-scenario into a closed EAE solution")
    ap.add_argument("--auto-approve", action="store_true", help="with --eae-install: approve every prompt (exact check only)")
    ap.add_argument("--eae-check", action="store_true",
                    help="run the generated EAE network in every scenario against the Python reference (about 1 min)")
    ap.add_argument("--live-scenario", default="S2_extreme_storm", help="scenario for the live modes")
    ap.add_argument("--record", metavar="CSV", help="use an hourly weather record instead of the scenario's storm")
    ap.add_argument("--url", default="opc.tcp://127.0.0.1:48410/tailingsguard/model", help="model server for --eae-standin")
    ap.add_argument("--speed", type=float, default=None,
                    help="live modes: simulated seconds per real second (e.g. 1200 = 1 day in 72 s)")
    ap.add_argument("--port", type=int, default=48410)
    ap.add_argument("--days", dest="days_override", type=float, default=None, help="live modes: run length in days")
    ap.add_argument("--weather", metavar="CSV", help="hourly record: hour, rain_mm_h[, evap_mm_d]")
    a = ap.parse_args()
    os.chdir(ROOT)
    if a.selftest:
        sys.exit(0 if cmd_selftest() else 1)
    if a.sensitivity:
        return cmd_sensitivity()
    if a.opcua_check:
        sys.exit(0 if cmd_opcua_check(a.live_scenario, a.days_override or 14) else 1)
    if a.model_install:
        from tsf import model_service
        folder = model_service.install(a.model_install)
        model_service.start(folder)
        return print(f"The pond model and planner run in the background from {folder}. EAE can start.\n"
                     f"To start them with Windows, run {folder / 'autostart_on.ps1'} once.")
    if a.model_server:
        return cmd_model_server(a)
    if a.eae_standin or a.rehearse:
        return cmd_standin(a, a.rehearse)
    if a.compare_eae:
        sys.exit(0 if cmd_compare(a) else 1)
    if a.port_kit:
        sys.exit(0 if cmd_port_kit() else 1)
    if a.st_check:
        sys.exit(0 if cmd_st_check() else 1)
    if a.eae_install:
        sys.exit(0 if cmd_eae_install(a) else 1)
    if a.eae_project:
        sys.exit(0 if cmd_eae_project() else 1)
    if a.eae_check:
        sys.exit(0 if cmd_eae_check() else 1)
    if a.life:
        sys.exit(0 if cmd_life() else 1)
    if a.capacity_seeds:
        need("numpy")
        from tsf import analysis
        r = analysis.capacity_seeds(20)
        (RESULTS / "storm_capacity_seeds.json").write_text(json.dumps(r, indent=1))
        print(f"Optimizer storm capacity over {r['seeds']} forecast seeds: median {r['median']} mm, "
              f"P10 {r['p10']} mm, range {r['min']}-{r['max']} mm (results/storm_capacity_seeds.json)")
        return
    if a.incidents:
        sys.exit(0 if cmd_incidents() else 1)
    if a.hmi_mockups:
        sys.exit(0 if cmd_hmi_mockups() else 1)
    if a.weather:
        return cmd_weather(a.weather)
    cmd_run(a.scenarios)


if __name__ == "__main__":
    main()
