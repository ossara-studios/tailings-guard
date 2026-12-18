"""Scenarios, the closed-loop run, and the evaluation metrics."""
from pathlib import Path

from .params import P
from .weather import Weather, RecordWeather, SeasonWeather, IncidentWeather
from .plant import Faults, LOG_HEADER
from .application import Site
from .model import Model
from .control_room import Operator
from . import datalist

DAY = 86400
DAYS = 14
STRATEGIES = ["fixed_rules", "reactive", "predictive"]
STRATEGY_LABEL = {"fixed_rules": "Manual routine (today)",
                  "reactive": "Reactive level control (EAE)",
                  "predictive": "Predictive (EAE + optimizer)"}

# storm: design storm depth (mm) over 18 h starting on day 6. fc: forecast mode (see weather.py).
SCENARIOS = {
    "S1_design_storm":        dict(storm=120, desc="120 mm design storm, normal forecast"),
    "S2_extreme_storm":       dict(storm=200, desc="200 mm extreme storm, normal forecast (main demo)"),
    "S3_missed_forecast":     dict(storm=200, fc="missed", desc="200 mm storm the forecast misses completely"),
    "S4_late_forecast":       dict(storm=200, fc="shift", shift_h=24, desc="200 mm storm, forecast shows it 24 h late"),
    "S5_level_sensor_frozen": dict(storm=200, faults=dict(l1_stuck=5.5 * DAY), desc="L1 freezes on day 5.5"),
    "S6_level_signal_lost":   dict(storm=200, faults=dict(levels_lost=7.5 * DAY), desc="both level signals lost on day 7.5"),
    "S7_pump_trip":           dict(storm=200, faults=dict(pump_trip=6.2 * DAY), desc="a running pump trips on day 6.2; the standby takes over"),
    "S8_optimizer_outage":    dict(storm=200, opt_dead=5.0 * DAY, desc="optimizer stops on day 5"),
    "S9_operator_slow":       dict(storm=200, op_delay_h=24, desc="operator takes 24 h to answer prompts, alarms and inspection requests"),
    "S10_operator_rejects":   dict(storm=200, op_policy="reject", desc="operator rejects the emergency drawdown"),
    "S11_dry_baseline":       dict(storm=0, desc="no storm, 14 dry days"),
    "S12_two_pumps_trip":     dict(storm=200, faults=dict(pump_trip=6.2 * DAY, pump_trip_n=2), desc="two pumps trip on day 6.2; one pump left"),
    "S13_valve_closed":       dict(storm=200, faults=dict(valve_closed=6.3 * DAY, valve_closed_h=3.0), desc="discharge valve shut for 3 h during the storm: overpressure trip"),
    "S14_earthquake":         dict(storm=200, faults=dict(earthquake=8.0 * DAY, pga_g=0.15), desc="0.15 g earthquake on day 8 with the pond high"),
    "S15_optimizer_bad_output": dict(storm=200, opt_bad=(5.0 * DAY, 0.0), desc="optimizer keeps running but outputs 0 from day 5"),
    "A1_atacama_2015":        dict(storm=0, record="data/atacama_2015_demo.csv",
                                   desc="real March 2015 Atacama storm at Tierra Amarilla (105 mm in 48 h, ERA5 via Open-Meteo)"),
    "A2_atacama_2015_design": dict(storm=0, record="data/atacama_2015_demo.csv", rain_target_mm=200,
                                   desc="the 2015 storm's real timing and shape, scaled to the 200 mm design storm"),
}

