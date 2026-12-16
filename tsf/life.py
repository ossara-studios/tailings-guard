"""Life-stage results: the manual routine (today) vs the agent, in a routine season per stage and in the
"routine slips" catalogue. Writes results/life/ (tables, figures) and docs/FAILURE_CATALOGUE.md + docs/stories/.

The slips are deliberately ordinary: a blocked spigot, a pump that fails between checks, a drain that clogs, a crew
that is away. Standards and maintenance already exist; the point is what happens in the gap between rounds.
"""
import json
import textwrap
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import plots
from .plant import LOG_HEADER
from .scenarios import LIFE, LIFE_STRATEGIES, SEASONS, STRATEGY_LABEL, REPAIR_H, run_full

plt = plots.plt
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "life"
DOCS = ROOT / "docs"
C = {n: i for i, n in enumerate(LOG_HEADER)}
MANUAL, AGENT = "fixed_rules", "predictive"
LBL = {MANUAL: "Manual routine (today)", AGENT: "Agent (EAE)"}
COL = {MANUAL: plots.COLOR["fixed_rules"], AGENT: plots.COLOR["predictive"]}
LS = {MANUAL: ":", AGENT: "-"}
STAGE = {"R_OP": "Operation", "R_CM": "Care & maintenance", "R_CL": "Closure", "R_PC": "Post-closure"}
SLIPS = [k for k in LIFE if k not in SEASONS]
FAULT_LABEL = dict(spigot_block="blocked spigot", sump_pump_fail="sump pump failed", decant_block="decant blocked",
                   piping="internal erosion (piping)", pp_creep="clogged drain (pressure rising)",
                   spillway_block="spillway blocked")

