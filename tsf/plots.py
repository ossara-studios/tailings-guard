"""Result figures (static PNG).

Colours: validated categorical slots 1-3 for the strategies (they also differ by line style and are
direct-labelled, so identity never depends on colour alone); the reserved status colours (green / amber /
orange / red, always with a text label) only for the inspection bands. Table view: results/summary.md.
"""
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .params import P  # noqa: E402
from .scenarios import STRATEGIES, STRATEGY_LABEL, SCENARIOS  # noqa: E402

COLOR = {"predictive": "#2a78d6", "reactive": "#eb6834", "fixed_rules": "#1baf7a"}
STYLE = {"predictive": "-", "reactive": "--", "fixed_rules": ":"}
SHORT = {"fixed_rules": "Fixed rules", "reactive": "EAE alone", "predictive": "EAE + optimizer"}
BAND_COLOR = ["#0ca30c", "#fab219", "#ec835a", "#d03b3b"]
BAND_NAME = ["green", "yellow", "orange", "red"]
CRITICAL, INK, MUTED, GRID, SURFACE = "#d03b3b", "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
from .plant import LOG_HEADER  # noqa: E402

_C = {n: i for i, n in enumerate(LOG_HEADER)}
I_DAY, I_LEVEL, I_RU, I_Q, I_DEM, I_RUNOFF = (_C[n] for n in ("day", "level_m", "ru", "q_pump", "demand",
                                                               "runoff_m3s"))
I_BAND = len(LOG_HEADER) + 4                       # rows: LOG_HEADER + mode, pending, alarms, score, band

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "font.size": 9, "axes.titlesize": 11, "axes.titlecolor": INK,
    "legend.frameon": False,
})


def _col(rows, i):
    return [r[i] for r in rows]


def storm_window(rows):
    """(start_day, end_day) of the rain in a run, from the runoff column; None if dry."""
    wet = [r[I_DAY] for r in rows if r[I_RUNOFF] > 1.0]      # about 0.5 mm/h: real rain, not drizzle
    return (wet[0], wet[-1]) if wet else None


def _band_spans(rows):
    """Consecutive runs of the same inspection band: (start_day, end_day, band)."""
    spans, start, cur = [], rows[0][I_DAY], rows[0][I_BAND]
    for r in rows[1:]:
        if r[I_BAND] != cur:
            spans.append((start, r[I_DAY], cur))
            start, cur = r[I_DAY], r[I_BAND]
    spans.append((start, rows[-1][I_DAY], cur))
    return spans