# ---- life stages: a routine season per stage, and the "routine slips" catalogue (docs/FAILURE_CATALOGUE.md) ----
# season: days, rain events (day, mm, hours), life-stage plan [(day, phase)], starting pond level
SEASONS = {
    "R_OP": dict(days=30, events=[(5, 35, 12), (14, 60, 18), (23, 30, 10)], phases=[(0, 0)], h0=6.0,
                 desc="operation: a wet month (35, 60 and 30 mm events)"),
    "R_CM": dict(days=60, events=[(10, 40, 12), (35, 70, 18)], phases=[(0, 1)], h0=6.0,
                 desc="care & maintenance: plant stopped, two rain events, crew visits weekly"),
    "R_CL": dict(days=90, events=[(20, 50, 12), (55, 80, 18)], phases=[(0, 2)], h0=6.0,
                 desc="closure: dewatering to 3.5 m at 0.05 m/day, water treated within a 30 000 m3/day permit"),
    "R_PC": dict(days=92, events=[(20, 40, 12), (60, 90, 18)], phases=[(0, 3)], h0=4.8,
                 desc="post-closure: passive spillway, no staff on site, quarterly visit"),
    "T_PHASE": dict(days=20, events=[(12, 40, 12)], phases=[(0, 0), (5, 2)], h0=6.0,
                    desc="the plant stops on day 5 and closure starts: the change of stage needs the operator's OK"),
}
D = DAY
LIFE = {
    # routine seasons, no faults
    "R_OP": dict(season="R_OP"), "R_CM": dict(season="R_CM"), "R_CL": dict(season="R_CL"),
    "R_PC": dict(season="R_PC"), "T_PHASE": dict(season="T_PHASE"),
    # operation
    "OP1_spigot_blocked": dict(season="R_OP", faults=dict(spigot_block=3 * D, spigot_ids=(0,)),
                               desc="a wall spigot blocks on day 3"),
    "OP2_spigots_not_rotated": dict(season="R_OP", slips=dict(skip=dict(spigot_rotation=(9, 30))),
                                    desc="weekly spigot rotation skipped from day 9 (crew busy)"),
    "OP3_sump_pump_fault": dict(season="R_OP", faults=dict(sump_pump_fail=4.875 * D, sump_pump_ids=(0,)),
                                desc="the duty seepage sump pump fails at 21:00 on day 4"),
    "OP4_pressure_creep": dict(season="R_OP", faults=dict(pp_creep=2 * D),
                               desc="a toe drain clogs on day 2: pore pressure in the wall creeps up"),
    "OP5_piping": dict(season="R_OP", faults=dict(piping=5.4 * D),
                       desc="internal erosion starts on day 5.4: seepage and turbidity grow"),
    # care & maintenance
    "CM1_crew_away": dict(season="R_CM", slips=dict(crew_away=(30, 12)), faults=dict(sump_pump_fail=31 * D),
                          desc="crew away days 30-42; the sump pump fails on day 31, 70 mm storm on day 35"),
    "CM2_decant_blocked": dict(season="R_CM", faults=dict(decant_block=11.75 * D),
                               desc="debris blocks 70 % of the decant inlet on day 11.75, half-way between crew visits"),
    # closure
    "CL1_closure_pushed": dict(season="R_CL", overrides=dict(closure_rate=0.25), slips=dict(rush_schedule=True),
                               desc="dewatering schedule pushed to 0.25 m/day (limit 0.15 m/day for the wet slopes); "
                                    "the crew pumps to the schedule, the agent to the slope limit"),
    "CL2_storm_permit": dict(season="R_CL", events=[(20, 120, 18), (55, 80, 18)],
                             desc="120 mm storm during dewatering: contingency pond vs discharge permit"),
    # post-closure
    "PC1_pressure_trend": dict(season="R_PC", faults=dict(pp_creep=10 * D),
                               desc="a drain clogs on day 10, years after closure: slow pore-pressure rise"),
    "PC2_piping": dict(season="R_PC", faults=dict(piping=15 * D, piping_per_day=0.3),
                       desc="internal erosion starts on day 15 with no one on site"),
    "PC3_spillway_debris": dict(season="R_PC", faults=dict(spillway_block=50 * D),
                                desc="debris blocks 85 % of the spillway on day 50, after the quarterly visit; 90 mm storm on day 60"),
}
for _k, _v in LIFE.items():
    _v.setdefault("desc", SEASONS[_v["season"]]["desc"])
LIFE_STRATEGIES = ["fixed_rules", "predictive"]