# What each slip is, how today's routine meets it, what the agent does. Draft text for teammates to fit their
# stories to; numbers are filled in from the runs.
STORY = {
    "OP1_spigot_blocked": dict(
        signal="beach_m", signal_lbl="beach length (m)",
        slip="A wall spigot blocks with coarse tailings. Nothing alarms: the slurry simply stops coming out there.",
        manual="Found on the next shift walk-over (every 12 h); the crew swaps to the partner spigot and books a "
               "clear-out.",
        agent="DepositionControl sees the spigot commanded open with no flow for 3 scans, swaps to its partner "
              "within 15 minutes and asks the crew to clear it.",
        matters="The beach at the wall is the dam's first defence (it keeps the pond away from the wall). Hours "
                "of deposition in the wrong place add up over a season.",
        ref="GISTM Req. 6.4 (OMS Manual: critical controls), 6.1 (operate to the design intent); ICOLD Bulletin 121 (beach width as a safety criterion)"),
    "OP2_spigots_not_rotated": dict(
        signal="beach_m", signal_lbl="beach length (m)",
        slip="The weekly spigot rotation is skipped for three weeks: the crew is busy with a plant shutdown.",
        manual="No one rotates; the beach drifts with whatever spigots were left open.",
        agent="DepositionControl alternates wall and back spigots every 12 h to hold the beach target from the daily "
              "beach survey; nothing to forget.",
        matters="A short beach brings the pond to the wall, where seepage and pore pressure rise.",
        ref="GISTM Req. 6.4 (OMS Manual); MAC OMS Guide (routine operation tasks)"),
    "OP3_sump_pump_fault": dict(
        signal="sump_frac", signal_lbl="toe sump level (fraction)",
        slip="The duty seepage sump pump fails at 21:00, after the evening check.",
        manual="The second pump is on manual standby; the failure is found at the next daily sump check. The sump "
               "overflows overnight in the rain.",
        agent="SeepageControl sees the pump commanded but not running, flags SUMP_PUMP_FAULT and starts the lag "
              "pump on the next scan.",
        matters="Sump overflow is untreated mine water leaving site: a reportable release.",
        ref="GISTM Req. 6.1 (operate to the design intent), 7.4 (act on deviations through TARPs); site discharge licence"),
    "OP4_pressure_creep": dict(
        signal="ru", signal_lbl="wall pore-pressure ratio",
        slip="A toe drain slowly clogs. Wall pore pressure creeps up 0.25 kPa/day, well inside normal scatter on "
             "any one day.",
        manual="Found at the weekly piezometer data review once the rise is clear, then the engineer orders the "
               "pond lowered.",
        agent="TrendMonitor removes what the pond level and recent rain explain and fits a 7-day slope; a sustained "
              "rise raises TREND_WARNING, lowers MOL by 0.5 m and asks for an inspection.",
        matters="Rising pore pressure in the wall is the classic precursor to static liquefaction; lowering the "
                "pond takes head off the dam while the drain is fixed.",
        ref="GISTM Req. 7.4 (TARP on piezometer triggers); ICOLD Bulletin 121"),
    "OP5_piping": dict(
        signal="turbidity_ntu", signal_lbl="seepage turbidity (NTU)",
        slip="Internal erosion starts in the wall: seepage grows and turns cloudy.",
        manual="Found when the crew sees cloudy water at the daily sump check or the seepage data at the weekly "
               "review, whichever comes first.",
        agent="SeepageMonitor compares measured with expected seepage and watches turbidity; both together raise "
              "PIPING_WARNING. The agent takes 0.5 m of head off the dam and calls an inspection.",
        matters="Piping can take a dam from cloudy seepage to breach in days. Every hour of warning is time to "
                "lower the pond and mobilise.",
        ref="GISTM Req. 7.2 (monitor potential failure modes), 7.4 (TARPs); ICOLD Bulletin 121 (internal erosion)"),
    "CM1_crew_away": dict(
        signal="sump_frac", signal_lbl="toe sump level (fraction)",
        slip="Care & maintenance: the crew is away for 12 days. The sump pump fails on day 31 and a 70 mm storm "
             "arrives on day 35.",
        manual="No one is there to see it. The sump overflows through the storm until the crew is back.",
        agent="Same detection as on an operating site (lead/lag swap on the next scan); the remote engineer gets "
              "the alarm and a repair is booked.",
        matters="Sites in care & maintenance are where routines thin out most, and where releases go unnoticed "
                "longest.",
        ref="GISTM Req. 6.1 and 7.1 (operate and monitor at all phases), 6.4 (OMS Manual); MAC OMS Guide (temporary closure)"),
    "CM2_decant_blocked": dict(
        signal="q_decant", signal_lbl="decant flow (m³/s)",
        slip="Debris blocks 70 % of the decant inlet half-way between weekly visits.",
        manual="The crew sets the decant valve at each visit; they notice the flow is far below the table at the "
               "next pump session and book a clean-out.",
        agent="DecantControl sees the flow far below what the valve position and pond level should give for 30 "
              "minutes, flags DECANT_BLOCKED and moves the outflow to the pumps.",
        matters="A blocked decant quietly stops the pond going down; the storm allowance is eaten before anyone "
                "looks.",
        ref="GISTM Req. 6.4 (OMS Manual: maintenance), 7.4 (TARPs); ICOLD Bulletin 121 (decant structures)"),
    "CL1_closure_pushed": dict(
        signal="cp_volume_m3", signal_lbl="contingency pond (m³)",
        slip="The closure schedule is pushed to 0.25 m/day to meet a date; the slope limit for the wet beach "
             "slopes is 0.15 m/day.",
        manual="The crew pumps to the schedule. The pond comes down faster than the slopes can drain, and the "
               "contingency pond overflows past the treatment permit.",
        agent="LifecycleManager follows the schedule only as fast as DrawdownGuard allows; the delay shows as time "
              "above the closure curve, in the open, for the engineer to accept or re-plan.",
        matters="Rapid drawdown is a known trigger of slope failure. Closure is when budgets and schedules press "
                "hardest.",
        ref="GISTM Req. 6.1 (close to the design intent), 6.5 (change management: a schedule change is reviewed); ICOLD Bulletin 121 (rapid drawdown)"),
    "CL2_storm_permit": dict(
        signal="cp_volume_m3", signal_lbl="contingency pond (m³)",
        slip="A 120 mm storm during closure dewatering, with the treatment plant limited by a 30 000 m³/day "
             "discharge permit.",
        manual="The crew re-sets the outflow once a day at the manual's rate. Between visits the flows cannot "
               "follow the pond, so the level overshoots the slope limit after each adjustment and the storm "
               "water stays above MOL longer. Treatment runs at the permit, so nothing is released untreated.",
        agent="TreatmentControl holds discharge at the permit; LifecycleManager lowers the pond at 90 % of the "
              "slope limit until it is back under MOL, adjusting every 5 minutes.",
        matters="Both stay inside the permit here; the difference is how long the storm allowance is used up "
                "and how hard the wet slopes are drawn down. Closure is when that margin is thinnest.",
        ref="GISTM Req. 6.1 (operate to the design intent, including closure); site discharge licence"),
    "PC1_pressure_trend": dict(
        signal="ru", signal_lbl="wall pore-pressure ratio",
        slip="Years after closure, a drain clogs. No one is on site; the next visit is quarterly.",
        manual="Found at the quarterly visit when the logger data are compared with the design line.",
        agent="TrendMonitor flags the rise within days and asks for a remote review, then a site visit.",
        matters="Post-closure is decades of nobody watching. A quarter is a long time for a dam under rising "
                "pressure.",
        ref="GISTM Req. 7.1 and 7.3 (monitoring at all phases, including closure), 7.4 (analyse data at the EOR's frequency)"),
    "PC2_piping": dict(
        signal="turbidity_ntu", signal_lbl="seepage turbidity (NTU)",
        slip="Internal erosion starts after closure, with no one on site.",
        manual="Found at the quarterly visit. Cloudy seepage runs to the environment untreated until then.",
        agent="SeepageMonitor raises PIPING_WARNING; the sump pumps keep the seepage contained and the engineer "
              "is called.",
        matters="Unattended piping is how a closed dam fails years later, with the company still liable.",
        ref="GISTM Req. 7.2 (monitor potential failure modes), 7.4; ICOLD Bulletin 121 (internal erosion)"),
    "PC3_spillway_debris": dict(
        signal="q_spill", signal_lbl="spillway flow (m³/s)",
        slip="Debris blocks the spillway after the quarterly visit; a 90 mm storm arrives 10 days later.",
        manual="Not found in the quarter: the next visit is after the storm.",
        agent="SpillwayMonitor sees the pond over the crest with far less spillway flow than the head should "
              "give and calls the crew. It can only see this once the pond reaches the crest, in the storm.",
        matters="The spillway is the only thing between a closed pond and overtopping.",
        ref="GISTM Req. 6.1 and 7.1 (at all phases, including post-closure); ICOLD Bulletin 121 (spillways)"),
}