def scenario_figure(scn, runs, path, title=None):
    """runs: {strategy: rows}. Rows follow scenarios.CSV_HEADER."""
    p = P()
    fig, ax = plt.subplots(4, 1, figsize=(9, 8.6), sharex=True, gridspec_kw={"height_ratios": [3, 1.5, 1.3, 0.8]})
    cfg = SCENARIOS.get(scn, dict(storm=0, desc=""))
    sw = storm_window(runs["predictive"])
    if sw:
        for a in ax:
            a.axvspan(sw[0], sw[1], color=GRID, alpha=0.6, lw=0)
        ax[0].text((sw[0] + sw[1]) / 2, 0.97, "storm", transform=ax[0].get_xaxis_transform(), ha="center",
                   va="top", color=MUTED, fontsize=8)
    for st in STRATEGIES:
        rows = runs[st]
        d = _col(rows, I_DAY)
        kw = dict(color=COLOR[st], ls=STYLE[st], lw=2 if st == "predictive" else 1.6)
        peak = max(_col(rows, I_LEVEL))
        ax[0].plot(d, _col(rows, I_LEVEL), label=f"{STRATEGY_LABEL[st]}: peak {peak:.2f} m", **kw)
        ax[1].plot(d, _col(rows, I_Q), **kw)
        ax[2].plot(d, _col(rows, I_RU), **kw)
    ax[1].plot(_col(runs["predictive"], I_DAY), _col(runs["predictive"], I_DEM), color=MUTED, lw=0.8, alpha=0.7)
    ax[1].text(0.1, p.demand_mean - 0.18, "plant demand", color=MUTED, fontsize=8)
    ax[0].axhline(p.h_max, color=CRITICAL, lw=1, ls="--")
    ax[0].text(0.1, p.h_max + 0.04, f"limit {p.h_max:.1f} m (beach 60 m)", color=CRITICAL, fontsize=8)
    ax[0].axhline(p.h_hh, color=MUTED, lw=0.8, ls=":")
    ax[0].text(0.1, p.h_hh - 0.16, f"HH interlock {p.h_hh} m", color=MUTED, fontsize=8)
    for v, name in ((p.ru_amber, "amber"), (p.ru_red, "red")):
        c = MUTED if name == "amber" else CRITICAL
        ax[2].axhline(v, color=c, lw=0.8, ls="--")
        ax[2].text(0.1, v + 0.005, f"pore pressure {name}", color=c, fontsize=7)
    # inspection bands of the two EAE strategies
    for y, st in ((1, "predictive"), (0, "reactive")):
        for a, b, band in _band_spans(runs[st]):
            ax[3].barh(y, b - a, left=a, height=0.7, color=BAND_COLOR[max(band, 0)], lw=0)
        ax[3].text(-0.15, y, SHORT[st], ha="right", va="center", fontsize=7, color=INK,
                   transform=ax[3].get_yaxis_transform())
    ax[3].set_yticks([])
    ax[3].set_ylim(-0.6, 1.6)
    ax[3].grid(False)
    ax[3].set_ylabel("inspection\nrequest", fontsize=8)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in BAND_COLOR]
    ax[3].legend(handles, [f"{n} ({h})" for n, h in zip(BAND_NAME, ["weekly", "daily", "every shift", "within 1 h"])],
                 ncol=4, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.45))
    ax[0].set_ylabel("pond level (m)")
    ax[1].set_ylabel("reclaim flow (m³/s)")
    ax[2].set_ylabel("pore pressure ratio")
    ax[3].set_xlabel("day")
    ax[0].set_title(textwrap.fill(title or f"{scn.replace('_', ' ')}: {cfg['desc']}", 95), loc="left", pad=12)
    ax[0].legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def _bars(ax, values, labels=None, fmt="{:.0f}", unit=""):
    xs = range(len(STRATEGIES))
    for x, st in zip(xs, STRATEGIES):
        v = values[st]
        ax.bar(x, 0 if v is None else v, color=COLOR[st], width=0.6, zorder=3)
        txt = (labels or {}).get(st) or ("n/a" if v is None else fmt.format(v) + unit)
        ax.text(x, (0 if v is None else v), txt, ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_xticks(list(xs))
    ax.set_xticklabels([SHORT[s] for s in STRATEGIES], fontsize=8)
    ax.grid(axis="x", visible=False)


def strengths_figure(scn, runs, results, path, title=None):
    """Four panels a non-specialist can read: safety margin, pore pressure, early warning, water."""
    p = P()
    sw = storm_window(runs["predictive"])
    fig, ax = plt.subplots(2, 2, figsize=(10, 7.2))

    a = ax[0][0]
    _bars(a, {s: results[s]["peak_level_m"] for s in STRATEGIES}, fmt="{:.2f}", unit=" m")
    a.axhline(p.h_max, color=CRITICAL, lw=1, ls="--")
    a.text(-0.45, p.h_max + 0.03, "limit 8.0 m", color=CRITICAL, fontsize=8, ha="left")
    lo = min(results[s]["peak_level_m"] for s in STRATEGIES)
    a.set_ylim(min(p.h_op - 0.5, lo - 0.3), max(p.h_max + 0.6, max(results[s]["peak_level_m"] for s in STRATEGIES) + 0.3))
    a.set_title("Peak pond level (lower = more room before the dam limit)", loc="left", fontsize=10)

    a = ax[0][1]
    amber = {s: results[s]["hours_pp_above_amber"] for s in STRATEGIES}
    red = {s: results[s]["hours_pp_above_red"] for s in STRATEGIES}
    use_red = max(red.values()) > 0                         # show the trigger level that separates the strategies
    main, other, name, oname = (red, amber, "red", "amber") if use_red else (amber, red, "amber", "red")
    _bars(a, main, labels={s: f"{main[s]:.0f} h" + chr(10) + f"({oname}: {other[s]:.0f} h)" for s in STRATEGIES})
    a.set_ylim(0, max(max(main.values()) * 1.25, 10))
    a.set_ylabel("hours over 14 days")
    a.set_title(f"Hours dam-wall water pressure was above its {name} trigger", loc="left", fontsize=10)

    a = ax[1][0]
    lead, labels = {}, {}
    for st in STRATEGIES:
        fa = results[st].get("first_alert_day")
        if st == "fixed_rules":
            lead[st], labels[st] = None, "no early\nwarning"
        elif fa is None or not sw:
            lead[st], labels[st] = None, "none"
        else:
            lead[st] = (sw[0] - fa) * 24
            labels[st] = f"{lead[st]:.0f} h before" if lead[st] >= 0 else f"{-lead[st]:.0f} h after"
    _bars(a, {s: (max(v, 0.0) if v is not None else None) for s, v in lead.items()}, labels=labels)
    a.set_ylabel("hours before the rain starts")
    a.set_title("First dam-inspection request, relative to the storm", loc="left", fontsize=10)

    a = ax[1][1]
    _bars(a, {s: results[s]["makeup_m3"] for s in STRATEGIES}, fmt="{:,.0f}", unit=" m³")
    a.set_ylabel("m³ over 14 days")
    e = {s: results[s]["energy_MWh"] for s in STRATEGIES}
    a.set_title("Make-up water the plant had to buy", loc="left", fontsize=10)
    a.text(0.0, -0.28, textwrap.fill(f"Cost: pump energy {e['predictive']:.0f} MWh vs {e['fixed_rules']:.0f} MWh "
                                     "(fixed rules), for pumping ahead of the storm.", 70),
           transform=a.transAxes, fontsize=8, color=MUTED, va="top")
    fig.suptitle(textwrap.fill(title or f"{scn.replace('_', ' ')}: {SCENARIOS.get(scn, {}).get('desc', '')}", 110),
                 x=0.01, ha="left", fontsize=11, color=INK)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def capacity_figure(caps, path, real_mm, design_mm=200):
    """Largest version of the real 2015 storm each strategy absorbs without crossing the limit."""
    fig, ax = plt.subplots(figsize=(9, 3.4))
    for y, c in enumerate(reversed(caps)):
        st = c["strategy"]
        ax.barh(y, c["storm_mm"], color=COLOR[st], height=0.55, zorder=3)
        ax.text(c["storm_mm"] + 3, y, f"{c['storm_mm']} mm" + (" or more" if c["capped"] else ""), va="center",
                fontsize=9, color=INK)
    ax.set_yticks(range(len(caps)))
    ax.set_yticklabels([SHORT[c["strategy"]] for c in reversed(caps)], fontsize=9)
    for x, name in ((real_mm, f"real 2015 storm ({real_mm:.0f} mm)"), (design_mm, f"design storm ({design_mm} mm)")):
        ax.axvline(x, color=CRITICAL if x == design_mm else MUTED, ls="--", lw=1)
        ax.text(x, len(caps) - 0.45, name, ha="center", va="bottom", fontsize=8,
                color=CRITICAL if x == design_mm else MUTED)
    ax.set_xlabel("wettest 48 h of rain the pond survives without crossing the 8.0 m limit (mm)")
    ax.set_xlim(0, max(c["storm_mm"] for c in caps) * 1.18)
    ax.set_ylim(-0.6, len(caps) - 0.1)
    ax.grid(axis="y", visible=False)
    ax.set_title("How big a storm can each strategy survive? (real March 2015 Atacama storm, scaled)", loc="left",
                 pad=22)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def overview_figure(rows, path):
    """Grouped bars: hours the pond spent above the level limit, per scenario and strategy."""
    scns = [s for s in SCENARIOS if s != "S11_dry_baseline"]
    get = {(r["scenario"], r["strategy"]): r["hours_above_limit"] for r in rows}
    fig, ax = plt.subplots(figsize=(12, 4.4))
    w = 0.26
    for j, st in enumerate(STRATEGIES):
        xs = [i + (j - 1) * (w + 0.02) for i in range(len(scns))]
        vals = [get.get((s, st), 0) for s in scns]
        ax.bar(xs, vals, width=w, color=COLOR[st], label=STRATEGY_LABEL[st], zorder=3)
        for x, v in zip(xs, vals):
            if st == "predictive":
                ax.text(x, v + 2, f"{v:.0f}", ha="center", fontsize=7, color=INK)
    ax.set_xticks(range(len(scns)))
    ax.set_xticklabels([s.split("_", 1)[0] + "\n" + textwrap.fill(s.split("_", 1)[1].replace("_", " "), 12)
                        for s in scns], fontsize=7)
    ax.set_ylabel("hours above level limit (14 days)")
    ax.set_title("Time the pond spent above the 8.0 m limit (lower is safer)", loc="left")
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