# ---- three real failures, replayed on this facility (tsf/incidents.py, docs/INCIDENTS.md) ----
# Our generic pond, not the real dams: the real rain before each failure (ERA5, data/fetch_incidents.py) and the
# documented triggers and routine slips. Where a setting had to be chosen to reproduce what happened, it is listed
# under "chosen" and explained in docs/INCIDENTS.md.
INCIDENTS = {
    "B1_brumadinho_2018": dict(
        record="data/brumadinho_2018.csv", phase=1, h0=5.5, overrides=dict(catch=3e6),
        faults=dict(pp_offset_kpa=6.0, pp_creep=60 * D, pp_creep_kpa_d=0.12, decant_block=45 * D,
                    decant_block_frac=1.0),
        slips=dict(interval=dict(data_review=720), unreported=("pp_creep",)),
        repair_h=dict(decant_block=14 * 24, pp_creep=None),
        desc="Brumadinho, 1 Oct 2018 - 25 Jan 2019: idle dam with a high water level in the wall; "
             "dewatering line disconnected from mid-November for two weeks; wet-season pressure rise from December; "
             "piezometers read monthly by hand; readings at emergency level not passed on",
        chosen=dict(catch="small valley: the spring at the back was diverted in 2018 (expert panel)",
                    pp_offset_kpa="wall starts just below the amber level (no internal drainage)",
                    pp_creep_kpa_d="wet-season rise that takes today's routine into red within the record")),
    "Z1_sino_metals_2025": dict(
        record="data/chambishi_2025.csv", phase=0, h0=6.3, cp0=0.95e6, overrides=dict(catch=1.5e6),
        faults=dict(piping=30 * D, piping_per_day=0.5),
        slips=dict(skip=dict(sump_check=(0, 99), data_review=(0, 99), walkover=(0, 99))),
        desc="Sino-Metals Leach Zambia, 1 Jan - 18 Feb 2025: operating in the wet season; internal erosion through "
             "a wall from 31 January; the lower compartment (contingency pond) already 95 % full; no inspection, "
             "maintenance or monitoring records kept",
        chosen=dict(catch="flat Copperbelt site: little catchment beyond the dam itself",
                    cp0="lower compartment with no buffer (reported by Daily Maverick)",
                    piping_per_day="erosion fast enough to exceed both sump pumps within a week")),
    "C1_chinchorro_2024": dict(
        record="data/chinchorro_2024.csv", phase=2, h0=6.5, fc="issued",
        overrides=dict(catch=34e6, crest=9.0, min_free=1.0),
        desc="Chinchorro (Penablanca, Chile), 1-17 June 2024, in closure: frontal storm, 87 mm on 13 June; the "
             "dam overtopped at about 20:00. The agent gets the forecast as it was actually issued",
        chosen=dict(crest="1 m less freeboard than our design dam (crest 9 m; the 8 m level limit is kept)",
                    catch="34 km2 catchment: of the sizes tried (24, 28, 31, 34, 40, 48 km2), the smallest at which "
                          "today's closure routine overtops in the real rain, as the real dam did")),
}
REPAIR_H = dict(spigot_block=8, sump_pump_fail=8, decant_block=24, piping=48, pp_creep=72, spillway_block=24)
FAULT_TYPES = list(REPAIR_H)
ROOT = Path(__file__).resolve().parent.parent


def make(scn, strat, overrides=None, weather_csv=None, fb_factory=None, rain_scale=None):
    if scn in DEMOS:
        assert strat == "predictive" and weather_csv is None and rain_scale is None, f"{scn} is a run of the agent"
        return start_late(*DEMOS[scn], overrides, fb_factory)
    if scn in LIFE:
        return make_life(scn, strat, overrides, fb_factory)
    if scn in INCIDENTS:
        return make_incident(scn, strat, overrides, fb_factory)
    cfg = SCENARIOS[scn]
    ov = dict(overrides or {})
    bad = ov.pop("opt_bad", cfg.get("opt_bad"))      # (t0, q): the optimizer outputs q from t0 on
    seed = ov.pop("fc_seed", 1)                      # random seed of the synthetic forecast error
    p = P(**ov)
    if weather_csv:
        wx = RecordWeather(p, weather_csv)
    elif "record" in cfg:
        kw = dict(rain_scale=rain_scale) if rain_scale is not None else dict(rain_target_mm=cfg.get("rain_target_mm"))
        wx = RecordWeather(p, ROOT / cfg["record"], seed=seed, **kw)
    else:
        wx = Weather(p, storm_mm=cfg["storm"], forecast_shift_h=cfg.get("shift_h", 0.0))
    model = Model(p, wx, Faults(**cfg.get("faults", {})), fc_mode=cfg.get("fc", "normal"),
                  use_optimizer=(strat == "predictive"), opt_dead=cfg.get("opt_dead"), opt_bad=bad)
    op = Operator(cfg.get("op_policy", "approve"), cfg.get("op_delay_h", p.operator_delay_h))
    return cfg, p, wx, model, Site(p, strat, op, fb_factory)