# ---------------------------------------------------------------------------------------------------- running
def _one(job):
    scn, st = job
    r, rows, plant, site = run_full(scn, st)
    keep = [(row[C["day"]], row[C["level_m"]], row[C[STORY.get(scn, {}).get("signal", "level_m")]])
            for row in rows[::6]]
    found = [(t / 3600, f) for t, f in site.findings()] if hasattr(site, "findings") else []
    return r, keep, found


def run_all(workers=None):
    jobs = [(scn, st) for scn in LIFE for st in LIFE_STRATEGIES]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        out = list(ex.map(_one, jobs))
    res = {}
    for (scn, st), (r, keep, found) in zip(jobs, out):
        res.setdefault(scn, {})[st] = dict(r=r, series=keep, found=found)
    return res


def fault_starts(scn):
    f = LIFE[scn].get("faults", {})
    return {k: v / 3600 for k, v in f.items() if k in REPAIR_H}


# ---------------------------------------------------------------------------------------------------- figures
def _save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=140)
    plt.close(fig)
    return OUT / name


def workload_figure(res):
    stages = list(STAGE)
    fig, ax = plt.subplots(figsize=(8.6, 4.2))
    w = 0.36
    for j, st in enumerate((MANUAL, AGENT)):
        xs = [i + (j - 0.5) * (w + 0.03) for i in range(len(stages))]
        vals = [res[s][st]["r"]["workload_h_per_week"] for s in stages]
        ax.bar(xs, vals, width=w, color=COL[st], label=LBL[st], zorder=3)
        for x, v in zip(xs, vals):
            ax.text(x, v + 0.3, f"{v:.1f}", ha="center", fontsize=8.5, color=plots.INK)
    ax.set_xticks(range(len(stages)))
    ax.set_xticklabels([STAGE[s] for s in stages])
    ax.set_ylabel("people's hours per week")
    ax.set_title("Routine work per week, by life stage (a routine season each, no faults)", loc="left")
    ax.legend(loc="upper right")
    ax.grid(axis="x", visible=False)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.text(0.01, 0.015, "Task frequencies and durations are assumptions to validate against an OMS manual "
                          "(tsf/params.py, wk_*).\nPost-closure: the agent adds remote reviews; its value there is "
                          "detection, not hours.", fontsize=7.5, color=plots.MUTED)
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / "life_workload.png", dpi=140)
    plt.close(fig)
    return OUT / "life_workload.png"


