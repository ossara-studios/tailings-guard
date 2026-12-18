"""Three real tailings failures replayed on this facility: Brumadinho (Brazil, 2019), Sino-Metals Leach Zambia
(2025) and Chinchorro (Chile, 2024). Today's manual routine vs the agent, with the real weather before each
failure, the documented triggers and routine slips, and the projected environmental damages prevented
(tsf/damages.py). Writes results/incidents/ and docs/INCIDENTS.md.

This is our generic pond, not the real dams. It answers one question per incident: when the conditions that came
before the real failure happen at a facility run by today's routine, does the agent see them sooner and keep them
from developing? It does not claim the real dams would have survived.
"""
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

from . import damages, plots
from .params import P
from .scenarios import INCIDENTS, run_full

plt = plots.plt
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "incidents"
DOCS = ROOT / "docs"
MANUAL, AGENT, AGENT_NOFC = "fixed_rules", "predictive", "predictive_nofc"
LBL = {MANUAL: "Manual routine (today)", AGENT: "Agent (EAE)", AGENT_NOFC: "Agent, no forecast"}
COL = {MANUAL: plots.COLOR["fixed_rules"], AGENT: plots.COLOR["predictive"], AGENT_NOFC: plots.COLOR["reactive"]}
LS = {MANUAL: ":", AGENT: "-", AGENT_NOFC: "--"}
KEYS = list(INCIDENTS)
NAME = {"B1_brumadinho_2018": "Brumadinho, Brazil (2019)", "Z1_sino_metals_2025": "Sino-Metals, Zambia (2025)",
        "C1_chinchorro_2024": "Chinchorro, Chile (2024)"}

# the real failure, in days from the start of each record, and dated events to mark on the figures
REAL = {
    "B1_brumadinho_2018": dict(fail_day=116.52, marks=[(101.0, "10 Jan: emergency readings, ANM not told")],
                               signal="ru", signal_lbl="wall pore-pressure ratio"),
    "Z1_sino_metals_2025": dict(fail_day=48.5, marks=[], signal="turb", signal_lbl="seepage turbidity (NTU)"),
    "C1_chinchorro_2024": dict(fail_day=12.83, marks=[], signal="level", signal_lbl="pond level (m)"),
}

FOUND_LBL = dict(pp_creep="pressure rise known", decant_block="dewatering line fault known",
                 piping="erosion known", sump_pump_fail="sump pump fault known")