def make_life(scn, strat, overrides=None, fb_factory=None):
    cfg = dict(LIFE[scn])
    sea = SEASONS[cfg["season"]]
    p = P(**{**cfg.get("overrides", {}), **(overrides or {})})
    wx = SeasonWeather(p, sea["days"], cfg.get("events", sea["events"]), sea["phases"])
    model = Model(p, wx, Faults(**cfg.get("faults", {})), use_optimizer=(strat == "predictive"), h0=sea["h0"])
    op = Operator("approve", p.operator_delay_h)
    return cfg, p, wx, model, Site(p, strat, op, fb_factory, slips=cfg.get("slips"))


def make_incident(scn, strat, overrides=None, fb_factory=None):
    """overrides may carry fc_mode to change the forecast the optimizer gets (normal / issued / missed)."""
    cfg = dict(INCIDENTS[scn])
    ov = {**cfg.get("overrides", {}), **(overrides or {})}
    fc = ov.pop("fc_mode", cfg.get("fc", "normal"))
    faults = {**cfg.get("faults", {}), **ov.pop("faults", {})}   # sensitivity runs change a fault's rate
    p = P(**ov)
    wx = IncidentWeather(p, ROOT / cfg["record"], cfg["phase"])
    model = Model(p, wx, Faults(**faults), fc_mode=fc, use_optimizer=(strat == "predictive"),
                  h0=cfg["h0"], cp0=cfg.get("cp0"))
    op = Operator("approve", p.operator_delay_h)
    return cfg, p, wx, model, Site(p, strat, op, fb_factory, slips=cfg.get("slips"))


def run(scn, strat, days=None, overrides=None, weather_csv=None):
    res, rows, _, _ = run_full(scn, strat, days, overrides, weather_csv)
    return res, rows


# Short live demos: (full run, first day, last day). They start just before the story begins, not at day 0. Sino-Metals:
# erosion starts on day 30; Brumadinho: the pressure starts to rise on day 60; Chinchorro: the storm starts on day 12.
DEMOS = {"S2_demo": ("S2_extreme_storm", 2, 14), "T_PHASE_demo": ("T_PHASE", 4, 14.5),
         "Z1_demo": ("Z1_sino_metals_2025", 28, 36), "B1_demo": ("B1_brumadinho_2018", 59, 76.5),
         "C1_demo": ("C1_chinchorro_2024", 9, 16)}


def start_late(scn, day, last, overrides=None, fb_factory=None):
    """A scenario from `day` on, for a short live demo: the agent runs the days before, offline, so the pond, the walls
    and the faults are as they would be then. The control application starts fresh, as EAE does when it is deployed.
    Returns the same as make()."""
    from .devices import Devices
    cfg, p, wx, model, site = make(scn, "predictive", overrides)
    plant, s, rec = model.plant, model.sensors(), model.rec
    crew = Crew(p, plant, site, cfg.get("slips"), cfg.get("repair_h"))
    for ext in datalist.build(wx, round(day * DAY / p.dt), p.dt):
        s["rain"], s["demand"], s["phase"] = ext["rain_mm_h"], ext["demand"], ext.get("phase", 0)
        s["slurry_on"] = ext["slurry"] > 0
        s["VIS_SPILL_DEBRIS"] = plant.spill_blocked > 0
        site.status(s)
        cmd, _ = site.scan(s, rec)
        crew.step(s["t"])
        s, rec = model.step(cmd, ext, site.optimizer_inputs())
    plant.crew = crew                                # jobs already reported stay with the crew
    plant.dev = Devices(p)
    plant.dev.start(wx.ext(plant.t).get("phase", 0))
    plant.q_act = plant.dev.q_pump
    model.s = plant.sensors()
    wx.first, wx.days = len(plant.log), last
    return cfg, p, wx, model, make(scn, "predictive", overrides, fb_factory=fb_factory)[4]