def detection_figure(res):
    items = []
    for scn in SLIPS:
        dm = res[scn][MANUAL]["r"]["detection_delay_h"]
        da = res[scn][AGENT]["r"]["detection_delay_h"]
        for fault in sorted(set(dm) | set(da)):
            items.append((scn, fault, dm.get(fault), da.get(fault)))
    fig, ax = plt.subplots(figsize=(9.4, 0.62 * len(items) + 1.6))
    lo, hi = 0.05, 3000
    for i, (scn, fault, m, a) in enumerate(items):
        y = len(items) - 1 - i
        mv = m if m is not None else hi
        av = a if a is not None else hi
        ax.plot([max(av, lo), max(mv, lo)], [y, y], color=plots.GRID, lw=2.5, zorder=2)
        for v, st, real in ((av, AGENT, a is not None), (mv, MANUAL, m is not None)):
            ax.scatter([max(v, lo)], [y], s=60, color=COL[st] if real else "white", edgecolor=COL[st],
                       linewidth=2, zorder=3, marker="o" if st == AGENT else "s")
        ax.text(max(av, lo) / 1.15, y + 0.28, "agent " + (f"{a:.1f} h" if a is not None else "not found"),
                fontsize=7.5, color=plots.INK, ha="right")
        ax.text(max(mv, lo) * 1.15, y + 0.28, ("routine " + (f"{m:.0f} h" if m is not None else
                                                             "not found in the season")), fontsize=7.5,
                color=plots.INK, ha="left" if m is not None else "right")
    ax.set_yticks(range(len(items)))
    ax.set_yticklabels([f"{s.split('_')[0]}  {FAULT_LABEL.get(f, f)}" for s, f, _, _ in reversed(items)],
                       fontsize=8.5)
    ax.set_xscale("log")
    ax.set_xlim(lo, hi * 1.3)
    ax.set_xticks([0.1, 1, 10, 100, 1000])
    ax.set_xticklabels(["6 min", "1 h", "10 h", "4 days", "6 weeks"])
    ax.set_xlabel("time from the slip to someone knowing about it (log scale)")
    ax.set_ylim(-0.7, len(items) - 0.3)
    ax.grid(axis="y", visible=False)
    ax.scatter([], [], s=50, color=COL[AGENT], marker="o", label=LBL[AGENT])
    ax.scatter([], [], s=50, color=COL[MANUAL], marker="s", label=LBL[MANUAL])
    ax.legend(loc="lower right", fontsize=8)
    ax.set_title("How long a slip goes unnoticed", loc="left")
    return _save(fig, "life_detection.png")


def basis_figure(res):
    stages = list(STAGE)
    panels = [("hours_above_mol", "hours above the maximum\noperating level (MOL)", "{:.0f}"),
              ("drawdown_breach_h", "hours lowering the pond faster\nthan the slope limit", "{:.0f}"),
              ("avg_pond_volume_Mm3", "average water held\n(million m³)", "{:.2f}")]
    fig, axs = plt.subplots(1, 3, figsize=(11.5, 3.9))
    w = 0.36
    for ax, (key, title, fmt) in zip(axs, panels):
        for j, st in enumerate((MANUAL, AGENT)):
            xs = [i + (j - 0.5) * (w + 0.03) for i in range(len(stages))]
            vals = [res[s][st]["r"].get(key) or 0 for s in stages]
            ax.bar(xs, vals, width=w, color=COL[st], label=LBL[st], zorder=3)
            for x, v in zip(xs, vals):
                ax.text(x, v, fmt.format(v), ha="center", va="bottom", fontsize=7.5, color=plots.INK)
        ax.set_xticks(range(len(stages)))
        ax.set_xticklabels(["Oper.", "C&M", "Closure", "Post-cl."], fontsize=8)
        ax.set_title(title, loc="left", fontsize=9.5)
        ax.grid(axis="x", visible=False)
    axs[0].legend(loc="upper left", fontsize=7.5)
    fig.suptitle("Inside the design basis, routine seasons (lower is better)", x=0.01, ha="left", fontsize=11,
                 color=plots.INK)
    return _save(fig, "life_design_basis.png")