# what happened, from the sources in damages.AT_STAKE; how it is replayed; the trigger tested
STORY = {
    "B1_brumadinho_2018": dict(
        happened="Feijao Dam I, an upstream tailings dam 86 m high, had stopped receiving tailings in July 2016. "
                 "On 25 January 2019 it failed by flow liquefaction and 9.7 Mm3 of tailings ran down the valley in "
                 "minutes. The expert panel found a persistently high water level in the dam (little internal "
                 "drainage), a wet season more intense than the previous years, and, in the months before, "
                 "dewatering pumps not working and the line to the decant tower disconnected. Piezometers were "
                 "read by hand about monthly until late 2018. Brazil's mining agency (ANM) says two piezometers "
                 "reached emergency levels on 10 January 2019 and it was not told; had it been told it could have "
                 "taken precautionary measures.",
        replay="Care & maintenance (no tailings), real ERA5 rain 1 Oct 2018 - 25 Jan 2019. The wall starts just "
               "below the amber pore-pressure level; the dewatering line to the decant is disconnected from "
               "mid-November for two weeks; from December the wall pressure rises with the wet season and cannot "
               "be drained (no drains could be added after the June 2018 drain incident, so the crew can only "
               "lower the pond). Today's routine reads the piezometers monthly and the emergency readings are not "
               "passed on.",
        trigger="wall pore pressure at the red (emergency) level with no one told",
        reading="**Reading it.** The robust result is that the agent **reports** the pressure rise, within days, "
                "and today's routine never does. Whether the wall reaches red depends on how fast the pressure "
                "rises (table below): at 0.2 kPa/day the agent also reaches red, but has reported the rise days "
                "before. Part of the agent's margin is its lower care & maintenance level (5.0 m against the "
                "routine's 5.5 m), visible from day 1 in the graph. The agent costs more people-time here, because "
                "today's routine in this replay skips its tasks (as the real site did) and the agent sends people "
                "to look.",
        limits="The panel found the trigger was creep plus loss of suction in the unsaturated zone, in brittle "
               "tailings; our pore-pressure model is a stand-in and the agent cannot change the dam's material. "
               "The claim is only that the warning would have reached people, with the pond held lower."),
    "Z1_sino_metals_2025": dict(
        happened="On 18 February 2025 tailings dam No. 15 at Sino-Metals Leach Zambia, near Chambishi, failed. "
                 "Reports describe internal erosion (piping) through a dividing wall, a lower compartment with no "
                 "spare room that then overtopped, and a breach of the outer wall. About 50,000 m3 of acidic "
                 "effluent reached the Mwambashi and Kafue rivers. Zambian engineers (EIZ) found cracks and "
                 "uncompacted walls, and inspection, maintenance and monitoring records that were incomplete or "
                 "did not exist.",
        replay="Operation in the wet season, real ERA5 rain 1 Jan - 18 Feb 2025. Internal erosion starts on "
               "31 January; the contingency pond (the lower compartment) starts 95 % full. Today's routine keeps "
               "no sump checks, data reviews or walk-overs (no records), so only the monthly engineer inspection "
               "can see it.",
        trigger="internal erosion running for more than 3 days before anyone knows",
        reading="**Reading it.** The most robust of the three: at every erosion rate tried the agent finds the "
                "erosion within 1.5 days, against 6.8 days (the monthly inspection, the only check left). In both "
                "runs most of the water escapes **after** the erosion is found: repair stops the cloudy water, but "
                "the extra seepage keeps overflowing the sump. Our facility releases about twice the real "
                "~50,000 m³, so use the percentage and the detection time, not the absolute volume. The agent "
                "costs more people-time here, for the same reason as at Brumadinho.",
        limits="We model the erosion as growing seepage to the toe sump and its overflow, not as a wall breach; "
               "the acid chemistry is not modelled. Release volumes are pond water, not tailings."),
    "C1_chinchorro_2024": dict(
        happened="On 13 June 2024, at about 20:00, the Chinchorro tailings dam of Minera Las Cenizas near Cabildo, "
                 "Chile, overtopped during a frontal storm (about 100 mm) and the overflow eroded the wall. Tailings "
                 "and contaminated water reached nearby ravines and the La Ligua river. The tailings were "
                 "thickened, so little of them flowed. The environmental regulator (SMA) ordered measures within "
                 "24 hours and later brought five charges; the water authority (DGA) fined the company.",
        replay="Closure: no tailings, the pond being dewatered on the closure curve through the decant and the "
               "treatment plant (permit-limited), with the contingency pond as the only other outlet. Real ERA5 rain 1-14 June 2024 (87 mm on 13 June). The agent gets the rain forecast as "
               "it was actually issued 1-3 days ahead (Open-Meteo Previous Model Runs), not the true coming rain. "
               "A second agent run gets no forecast at all.",
        trigger="the dam overtops",
        reading="**Reading it.** In closure the only outlets are the decant, the permit-limited treatment plant "
                "and the contingency pond. Today's closure routine sets the dewatering flow once a day and lets the "
                "decant run; the agent keeps the level on the closure curve and uses the pumps and the contingency "
                "pond as the storm comes. The gain is EAE's continuous level control: the agent with **no** forecast "
                "also avoids overtopping (peak 8.47 m), and the issued forecast takes 0.11 m off the peak. "
                "\"No release\" holds up to 40 km², where today's routine releases 576,147 m³ and the agent peaks "
                "4 cm below the crest; at 48 km² pumps cannot keep up and the agent releases half as much as the "
                "routine (table below), which is why the design basis still matters. **One weakness shows "
                "here:** after the smaller rains the agent lowers the pond faster than the closure slope limit "
                "(0.15 m/day) for 56 h in total, at up to 0.30 m/day, because the drawdown guard works from an "
                "inflow estimate that lags as runoff falls away. The same happens for a few hours in the closure "
                "season runs (R_CL, CL2). To be tightened before a site trial.",
        limits="Our dam is given 1 m less freeboard and a catchment chosen so today's closure routine just overtops, "
               "as the real dam did; the real geometry is not published. We replay it in closure so that the three replays cover three life stages; that is our choice, not a statement about the real dam's status. Overtopping volumes are water, not tailings."),
}