def run_full(scn, strat, days=None, overrides=None, weather_csv=None, fb_factory=None, rain_scale=None):
    """One closed-loop run, in the same order as the live demo: EAE reads the instruments and the latest
    recommendation, runs its application on this step's row of the data list, writes its commands and calls
    a step of the model server (here a direct call instead of OPC UA)."""
    cfg, p, wx, model, site = make(scn, strat, overrides, weather_csv, fb_factory, rain_scale)
    days = days or getattr(wx, "days", DAYS)
    data = datalist.build(wx, int(days * DAY / p.dt), p.dt)
    s, rec = model.sensors(), model.rec
    rows = []
    crew = Crew(p, model.plant, site, cfg.get("slips"), cfg.get("repair_h"))
    for ext in data:
        s["rain"], s["demand"], s["phase"] = ext["rain_mm_h"], ext["demand"], ext.get("phase", 0)  # EAE's data list
        s["slurry_on"] = ext["slurry"] > 0
        s["VIS_SPILL_DEBRIS"] = model.plant.spill_blocked > 0       # what a person on site would see
        site.status(s)
        cmd, info = site.scan(s, rec)
        crew.step(s["t"])
        s, rec = model.step(cmd, ext, site.optimizer_inputs())
        rows.append(model.plant.log[-1] + (info["mode"], int(info["pending"]), ";".join(info["alarms"]),
                                           round(info["score"], 2), info["band"]))
    if scn in DEMOS:                                 # the metrics are for whole runs
        return None, rows, model.plant, site
    return metrics(scn, strat, p, model.plant, site, rows, cfg, crew), rows, model.plant, site


class Crew:
    """People who fix what was found: a fault the strategy has noticed is repaired REPAIR_H hours later (after
    the crew is back if it is away). Same repair times for both strategies; only the noticing differs."""

    def __init__(self, p, plant, site, slips=None, repair_h=None):
        self.p, self.plant, self.site = p, plant, site
        self.slips = slips or {}
        self.repair_h = {**REPAIR_H, **(repair_h or {})}   # None: the crew cannot clear it (only lower the pond)
        before = getattr(plant, "crew", None)            # a run that starts late: jobs from the days before
        self.detect = dict(before.detect) if before else {}   # fault -> time noticed (after it started)
        self.due = dict(before.due) if before else {}    # fault -> repair time
        plant.repair_due = self.due
        self.done = dict(before.done) if before else {}
        self.false_alarms = 0

    def started(self, name, t):
        st = getattr(self.plant.f, name, None)
        return st is not None and t >= st

    def step(self, t):
        for tf, what in self.site.findings():
            if what in self.detect or what in self.done or not self.started(what, tf):
                continue
            if self.site.manual and what in self.slips.get("unreported", ()):
                continue                                   # seen in the data, but never passed on
            self.detect[what] = tf
            start = tf
            away = self.slips.get("crew_away")
            if away is not None and away[0] * DAY <= tf < (away[0] + away[1]) * DAY:
                start = (away[0] + away[1]) * DAY
            if self.repair_h[what] is not None:
                self.due[what] = start + self.repair_h[what] * 3600
            if what in ("piping", "pp_creep") and self.site.manual:
                self.site.routine.reduce = True            # engineer orders the pond lowered
        for what, td in list(self.due.items()):
            if t >= td:
                self.plant.repair(what)
                self.site.repaired(what)
                self.site.routine.work.log(t, self.site.phase, "repair", self.p.wk_repair_h)
                self.done[what] = t
                del self.due[what]



CSV_HEADER = LOG_HEADER + ["mode", "approval_pending", "alarms", "insp_score", "insp_band"]
_IX = {n: i for i, n in enumerate(CSV_HEADER)}
I_LEVEL, I_BEACH, I_RU, I_Q, I_CP, I_TANK, I_BAND = (_IX[k] for k in ("level_m", "beach_m", "ru", "q_pump",
                                                                      "cp_volume_m3", "tank_frac", "insp_band"))
I_ALARMS, I_PHASE, I_VOL = _IX["alarms"], _IX["phase"], _IX["pond_volume_m3"]


def design_mol(p, rows):
    """Maximum operating level the plan sets at each step (the same for every strategy: the design basis)."""
    from .eae_fbs import LifecycleManager
    m = LifecycleManager(p)
    out = []
    for k, r in enumerate(rows):
        m.T, m.PHASE_REQ, m.H, m.CONFIRM = k * p.dt, int(r[I_PHASE]), r[I_LEVEL], True
        m.run()
        out.append(m.MOL)
    return out