def story_figure(res, scn):
    s = STORY[scn]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9.4, 5.4), sharex=True)
    for st in (MANUAL, AGENT):
        ser = res[scn][st]["series"]
        days = [x[0] for x in ser]
        a1.plot(days, [x[1] for x in ser], color=COL[st], ls=LS[st], lw=1.8, label=LBL[st])
        a2.plot(days, [x[2] for x in ser], color=COL[st], ls=LS[st], lw=1.8, label=LBL[st])
    starts = fault_starts(scn)
    for fault, t0h in starts.items():
        for a in (a1, a2):
            a.axvline(t0h / 24, color=plots.CRITICAL, lw=1, ls=(0, (4, 3)))
        a1.text(t0h / 24, a1.get_ylim()[1], f" {FAULT_LABEL[fault]} starts", fontsize=8, color=plots.CRITICAL,
                va="top")
        for st, yfrac in ((AGENT, 0.85), (MANUAL, 0.7)):
            d = res[scn][st]["r"]["detection_delay_h"].get(fault)
            if d is not None:
                td = (t0h + d) / 24
                a2.axvline(td, color=COL[st], lw=1, ls=LS[st])
                a2.text(td, a2.get_ylim()[0] + yfrac * (a2.get_ylim()[1] - a2.get_ylim()[0]),
                        f" {'agent' if st == AGENT else 'routine'} finds it (+{d:.1f} h)", fontsize=8,
                        color=plots.INK)
    if s["signal"] == "cp_volume_m3":
        from .params import P
        a2.axhline(P().cp_cap, color=plots.MUTED, lw=1, ls=(0, (4, 3)))
        a2.text(0, P().cp_cap, " full: overflows untreated", fontsize=8, color=plots.MUTED, va="bottom")
    a1.set_ylabel("pond level (m)")
    a2.set_ylabel(s["signal_lbl"])
    a2.set_xlabel("day")
    a1.legend(loc="lower left", fontsize=8)
    a1.set_title(textwrap.fill(f"{scn}: {LIFE[scn]['desc']}", 110), loc="left", fontsize=10)
    return _save(fig, f"{scn}.png")


# ---------------------------------------------------------------------------------------------------- text
def _fmt(v, unit="", nd=1):
    if v is None:
        return "not found"
    if isinstance(v, float) and nd == 0:
        return f"{v:,.0f}{unit}"
    return f"{v:,.{nd}f}{unit}" if isinstance(v, float) else f"{v:,}{unit}"