# ---------------------------------------------------------------------------------------------------- running
def _jobs():
    out = []
    for k in KEYS:
        out += [(k, MANUAL, None), (k, AGENT, None)]
        if INCIDENTS[k].get("fc") == "issued":
            out.append((k, AGENT_NOFC, dict(fc_mode="missed")))
    return out


def _one(job):
    scn, st, ov = job
    r, rows, plant, site = run_full(scn, "predictive" if st == AGENT_NOFC else st, overrides=ov)
    from .scenarios import _IX
    rel = plant.release_log
    keep = [(row[_IX["day"]], row[_IX["level_m"]], row[_IX["ru"]], row[_IX["turbidity_ntu"]], rel[i],
             row[_IX["insp_band"]]) for i, row in enumerate(rows) if i % 6 == 0]
    found = [(t / 86400, f) for t, f in site.findings()]
    first_red = next((row[_IX["day"]] for row in rows if row[_IX["ru"]] > P().ru_red), None)
    first_over = next((rows[i][_IX["day"]] for i in range(1, len(rel)) if plant.spill > 0 and rel[i] > rel[i - 1]
                       and rows[i][_IX["level_m"]] >= plant.p.crest - 1e-6), None)
    return r, keep, found, dict(first_red_day=first_red, first_overtop_day=first_over)


# how sensitive is each conclusion to the one setting chosen to reproduce the real trigger?
SENS = {
    "C1_chinchorro_2024": dict(name="catchment", unit="km²", key="catch", values=(28, 31, 34, 40, 48), scale=1e6,
                               runs=(MANUAL, AGENT, AGENT_NOFC)),
    "B1_brumadinho_2018": dict(name="pressure rise", unit="kPa/day", fault="pp_creep_kpa_d", values=(0.08, 0.12, 0.2),
                               runs=(MANUAL, AGENT)),
    "Z1_sino_metals_2025": dict(name="erosion growth", unit="per day", fault="piping_per_day", values=(0.3, 0.5, 1.0),
                                runs=(MANUAL, AGENT)),
}


def _sens_one(job):
    k, st, v = job
    s = SENS[k]
    ov = dict(faults={s["fault"]: v}) if "fault" in s else {s["key"]: v * s["scale"]}
    if st == AGENT_NOFC:
        ov["fc_mode"] = "missed"
    r, rows, plant, site = run_full(k, "predictive" if st == AGENT_NOFC else st, overrides=ov)
    return r


def sensitivity(workers=None):
    jobs = [(k, st, v) for k, s in SENS.items() for v in s["values"] for st in s["runs"]]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        out = list(ex.map(_sens_one, jobs))
    res = {}
    for (k, st, v), r in zip(jobs, out):
        res.setdefault(k, {}).setdefault(v, {})[st] = r
    return res


def _sens_md(k, sens):
    s = SENS[k]
    L = [f"**How sensitive is this?** The {s['name']} was chosen to reproduce what happened. The same runs at "
         "other values:", ""]
    if k == "C1_chinchorro_2024":
        L += ["| Catchment | Today: peak, released | Agent: peak, released | Agent, no forecast: peak, released |",
              "|---|---|---|---|"]
        f = lambda r: f"{r['peak_level_m']:.2f} m, {r['untreated_release_m3']:,} m³"
    elif k == "B1_brumadinho_2018":
        L += ["| Pressure rise | Today: hours at red; rise known after | Agent: hours at red; rise known after |",
              "|---|---|---|"]
        f = lambda r: f"{r['hours_pp_above_red']:.0f} h; {_d(r['detection_delay_h'].get('pp_creep'))}"
    else:
        L += ["| Erosion growth | Today: found after; released | Agent: found after; released |", "|---|---|---|"]
        f = lambda r: f"{_d(r['detection_delay_h'].get('piping'))}; {r['untreated_release_m3']:,} m³"
    for v in s["values"]:
        mark = " (chosen)" if v == (34 if k.startswith("C1") else 0.12 if k.startswith("B1") else 0.5) else ""
        L.append(f"| {v:g} {s['unit']}{mark} | " + " | ".join(f(sens[k][v][st]) for st in s["runs"]) + " |")
    return L + [""]