def workload(p, site, days, crew=None):
    """People's hours: the routine tasks plus prompts answered, inspections asked for, trip resets."""
    w = site.routine.work
    extra = {}
    if not site.manual:
        extra["approvals"] = (site.ctl.fb.gate.PROMPTS + site.phase_confirms) * p.wk_approval_h
        h_insp = 0.0
        last_trip = -1e18
        for t, band in site.insp_bands:
            if site.phase == 3:                            # post-closure: Yellow reviewed remotely, else a trip
                if band == 1:
                    h_insp += p.wk_remote_review_h
                elif band >= 2:                            # travel once a week; the crew stays for follow-ups
                    h_insp += p.wk_site_visit_h if t - last_trip > 7 * DAY else p.wk_event_insp_h
                    last_trip = t if t - last_trip > 7 * DAY else last_trip
            elif band >= 1:
                h_insp += p.wk_event_insp_h
        extra["agent_inspections"] = h_insp
    extra["trip_resets"] = site.station.TRIPS * p.wk_reset_h
    tasks = w.by_task()
    for k, v in extra.items():
        if v:
            tasks[k] = tasks.get(k, 0.0) + v
    total = sum(tasks.values())
    return round(total, 1), round(total / (days / 7.0), 1), {k: round(v, 1) for k, v in sorted(tasks.items())}


