"""Scenarios, the closed-loop run, and the evaluation metrics."""
from pathlib import Path

from .params import P
from .weather import Weather, RecordWeather
from .plant import Faults, LOG_HEADER
from .application import Site
from .model import Model
from .control_room import Operator
from . import datalist

DAY = 86400
DAYS = 14
STRATEGIES = ["fixed_rules", "reactive", "predictive"]
STRATEGY_LABEL = {"fixed_rules": "Fixed rules (baseline)",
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
    "A1_atacama_2015":        dict(storm=0, record="data/atacama_2015_demo.csv",
                                   desc="real March 2015 Atacama storm at Tierra Amarilla (105 mm in 48 h, ERA5 via Open-Meteo)"),
    "A2_atacama_2015_design": dict(storm=0, record="data/atacama_2015_demo.csv", rain_target_mm=200,
                                   desc="the 2015 storm's real timing and shape, scaled to the 200 mm design storm"),
}
ROOT = Path(__file__).resolve().parent.parent


def make(scn, strat, overrides=None, weather_csv=None, fb_factory=None, rain_scale=None):
    cfg = SCENARIOS[scn]
    p = P(**(overrides or {}))
    if weather_csv:
        wx = RecordWeather(p, weather_csv)
    elif "record" in cfg:
        kw = dict(rain_scale=rain_scale) if rain_scale is not None else dict(rain_target_mm=cfg.get("rain_target_mm"))
        wx = RecordWeather(p, ROOT / cfg["record"], **kw)
    else:
        wx = Weather(p, storm_mm=cfg["storm"], forecast_shift_h=cfg.get("shift_h", 0.0))
    model = Model(p, wx, Faults(**cfg.get("faults", {})), fc_mode=cfg.get("fc", "normal"),
                  use_optimizer=(strat == "predictive"), opt_dead=cfg.get("opt_dead"))
    op = Operator(cfg.get("op_policy", "approve"), cfg.get("op_delay_h", p.operator_delay_h))
    return cfg, p, wx, model, Site(p, strat, op, fb_factory)


def run(scn, strat, days=None, overrides=None, weather_csv=None):
    res, rows, _, _ = run_full(scn, strat, days, overrides, weather_csv)
    return res, rows


def run_full(scn, strat, days=None, overrides=None, weather_csv=None, fb_factory=None, rain_scale=None):
    """One closed-loop run, in the same order as the live demo: EAE reads the instruments and the latest
    recommendation, runs its application on this step's row of the data list, writes its commands and calls
    Model.Step (here a direct call instead of OPC UA)."""
    cfg, p, wx, model, site = make(scn, strat, overrides, weather_csv, fb_factory, rain_scale)
    days = days or getattr(wx, "days", DAYS)
    data = datalist.build(wx, int(days * DAY / p.dt), p.dt)
    s, rec = model.sensors(), model.rec
    rows = []
    for ext in data:
        s["rain"], s["demand"] = ext["rain_mm_h"], ext["demand"]      # EAE's own data list values
        site.status(s)
        cmd, info = site.scan(s, rec)
        s, rec = model.step(cmd, ext, dict(level=site.h_last, cap=site.station.CAP))
        rows.append(model.plant.log[-1] + (info["mode"], int(info["pending"]), ";".join(info["alarms"]),
                                           round(info["score"], 2), info["band"]))
    return metrics(scn, strat, p, model.plant, site, rows), rows, model.plant, site


CSV_HEADER = LOG_HEADER + ["mode", "approval_pending", "alarms", "insp_score", "insp_band"]
I_LEVEL, I_BEACH, I_RU, I_Q, I_CP, I_TANK, I_BAND = 1, 3, 4, 5, 10, 11, 19


def metrics(scn, strat, p, plant, site, rows):
    L = plant.log
    hrs = p.dt / 3600
    w = int(DAY / p.dt)
    # drawdown-limit compliance: level drop rate vs the engineer's limit (0.30 m/day, 0.10 m/day with pore
    # pressure above amber). Above the HH reset level, overtopping risk has priority and the limit is doubled.
    # Judged on 6 h windows against the highest limit that applied anywhere in the window.
    lim = [(p.max_dd_amber if l[I_RU] > p.ru_amber else p.max_dd) * (2 if l[I_LEVEL] > p.h_hh_reset else 1) for l in L]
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
        insp["inspection_overdue_h"] = round(sum("INSPECTION_OVERDUE" in r[17] for r in rows) * hrs, 1)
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
        eq = next((r[0] for r in rows if "EARTHQUAKE" in r[17]), None)
        if eq is not None:
            done = next((r[0] for r in rows if r[0] > eq and "EARTHQUAKE" not in r[17]), None)
            if done is not None:
                insp["earthquake_to_inspection_h"] = round((done - eq) * 24, 1)

    supplied = plant.draw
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
        **insp,
    )