def run_all(workers=None):
    jobs = _jobs()
    with ProcessPoolExecutor(max_workers=workers) as ex:
        out = list(ex.map(_one, jobs))
    res = {}
    for (k, st, _), (r, keep, found, ev) in zip(jobs, out):
        res.setdefault(k, {})[st] = dict(r=r, series=keep, found=found, ev=ev)
    return res


def t0(k):
    with open(ROOT / INCIDENTS[k]["record"], newline="") as f:
        return datetime.fromisoformat(next(csv.DictReader(f))["time_local"])


def date(k, day):
    return "-" if day is None else (t0(k) + timedelta(days=day)).strftime("%d %b %Y %H:%M")


def rain(k):
    with open(ROOT / INCIDENTS[k]["record"], newline="") as f:
        return [float(r["rain_mm_h"]) for r in csv.DictReader(f)]


def issued_check():
    """Chinchorro: rain on the failure day as forecast 1, 2, 3 days ahead vs what fell (ERA5)."""
    with open(ROOT / INCIDENTS["C1_chinchorro_2024"]["record"], newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["time_local"].startswith("2024-06-13")]
    return {k: round(sum(float(r[c]) for r in rows), 1)
            for k, c in (("fell", "rain_mm_h"), ("d1", "fc_d1"), ("d2", "fc_d2"), ("d3", "fc_d3"))}


def trigger(k, r):
    """Did this run reproduce the condition that came before the real failure?"""
    if k == "B1_brumadinho_2018":
        return r["hours_pp_above_red"] > 0 and r["detection_delay_h"].get("pp_creep") is None
    if k == "Z1_sino_metals_2025":
        d = r["detection_delay_h"].get("piping")
        return d is None or d > 72
    return r["overtopping_m3"] > 0


# ---------------------------------------------------------------------------------------------------- figures
def _save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, dpi=140)
    plt.close(fig)
    return OUT / name


def incident_figure(res, k):
    p = P(**{kk: v for kk, v in INCIDENTS[k].get("overrides", {}).items()})
    sts = [s for s in (MANUAL, AGENT, AGENT_NOFC) if s in res[k]]
    sig = REAL[k]["signal"]
    j = {"level": 1, "ru": 2, "turb": 3}[sig]
    fig, ax = plt.subplots(3, 1, figsize=(10, 7.4), sharex=True, gridspec_kw=dict(height_ratios=[1, 2.2, 1.6]))
    rr = rain(k)
    released = any(res[k][st]["r"]["untreated_release_m3"] > 0 for st in sts)
    ax[0].bar([i / 24 for i in range(len(rr))], rr, width=1 / 24, color=plots.MUTED, lw=0)
    ax[0].set_ylabel("rain (mm/h)")
    for st in sts:
        s = res[k][st]["series"]
        x = [v[0] for v in s]
        ax[1].plot(x, [v[j] for v in s], color=COL[st], ls=LS[st], lw=2 if st == AGENT else 1.6, label=LBL[st])
        ax[2].plot(x, [v[4] / 1000 if released else v[1] for v in s], color=COL[st], ls=LS[st],
                   lw=2 if st == AGENT else 1.6)
    if sig == "ru":
        for v, name in ((p.ru_amber, "amber"), (p.ru_red, "red (emergency)")):
            ax[1].axhline(v, color=plots.MUTED if name == "amber" else plots.CRITICAL, lw=0.8, ls="--")
            ax[1].text(0.995, v, name + " ", color=plots.INK, fontsize=8, ha="right", va="bottom", transform=ax[1].get_yaxis_transform())
    elif sig == "level":
        for v, name in ((p.crest, f"dam crest {p.crest:g} m: overtops"), (p.h_max, f"level limit {p.h_max:g} m"),
                        (p.mol_op, f"max operating level {p.mol_op:g} m")):
            ax[1].axhline(v, color=plots.CRITICAL if v == p.crest else plots.MUTED, lw=0.8, ls="--")
            ax[1].text(0.995, v, name + " ", color=plots.INK, fontsize=8, ha="right", va="bottom", transform=ax[1].get_yaxis_transform())
    else:
        ax[1].axhline(p.turb_warn, color=plots.MUTED, lw=0.8, ls="--")
        ax[1].text(0.995, p.turb_warn, f"agent warning {p.turb_warn:g} NTU ", color=plots.INK, fontsize=8, ha="right", va="bottom", transform=ax[1].get_yaxis_transform())
        ax[1].axhline(p.turb_visual, color=plots.MUTED, lw=0.8, ls=":")
        ax[1].text(0.995, p.turb_visual, f"visible by eye {p.turb_visual:g} NTU ", color=plots.INK, fontsize=8, ha="right", va="bottom", transform=ax[1].get_yaxis_transform())
    ax[1].set_ylabel(REAL[k]["signal_lbl"])
    ax[2].set_ylabel("untreated water released\n(thousand m3, cumulative)" if released else "pond level (m)\nno release in any run")
    starts = {n: v / 86400 for n, v in INCIDENTS[k].get("faults", {}).items() if n in FOUND_LBL}
    for st in (MANUAL, AGENT):                       # when each strategy's people learn of each fault
        for n, d0 in starts.items():
            dh = res[k][st]["r"]["detection_delay_h"].get(n)
            if dh is not None:
                ax[1].axvline(d0 + dh / 24, color=COL[st], lw=0.9, ls="-.")
                ax[1].text(d0 + dh / 24, ax[1].get_ylim()[1], f" {'agent' if st == AGENT else 'routine'}: "
                           f"{FOUND_LBL[n]} ", color=plots.INK, fontsize=7.5, rotation=90, va="top", ha="right")
    ax[2].set_xlabel(f"days from {t0(k):%d %b %Y}")
    for a in ax:
        a.axvline(REAL[k]["fail_day"], color=plots.CRITICAL, lw=1.0)
        for d, _ in REAL[k]["marks"]:
            a.axvline(d, color=plots.MUTED, lw=0.8, ls=":")
    ax[0].text(REAL[k]["fail_day"], ax[0].get_ylim()[1] * 0.92, " real failure", color=plots.INK, fontsize=8,
               ha="right" if REAL[k]["fail_day"] > 10 else "left", va="top",
               bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=1.5))
    for d, txt in REAL[k]["marks"]:
        ax[1].text(d, ax[1].get_ylim()[0], " " + txt, color=plots.INK, fontsize=7.5, rotation=90, va="bottom",
                   ha="right")
    ax[1].legend(loc="upper left", fontsize=8)
    ax[0].set_title(f"{NAME[k]}: real weather and triggers on our facility, today's routine vs the agent",
                    loc="left")
    fig.tight_layout()
    return _save(fig, f"{k}.png")