def summary_md(res):
    L = ["# Life-stage results: manual routine (today) vs agent", "",
         "Generated by `python run_demo.py --life`. Each row is a run of the closed-loop model. The **manual "
         "routine** does what an operating, maintenance and surveillance (OMS) manual prescribes, at the "
         "frequencies in `tsf/routine.py`. It lowers the pond at the manual's slope-limit rate and starts no pump "
         "for a trivial flow. The **agent** is the EAE application.", "",
         "Workload hours are model assumptions (`tsf/params.py`, `wk_*`), to be validated with a site's OMS "
         "manual.", "",
         "## Routine seasons (no faults)", "",
         "| Stage | Season | Workload h/week (manual / agent) | Hours above MOL | Slope-limit breach h | "
         "Avg water held Mm³ | Untreated release m³ |", "|---|---|---|---|---|---|---|"]
    for s in STAGE:
        m, a = res[s][MANUAL]["r"], res[s][AGENT]["r"]
        L.append(f"| {STAGE[s]} | {SEASONS[s]['desc']} | {m['workload_h_per_week']} / {a['workload_h_per_week']} | "
                 f"{m['hours_above_mol']} / {a['hours_above_mol']} | {m['drawdown_breach_h']} / "
                 f"{a['drawdown_breach_h']} | {m['avg_pond_volume_Mm3']} / {a['avg_pond_volume_Mm3']} | "
                 f"{m['untreated_release_m3']:,} / {a['untreated_release_m3']:,} |")
    L += ["", "## Routine slips", "",
          "| Slip | What happens | Found after (manual / agent) | Untreated release m³ | Slope-limit breach h | "
          "Hours above MOL | Workload h/week |", "|---|---|---|---|---|---|---|"]
    for k in SLIPS:
        m, a = res[k][MANUAL]["r"], res[k][AGENT]["r"]
        det = "; ".join(f"{FAULT_LABEL[f]}: {_fmt(m['detection_delay_h'].get(f), ' h')} / "
                        f"{_fmt(a['detection_delay_h'].get(f), ' h')}"
                        for f in sorted(set(m["detection_delay_h"]) | set(a["detection_delay_h"]))) or "–"
        L.append(f"| [{k}](../../docs/stories/{k}.md) | {LIFE[k]['desc']} | {det} | "
                 f"{m['untreated_release_m3']:,} / {a['untreated_release_m3']:,} | {m['drawdown_breach_h']} / "
                 f"{a['drawdown_breach_h']} | {m['hours_above_mol']} / {a['hours_above_mol']} | "
                 f"{m['workload_h_per_week']} / {a['workload_h_per_week']} |")
    L += ["", "**How to read the trade-offs:**",
          "- When the closure schedule is pushed faster than the slope limit (CL1), the agent falls behind the "
          "schedule (hours above MOL) rather than break the limit. The delay is visible on the HMI, for the "
          "engineer to accept or re-plan. The rushed crew keeps to the schedule and breaks the limit.",
          "- The manual crew sets its flows at each visit. Between visits the flows cannot follow the pond, so it "
          "overshoots the slope limit for some hours after each adjustment. The agent adjusts every 5 minutes.",
          "- In post-closure the agent costs slightly more hours, because it adds remote reviews. Its value there "
          "is finding problems weeks earlier, not saving time.", ""]
    return "\n".join(L)


def _extra_cost(res, k):
    """What the slip added under the manual routine beyond what it added under the agent (vs each one's season)."""
    base = LIFE[k]["season"]
    d = {st: {x: (res[k][st]["r"].get(x) or 0) - (res[base][st]["r"].get(x) or 0)
              for x in ("untreated_release_m3", "drawdown_breach_h", "hours_beach_below_target",
                        "hours_pp_above_amber", "hours_above_mol")} for st in (MANUAL, AGENT)}
    out = []
    for key, thr, txt in (("untreated_release_m3", 1, "{:,.0f} m³ untreated release"),
                          ("drawdown_breach_h", 2, "{:.0f} h over the slope limit"),
                          ("hours_pp_above_amber", 2, "{:.0f} h with pore pressure above amber"),
                          ("hours_beach_below_target", 24, "{:.0f} h of short beach"),
                          ("hours_above_mol", 12, "{:.0f} h above MOL")):
        v = d[MANUAL][key] - d[AGENT][key]
        if v >= thr:
            out.append(txt.format(v))
    return out


def catalogue_md(res):
    L = ["# Routine-slips catalogue", "",
         "Tailings dams rarely fail from events nobody could foresee. Most documented failures had warning signs "
         "that went unseen, or were seen and not acted on (UNEP / GRID-Arendal, *Mine Tailings Storage: Safety "
         "Is No Accident*, 2017). The standards (GISTM, ICOLD, a site's OMS manual and trigger-action plan) "
         "already say what to check. The gap is the time between checks, and the checks that slip.", "",
         "Each entry below is an ordinary slip, run through the same model twice: once with today's manual "
         "routine, once with the agent. Numbers are from `python run_demo.py --life`. They are drafts for "
         "teammates to fit real stories to: swap in a real incident and keep the mechanism.", "",
         "The last column is what the slip added under the manual routine beyond what it added under the agent, "
         "each measured against the same strategy's routine season with no slip.", "",
         "| ID | Stage | Slip | Found after (routine → agent) | Extra harm under the routine |", "|---|---|---|---|---|"]
    for k in SLIPS:
        m, a = res[k][MANUAL]["r"], res[k][AGENT]["r"]
        stage = STAGE[LIFE[k]["season"]]
        det = ", ".join(f"{_fmt(m['detection_delay_h'].get(f), ' h')} → {_fmt(a['detection_delay_h'].get(f), ' h')}"
                        for f in sorted(set(m["detection_delay_h"]) | set(a["detection_delay_h"]))) or "–"
        cons = _extra_cost(res, k)
        L.append(f"| [{k}](stories/{k}.md) | {stage} | {STORY[k]['slip']} | {det} | {'; '.join(cons) or '–'} |")
    L += ["", "Routine seasons and the full numbers: `results/life/summary.md`. Detection chart: "
              "`results/life/life_detection.png`.", ""]
    return "\n".join(L)