def metrics(scn, strat, p, plant, site, rows, cfg=None, crew=None):
    L = plant.log
    hrs = p.dt / 3600
    w = int(DAY / p.dt)
    # drawdown-limit compliance: level drop rate vs the engineer's limit (0.30 m/day, 0.10 m/day with pore
    # pressure above amber). Above the HH reset level, overtopping risk has priority and the limit is doubled.
    # Judged on 6 h windows against the highest limit that applied anywhere in the window.
    lim = [(p.max_dd_amber if l[I_RU] > p.ru_amber else p.max_dd if l[I_PHASE] < 2 else p.closure_dd)
           * (2 if l[I_LEVEL] > p.h_hh_reset else 1) if l[I_PHASE] < 3 else 1e9 for l in L]   # post-closure: passive
    w6 = int(6 * 3600 / p.dt)
    breach = 0
    for i in range(w6, len(L)):
        rate = (L[i - w6][I_LEVEL] - L[i][I_LEVEL]) * 4
        breach += rate > 1.05 * max(lim[i - w6:i + 1])
    travel = sum(abs(L[i][I_Q] - L[i - 1][I_Q]) for i in range(1, len(L)))
    ctl, st = site.ctl, site.station
    modes = ctl.mode_log
    ev = [e[1] for e in getattr(ctl, "events", [])]

    # inspections (EAE strategies only)
    insp = dict(insp_green_h=None, insp_yellow_h=None, insp_orange_h=None, insp_red_h=None, inspections_done=None,
                inspection_overdue_h=None, first_alert_day=None, first_orange_day=None, lead_time_h=None,
                earthquake_to_inspection_h=None)
    if site.insp is not None:
        bands = [r[I_BAND] for r in rows]
        for b, k in enumerate(["insp_green_h", "insp_yellow_h", "insp_orange_h", "insp_red_h"]):
            insp[k] = round(bands.count(b) * hrs, 1)
        insp["inspections_done"] = site.insp.DONE_COUNT
        insp["inspection_overdue_h"] = round(sum("INSPECTION_OVERDUE" in r[I_ALARMS] for r in rows) * hrs, 1)
        # lead time: from the first Yellow-or-higher alert to the first limit crossing (level or pore pressure red)
        first_alert = next((r[0] for r in rows if r[I_BAND] >= 1), None)
        first_orange = next((r[0] for r in rows if r[I_BAND] >= 2), None)
        crossing = next((l[0] for l in L if l[I_LEVEL] > p.h_max or l[I_RU] > p.ru_red), None)
        if first_alert is not None:
            insp["first_alert_day"] = round(first_alert, 2)
            if crossing is not None:
                insp["lead_time_h"] = round((crossing - first_alert) * 24, 1)
        if first_orange is not None:
            insp["first_orange_day"] = round(first_orange, 2)
        eq = next((r[0] for r in rows if "EARTHQUAKE" in r[I_ALARMS]), None)
        if eq is not None:
            done = next((r[0] for r in rows if r[0] > eq and "EARTHQUAKE" not in r[I_ALARMS]), None)
            if done is not None:
                insp["earthquake_to_inspection_h"] = round((done - eq) * 24, 1)

    supplied = plant.draw
    days = len(L) * p.dt / DAY
    mol = design_mol(p, rows)
    wk_total, wk_week, wk_tasks = workload(p, site, days, crew)
    det = {}
    if crew is not None:
        for name in FAULT_TYPES:
            ts = getattr(plant.f, name, None)
            if ts is not None and ts < days * DAY:
                ts = plant.effect.get(name, ts) if name == "spigot_block" else ts   # from when it mattered
                td = crew.detect.get(name)
                det[name] = round((td - ts) / 3600, 1) if td is not None else None
    life = dict(
        hours_above_mol=round(sum(l[I_LEVEL] > m for l, m in zip(L, mol)) * hrs, 1),
        max_above_mol_m=round(max(l[I_LEVEL] - m for l, m in zip(L, mol)), 2),
        hours_beach_below_target=round(sum(l[I_BEACH] < p.beach_target - p.beach_band for l in L) * hrs, 1),
        avg_pond_volume_Mm3=round(plant.vol_sum / (len(L) * p.dt) / 1e6, 3),
        untreated_release_m3=round(plant.cp_spill + plant.sump_overflow + plant.spill),
        sump_overflow_m3=round(plant.sump_overflow),
        over_permit_m3=round(plant.over_permit),
        treated_m3=round(plant.treated),
        decanted_m3=round(plant.decanted),
        seepage_returned_m3=round(plant.sump_returned),
        spillway_m3=round(plant.spillway_out),
        workload_h=wk_total, workload_h_per_week=wk_week, workload_tasks=wk_tasks,
        detection_delay_h=det,
        final_beach_m=round(L[-1][I_BEACH], 1),
    )
    return dict(
        scenario=scn, strategy=strat,
        peak_level_m=round(max(l[I_LEVEL] for l in L), 2),
        hours_above_limit=round(sum(l[I_LEVEL] > p.h_max for l in L) * hrs, 1),
        min_freeboard_m=round(plant.min_free, 2),
        min_beach_m=round(min(l[I_BEACH] for l in L), 1),
        overtopping_m3=round(plant.spill),
        hours_pp_above_amber=round(sum(l[I_RU] > p.ru_amber for l in L) * hrs, 1),
        hours_pp_above_red=round(sum(l[I_RU] > p.ru_red for l in L) * hrs, 1),
        peak_ru=round(plant.max_ru, 3),
        makeup_m3=round(plant.makeup),
        water_to_plant_pct=round(100 * (supplied - plant.makeup) / supplied, 1) if supplied else 0.0,
        plant_shortfall_m3=round(plant.shortfall),
        tank_min_pct=round(100 * min(l[I_TANK] for l in L), 1),
        storage_change_m3=round((plant.V - plant.V0) + (plant.cp - plant.cp0) + (plant.tank - plant.tank0)),
        cp_peak_pct=round(100 * max(l[I_CP] for l in L) / p.cp_cap, 1),
        cp_overflow_m3=round(plant.cp_spill),
        energy_MWh=round(plant.energy_kwh / 1000, 1),
        max_drawdown_m_per_day=round(max(L[i - w][I_LEVEL] - L[i][I_LEVEL] for i in range(w, len(L))), 2),
        drawdown_breach_h=round(breach * hrs, 1),
        pump_travel_m3s=round(travel, 1),
        pump_starts=st.STARTS,
        overpressure_trips=st.TRIPS,
        hh_trips=ev.count("LEVEL_HH"),
        hmi_prompts=getattr(ctl, "prompts", 0),
        approvals=getattr(ctl, "approvals", 0),
        rejections=getattr(ctl, "rejections", 0),
        fallback_h=round(modes.count("FALLBACK") * hrs, 1),
        safe_mode_h=round(modes.count("SAFE") * hrs, 1),
        final_level_m=round(plant.h, 2),
        **insp, **life,
    )