def release_figure(res):
    fig, ax = plt.subplots(figsize=(8.6, 3.6))
    w = 0.36
    for jj, st in enumerate((MANUAL, AGENT)):
        xs = [i + (jj - 0.5) * (w + 0.03) for i in range(len(KEYS))]
        vals = [res[k][st]["r"]["untreated_release_m3"] / 1000 for k in KEYS]
        ax.bar(xs, vals, width=w, color=COL[st], label=LBL[st], zorder=3)
        for x, v in zip(xs, vals):
            ax.text(x, v + 1, f"{v:,.1f}", ha="center", fontsize=8.5, color=plots.INK)
    ax.set_xticks(range(len(KEYS)))
    ax.set_xticklabels([NAME[k] for k in KEYS])
    ax.set_ylabel("thousand m3")
    ax.set_title("Untreated water released in each replay (model, our facility)", loc="left")
    ax.legend(loc="upper right")
    fig.tight_layout()
    return _save(fig, "incidents_release.png")


# ---------------------------------------------------------------------------------------------------- text
def _d(v):
    return "never" if v is None else (f"{v:.1f} h" if v < 48 else f"{v / 24:.1f} days")


def _rows(res, k):
    sts = [s for s in (MANUAL, AGENT, AGENT_NOFC) if s in res[k]]
    head = "| Measure | " + " | ".join(LBL[s] for s in sts) + " |"
    L = [head, "|" + "---|" * (len(sts) + 1)]

    def row(name, f):
        L.append(f"| {name} | " + " | ".join(f(res[k][s]) for s in sts) + " |")
    row("Condition before the real failure: " + STORY[k]["trigger"],
        lambda v: "**reproduced**" if trigger(k, v["r"]) else "not reproduced")
    if k == "B1_brumadinho_2018":
        row("Pore pressure first at red (emergency)", lambda v: date(k, v["ev"]["first_red_day"]))
        row("Hours at red / above amber",
            lambda v: f"{v['r']['hours_pp_above_red']:.0f} / {v['r']['hours_pp_above_amber']:.0f}")
        row("Pressure rise known to people after", lambda v: _d(v["r"]["detection_delay_h"].get("pp_creep")))
        row("Dewatering line fault found after", lambda v: _d(v["r"]["detection_delay_h"].get("decant_block")))
        row("Average water held (Mm3)", lambda v: f"{v['r']['avg_pond_volume_Mm3']:.3f}")
    if k == "Z1_sino_metals_2025":
        row("Internal erosion found after", lambda v: _d(v["r"]["detection_delay_h"].get("piping")))
        row("Sump overflow (m3)", lambda v: f"{v['r']['sump_overflow_m3']:,}")
        row("Contingency pond (lower compartment) overflow (m3)", lambda v: f"{v['r']['cp_overflow_m3']:,}")
        row("Hours above max operating level", lambda v: f"{v['r']['hours_above_mol']:.0f}")
    if k == "C1_chinchorro_2024":
        row("Peak pond level (crest 9.0 m)", lambda v: f"{v['r']['peak_level_m']:.2f} m")
        row("Overtopping (m3)", lambda v: f"{v['r']['overtopping_m3']:,}")
        row("First overtopping", lambda v: date(k, v["ev"]["first_overtop_day"]))
        row("Hours above the 8 m level limit", lambda v: f"{v['r']['hours_above_limit']:.0f}")
        row("Pumping energy (MWh)", lambda v: f"{v['r']['energy_MWh']:.0f}")
    row("People's hours per week", lambda v: f"{v['r']['workload_h_per_week']:.1f}")
    row("Untreated water released (m3)", lambda v: f"{v['r']['untreated_release_m3']:,}")
    row("Clean-up cost of that release, low to high", lambda v: damages.range_str(v["r"]["untreated_release_m3"]))
    return L