REAL_LINK = {
    "OP3_sump_pump_fault": "**A real case:** at Sino-Metals (Zambia, 2025) seepage and erosion went unchecked between "
                           "inspections. See its replay in [`docs/INCIDENTS.md`](../INCIDENTS.md).",
    "OP5_piping": "**A real case:** internal erosion through the wall at Sino-Metals (Zambia, 2025). See its replay in "
                  "[`docs/INCIDENTS.md`](../INCIDENTS.md).",
    "CM2_decant_blocked": "**A real case:** at Brumadinho (Brazil, 2019) a disconnected dewatering line went unnoticed "
                          "at an idle dam. See its replay in [`docs/INCIDENTS.md`](../INCIDENTS.md).",
}


def story_md(res, k):
    s, m, a = STORY[k], res[k][MANUAL]["r"], res[k][AGENT]["r"]
    b = {st: res[LIFE[k]["season"]][st]["r"] for st in (MANUAL, AGENT)}
    det = lambda r: "; ".join(f"{FAULT_LABEL[f]}: {_fmt(r['detection_delay_h'].get(f), ' h')}"
                              for f in r["detection_delay_h"]) or "–"
    rows = [("Found after", det(m), det(a), "–")]
    for lbl, key, unit in (("Untreated release", "untreated_release_m3", " m³"),
                           ("Hours lowering faster than the slope limit", "drawdown_breach_h", ""),
                           ("Hours above MOL", "hours_above_mol", ""),
                           ("Hours with pore pressure above amber", "hours_pp_above_amber", ""),
                           ("Hours with the beach short of target", "hours_beach_below_target", ""),
                           ("People's hours per week", "workload_h_per_week", "")):
        f_ = (lambda v: f"{v:,}{unit}")
        rows.append((lbl, f_(m.get(key, 0)), f_(a.get(key, 0)),
                     f"{f_(b[MANUAL].get(key, 0))} / {f_(b[AGENT].get(key, 0))}"))
    L = [f"# {k}", "", f"**Stage:** {STAGE[LIFE[k]['season']]}. **Run:** {LIFE[k]['desc']}.", "",
         f"![{k}](../../results/life/{k}.png)", "",
         "## The slip", "", s["slip"], "",
         "## Today's routine", "", s["manual"], "",
         "## With the agent", "", s["agent"], "",
         "## Why it matters", "", s["matters"], "",
         "## Numbers (same weather, same fault)", "",
         "| | Manual routine | Agent | Same season, no slip (manual / agent) |", "|---|---|---|---|"]
    L += [f"| {a_} | {b_} | {c_} | {d_} |" for a_, b_, c_, d_ in rows]
    L += ["", "Once a slip is found, the engineer may order the pond lowered for the rest of the season. That can "
              "leave the routine run with fewer hours above MOL or of short beach than its season without the slip."]
    L += ["", f"**Standard:** {s['ref']}.", ""]
    if k in REAL_LINK:
        L += [REAL_LINK[k], ""]
    return "\n".join(L)


def build(workers=None):
    res = run_all(workers)
    OUT.mkdir(parents=True, exist_ok=True)
    (DOCS / "stories").mkdir(parents=True, exist_ok=True)
    figs = [workload_figure(res), detection_figure(res), basis_figure(res)]
    figs += [story_figure(res, k) for k in SLIPS]
    (OUT / "summary.md").write_text(summary_md(res), encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps({k: {st: v["r"] for st, v in d.items()} for k, d in res.items()},
                                                 indent=1, default=lambda x: None if x != x else x))
    (DOCS / "FAILURE_CATALOGUE.md").write_text(catalogue_md(res), encoding="utf-8")
    for k in SLIPS:
        (DOCS / "stories" / f"{k}.md").write_text(story_md(res, k), encoding="utf-8")
    return res, figs