def summary(res, life=None):
    out = {}
    for k in KEYS:
        m, a = res[k][MANUAL]["r"], res[k][AGENT]["r"]
        avoided = max(m["untreated_release_m3"] - a["untreated_release_m3"], 0)
        lo, hi = damages.release_cost(avoided)
        out[k] = dict(manual_release_m3=m["untreated_release_m3"], agent_release_m3=a["untreated_release_m3"],
                      avoided_m3=avoided, avoided_usd_low=lo, avoided_usd_high=hi,
                      trigger_manual=trigger(k, m), trigger_agent=trigger(k, a),
                      at_stake=trigger(k, m) and not trigger(k, a),
                      at_stake_usd=damages.AT_STAKE[k]["usd"])
    if life:
        av = sum(max(d["fixed_rules"]["untreated_release_m3"] - d["predictive"]["untreated_release_m3"], 0)
                 for d in life.values())
        out["life_slips"] = dict(avoided_m3=av, avoided_usd_low=damages.release_cost(av)[0],
                                 avoided_usd_high=damages.release_cost(av)[1])
    return out


def doc_md(res, summ, sens):
    fc = issued_check()
    L = ["# Three real failures, replayed", "",
         "Generated by `python run_demo.py --incidents` (`tsf/incidents.py`). Model results on **our generic "
         "facility**, not the real dams: the real weather before each failure (ERA5 reanalysis via Open-Meteo, "
         "`data/fetch_incidents.py`) and the documented triggers and routine slips. Each replay asks one "
         "question: when the conditions that came before the real failure happen under today's routine, does "
         "the agent see them sooner and keep them from developing? **It does not claim the real dams would have "
         "survived.**", "",
         "## Projected environmental damages prevented", "",
         "Two layers, neither a prediction (`tsf/damages.py`):", "",
         f"1. **Measured release x real clean-up cost.** Untreated water released in each run, times a cost per m3 "
         f"from real releases: low US${damages.UNIT_COST['low']['usd_m3']:g}/m3 "
         f"({damages.UNIT_COST['low']['case']}: {damages.UNIT_COST['low']['note']}); high "
         f"US${damages.UNIT_COST['high']['usd_m3']:g}/m3 ({damages.UNIT_COST['high']['case']}: "
         f"{damages.UNIT_COST['high']['note']}). {damages.SINO_CONTEXT}",
         "2. **At stake.** The real incident's documented consequences, listed only when today's routine "
         "reproduces the condition that came before the real failure and the agent does not.", "",
         "| Incident | Released: today / agent (m3) | Avoided, at real clean-up costs | Condition before the failure: "
         "today / agent | At stake |", "|---|---|---|---|---|"]
    for k in KEYS:
        s = summ[k]
        L.append(f"| [{NAME[k]}](#{k.lower()}) | {s['manual_release_m3']:,} / {s['agent_release_m3']:,} | "
                 f"{damages.range_str(s['avoided_m3'])} | "
                 f"{'reproduced' if s['trigger_manual'] else 'no'} / {'reproduced' if s['trigger_agent'] else 'no'}"
                 f" | {damages.money(s['at_stake_usd']) + (' claimed' if k.startswith('Z1') else '') if s['at_stake'] else '-'} |")
    if "life_slips" in summ:
        ls = summ["life_slips"]
        L.append(f"| The 12 routine slips ([catalogue](FAILURE_CATALOGUE.md)), together | | "
                 f"{damages.range_str(ls['avoided_m3'])} ({ls['avoided_m3']:,} m3) | | - |")
    L += ["", "**\"At stake\" is never added to the damages avoided.** It shows what the condition preceded in the "
          "real event, not what the agent prevents. No total in this repository includes it.", "",
          "![releases](../results/incidents/incidents_release.png)", ""]
    for k in KEYS:
        st = STORY[k]
        L += [f"## {NAME[k]}", f'<a id="{k.lower()}"></a>', "",
              f"**What happened.** {st['happened']}", "", f"**How it is replayed.** {st['replay']}", ""]
        ch = INCIDENTS[k].get("chosen", {})
        if ch:
            L.append("**Settings chosen to reproduce what happened** (everything else is our standard facility):")
            L += [f"- `{n}`: {why}" for n, why in ch.items()]
            L.append("")
        if k == "C1_chinchorro_2024":
            L += [f"**The forecast it got.** Rain on 13 June as forecast 3 days ahead: {fc['d3']} mm; 2 days ahead: "
                  f"{fc['d2']} mm; 1 day ahead: {fc['d1']} mm. What fell (ERA5): {fc['fell']} mm. The forecast "
                  "also showed rain on 8 June that mostly did not come.", ""]
        L += _rows(res, k) + ["", st["reading"], ""] + _sens_md(k, sens) + [
            f"![{k}](../results/incidents/{k}.png)", "",
            f"**What it does not show.** {st['limits']}", "", "**At stake** (the real incident):"]
        L += [f"- {i}" for i in damages.AT_STAKE[k]["items"]]
        L += ["", "Sources: " + ", ".join(f"[{i + 1}]({u})" for i, u in enumerate(damages.AT_STAKE[k]["src"])), ""]
    L += ["## Weather data", "", "Open-Meteo.com historical weather API (ERA5 / ERA5-Land, Copernicus Climate Change "
          "Service) and Previous Model Runs API, CC BY 4.0. ERA5 is a reanalysis on a ~10-30 km grid: it smooths "
          "local storms (for Brumadinho it gives 508 mm for October-January, less than local gauges).", ""]
    return "\n".join(L)


def build(workers=None):
    res = run_all(workers)
    life = None
    lp = ROOT / "results" / "life" / "summary.json"
    if lp.exists():
        life = {k: v for k, v in json.loads(lp.read_text()).items() if k[:2] in ("OP", "CM", "CL", "PC")}
    summ = summary(res, life)
    sens = sensitivity(workers)
    figs = [incident_figure(res, k) for k in KEYS] + [release_figure(res)]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(dict(
        runs={k: {st: v["r"] for st, v in d.items()} for k, d in res.items()},
        damages=summ, issued_forecast_13jun=issued_check(),
        sensitivity={k: {str(v): {st: dict(release_m3=r["untreated_release_m3"], peak_m=r["peak_level_m"],
                                          hours_red=r["hours_pp_above_red"], found_h=r["detection_delay_h"])
                                  for st, r in d.items()} for v, d in sv.items()} for k, sv in sens.items()}),
        indent=1, default=str))
    DOCS.mkdir(exist_ok=True)
    (DOCS / "INCIDENTS.md").write_text(doc_md(res, summ, sens), encoding="utf-8")
    return res, summ, figs
