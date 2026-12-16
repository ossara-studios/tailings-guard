"""HMI mock-ups for eae/HMI_SPEC.md, drawn from real agent runs (every number on a screen is a block output or an
instrument reading at that moment of that run).

Style: high-performance HMI (ISA-101). Grey process graphics, colour only for abnormal states, and every status
colour carries its text label, so nothing depends on colour alone.

    python run_demo.py --hmi-mockups     -> eae/hmi/<screen>.png
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt                                   # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle, Polygon   # noqa: E402

from . import application                                        # noqa: E402
from .eae_fbs import ALARM_BITS, ALARM2_BITS, BAND_NAME, ST_NAMES   # noqa: E402
from .scenarios import run_full                                   # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "eae" / "hmi"
W, H = 16.0, 9.0                                                  # inches at 100 dpi -> 1600 x 900 px

BG, PANEL, EDGE = "#e6e6e3", "#fcfcfb", "#b9b9b4"
INK, INK2, MUTED = "#2b2b2b", "#5c5c58", "#8d8d88"
PROC, PROC_DARK, WATER = "#c9c9c4", "#7d7d78", "#a9b8c6"
STATUS = ["#0ca30c", "#fab219", "#ec835a", "#d03b3b"]             # good, warning, serious, critical
STATUS_LBL = ["NORMAL", "WATCH", "ACT", "URGENT"]
STAGE_LBL = ["Operation", "Care & maintenance", "Closure", "Post-closure"]
SITE_LBL = {"DESIGN_BASIS": "Design basis", "DAM_WALL": "Dam wall pressure", "SEEPAGE": "Seepage",
            "BEACH": "Beach", "EQUIPMENT": "Equipment", "INSTRUMENTS": "Instruments"}
TABS = ["Overview", "Pond", "Deposition", "Decant & treatment", "Seepage", "Pumps", "Approvals", "Event log",
        "Presenter"]


# ---------------------------------------------------------------------------------------------------- recording
def record(scn):
    """Runs the agent on a scenario and keeps a snapshot of the HMI-relevant outputs on every scan."""
    snaps = []
    orig = application.Site._scan_agent

    def wrapped(site, s, rec):
        cmd, info = orig(site, s, rec)
        m, f, ins = site.lcm, site.ctl.fb, site.insp
        el = site.elog
        snaps.append(dict(
            t=s["t"], day=s["t"] / 86400, phase=m.PHASE, pending=m.PHASE_PENDING, req=int(s.get("phase", 0)),
            h=f.H, mol=m.MOL, h_sp=m.H_SP, dd_max=m.DD_MAX, q_ff=m.Q_FF, reduced=m.REDUCED, rate=f.RATE,
            above=site.dbg.ABOVE_MOL, margin=site.dbg.MARGIN, mode=info["mode"], alarms=list(info["alarms"]),
            q_sp=cmd["q_set"], q_pump_sp=site.alloc.Q_PUMP_SP, q_dec_sp=site.alloc.Q_DEC_SP, cap=site.alloc.CAP,
            dec_cap=site.alloc.DEC_CAP, dec_pos=site.dec.POS, dec_flow=s["DEC_FLOW"], dec_blocked=site.dec.BLOCKED,
            spig=[site.dep.S1, site.dep.S2, site.dep.S3, site.dep.S4],
            spig_fb=[s["SPIG_FB1"], s["SPIG_FB2"], s["SPIG_FB3"], s["SPIG_FB4"]],
            spig_blocked=site.dep.SPIGOT_BLOCKED, spig_bl=list(getattr(site.dep, "blocked", [False] * 4)), beach=site.dep.BEACH_EST, beach_survey=s["BEACH_SURVEY"],
            beach_low=site.dep.BEACH_LOW, sump=s["SUMP_FRAC"], sp=[site.sump.P1, site.sump.P2],
            sump_fault=site.sump.PUMP_FAULT, sump_avail=[s["SUMP_AVAIL1"], s["SUMP_AVAIL2"]],
            seep=s["SEEP_FLOW"], ratio=site.seep.RATIO, turb=s["TURB"], anomaly=site.seep.ANOMALY,
            turb_high=site.seep.TURB_HIGH, piping=site.seep.PIPING, ru=f.RU, ru_slope=site.trend.RU_SLOPE,
            seep_slope=site.trend.SEEP_SLOPE, trend=site.trend.WARN, treat_pos=site.treat.POS,
            treat_flow=s["TREAT_FLOW"], treated_today=s["TREATED_TODAY"], permit=site.treat.PERMIT_REACHED,
            cp=s["cp_frac"], tank=s["tank_frac"], makeup=site.valve.POS, run=[s["RUN1"], s["RUN2"], s["RUN3"]],
            avail=[s["AVAIL1"], s["AVAIL2"], s["AVAIL3"]], speed=list(cmd["speed"]), qpump=s["Qpump"],
            p_disch=s["P_disch"], score=ins.SCORE, band=ins.BAND, due_t=ins.DUE_T, overdue=ins.OVERDUE,
            done=ins.DONE_COUNT, st=[site.surv.ST_BASIS, site.surv.ST_WALL, site.surv.ST_SEEP,
                                     site.surv.ST_BEACH, site.surv.ST_EQUIP, site.surv.ST_INSTR],
            overall=site.surv.ST_OVERALL, ev_count=el.COUNT, ev=[(el.E_T[k], el.E_CODE[k]) for k in range(5)],
            spill=s["SPILL_FLOW"], rain=s["rain"], demand=s["demand"]))
        return cmd, info
    application.Site._scan_agent = wrapped
    try:
        r, rows, plant, site = run_full(scn, "predictive")
    finally:
        application.Site._scan_agent = orig
    return snaps, site


def at(snaps, day):
    return min(snaps, key=lambda x: abs(x["day"] - day))


def window(snaps, day, back_days):
    return [x for x in snaps if day - back_days <= x["day"] <= day]


def ev_name(code):
    if code < 0:
        return ""
    return ALARM_BITS[code] if code < 32 else ALARM2_BITS[code - 32]


# ---------------------------------------------------------------------------------------------------- drawing kit
def frame(title, active, snap, scenario_note):
    fig = plt.figure(figsize=(W, H), dpi=100)
    fig.patch.set_facecolor(BG)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 160)
    ax.set_ylim(0, 90)
    ax.axis("off")
    ax.add_patch(Rectangle((0, 84), 160, 6, color="#d4d4d0", lw=0))
    ax.text(2, 87, "TAILINGS GUARD", fontsize=13, weight="bold", color=INK, va="center")
    ax.text(25, 87, title, fontsize=13, color=INK, va="center")
    stage = STAGE_LBL[max(snap["phase"], 0)]
    ax.text(100, 87, f"Stage: {stage}", fontsize=11, color=INK, va="center", weight="bold")
    d = snap["day"]
    ax.text(158, 87, f"Day {int(d)}  {int((d % 1) * 24):02d}:{int((d * 1440) % 60):02d}", fontsize=11,
            color=INK2, va="center", ha="right")
    x = 2
    for name in TABS:
        w = 2.2 + 0.95 * len(name)
        on = name == active
        ax.add_patch(FancyBboxPatch((x, 79.2), w, 3.6, boxstyle="round,pad=0.02,rounding_size=0.6",
                                    fc=PANEL if on else "#d9d9d5", ec=EDGE if on else "none", lw=1))
        ax.text(x + w / 2, 81, name, fontsize=9.5, ha="center", va="center", color=INK if on else INK2,
                weight="bold" if on else "normal")
        x += w + 1
    ax.text(2, 1.5, scenario_note, fontsize=8.5, color=MUTED, va="center")
    ax.text(158, 1.5, "Mock-up generated from the reference run (tsf/hmi_mockups.py)", fontsize=8.5,
            color=MUTED, va="center", ha="right")
    return fig, ax


def panel(ax, x, y, w, h, title=None):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.8", fc=PANEL, ec=EDGE, lw=1))
    if title:
        ax.text(x + 1.5, y + h - 2.2, title, fontsize=10.5, weight="bold", color=INK, va="center")


def badge(ax, x, y, level, text=None, w=11, h=3.2, fs=9):
    """Status chip: colour + word + shape mark, never colour alone."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.6", fc=STATUS[level],
                                ec="none"))
    mark = ["●", "▲", "◆", "■"][level]
    ax.text(x + w / 2, y + h / 2, f"{mark} {text or STATUS_LBL[level]}", fontsize=fs, ha="center", va="center",
            color="#ffffff" if level in (0, 3) else INK, weight="bold")


def value(ax, x, y, label, val, unit="", size=15):
    ax.text(x, y + 2.6, f"{label} ({unit})" if unit else label, fontsize=8.5, color=INK2, va="center")
    ax.text(x, y, f"{val}", fontsize=size, color=INK, va="center", weight="bold")


def button(ax, x, y, w, h, text, primary=False, danger=False):
    fc = "#3d5a73" if primary else ("#7a2e2e" if danger else "#dcdcd8")
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.6", fc=fc,
                                ec=EDGE if not (primary or danger) else "none", lw=1))
    ax.text(x + w / 2, y + h / 2, text, fontsize=9.5, ha="center", va="center",
            color="#ffffff" if (primary or danger) else INK, weight="bold")


def trend(fig, rect, xs, series, refs=(), ylabel="", ylim=None, note=None):
    """Small trend panel: process value(s) in dark grey, limits as labelled dashed lines (ISA-101)."""
    a = fig.add_axes(rect)
    a.set_facecolor(PANEL)
    for side in ("top", "right"):
        a.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        a.spines[side].set_color(EDGE)
    a.tick_params(colors=INK2, labelsize=8, length=2)
    a.grid(axis="y", color="#e4e4e0", lw=0.8)
    for ys, lbl, col, lw in series:
        a.plot(xs, ys, color=col, lw=lw, label=lbl)
    for y, lbl, col in refs:
        if isinstance(y, (list, tuple)):
            a.plot(xs, y, color=col, lw=1.2, ls=(0, (4, 3)))
            a.text(xs[-1], y[-1], f" {lbl}", fontsize=8, color=col, va="center")
        else:
            a.axhline(y, color=col, lw=1.2, ls=(0, (4, 3)))
            a.text(xs[-1], y, f" {lbl}", fontsize=8, color=col, va="center")
    if ylim:
        a.set_ylim(*ylim)
    a.set_xlim(xs[0], xs[-1])
    a.set_ylabel(ylabel, fontsize=8.5, color=INK2)
    a.set_xlabel("day", fontsize=8.5, color=INK2)
    if len(series) > 1:
        a.legend(fontsize=8, frameon=False, loc="upper left", labelcolor=INK2)
    if note:
        a.set_title(note, fontsize=9, color=INK2, loc="left")
    return a


def bar_gauge(ax, x, y, w, h, frac, label, marks=(), level=None, txt=None):
    ax.add_patch(Rectangle((x, y), w, h, fc="#efefec", ec=EDGE, lw=1))
    ax.add_patch(Rectangle((x, y), w, h * min(max(frac, 0), 1), fc=WATER if level in (None, 0) else STATUS[level],
                           ec="none"))
    for f, lbl in marks:
        ax.plot([x - 0.6, x + w + 0.6], [y + h * f] * 2, color=INK2, lw=1.2, ls=(0, (3, 2)))
        ax.text(x + w + 1, y + h * f, lbl, fontsize=8, color=INK2, va="center")
    ax.text(x + w / 2, y - 2, label, fontsize=8.5, color=INK2, ha="center")
    ax.text(x + w / 2, y + h + 1.5, txt if txt is not None else f"{100 * frac:.0f} %", fontsize=10, color=INK,
            ha="center", weight="bold")


def pump_icon(ax, x, y, running, available, label):
    col = PROC_DARK if running else PROC
    ax.add_patch(Circle((x, y), 2.4, fc=col, ec=INK2, lw=1))
    ax.add_patch(Polygon([[x - 1, y - 1.2], [x - 1, y + 1.2], [x + 1.4, y]], fc="#ffffff" if running else EDGE,
                         ec="none"))
    ax.text(x, y - 4, label, fontsize=8.5, ha="center", color=INK2)
    st = "RUN" if running else ("STOP" if available else "TRIPPED")
    if not available:
        badge(ax, x - 4.5, y + 3, 3, "TRIPPED", w=9, h=2.6, fs=8)
    else:
        ax.text(x, y + 4, st, fontsize=8.5, ha="center", color=INK, weight="bold")


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.png", facecolor=fig.get_facecolor())
    plt.close(fig)
    return OUT / f"{name}.png"


# ---------------------------------------------------------------------------------------------------- screens
def s1_overview(snaps, day, note):
    x = at(snaps, day)
    fig, ax = frame("Lifecycle overview: who is watching the pond", "Overview", x, note)
    # stage strip
    panel(ax, 2, 66, 156, 11, "Life stage")
    for i, lbl in enumerate(STAGE_LBL):
        on = i == x["phase"]
        ax.add_patch(Polygon([[8 + 37 * i, 68], [41 + 37 * i, 68], [44 + 37 * i, 70.5], [41 + 37 * i, 73],
                              [8 + 37 * i, 73], [11 + 37 * i, 70.5]], fc="#3d5a73" if on else "#dcdcd8", ec="none"))
        ax.text(26 + 37 * i, 70.5, lbl, fontsize=10, ha="center", va="center", color="#ffffff" if on else INK2,
                weight="bold" if on else "normal")
    ax.text(156, 74.6, "Stage change needs the operator's confirmation", fontsize=8.5, color=MUTED, ha="right")
    # status matrix
    panel(ax, 2, 20, 74, 44, "What the agent is watching (every 5 minutes)")
    for i, (name, lvl) in enumerate(zip(ST_NAMES, x["st"])):
        r, c = divmod(i, 2)
        bx, by = 4 + 36 * c, 50 - 11 * r
        ax.add_patch(FancyBboxPatch((bx, by), 34, 9, boxstyle="round,pad=0,rounding_size=0.6", fc="#f2f2ef",
                                    ec=EDGE, lw=1))
        ax.text(bx + 1.5, by + 6.3, SITE_LBL[name], fontsize=10, color=INK, weight="bold", va="center")
        badge(ax, bx + 1.5, by + 1.2, lvl, w=12, h=3)
    lvl = x["overall"]
    ax.text(4, 24.2, "Overall", fontsize=10, color=INK, weight="bold", va="center")
    badge(ax, 16, 22.6, lvl, w=14, h=3.2)
    ax.text(32, 24.2, f"Inspection band {BAND_NAME[x['band']]}  (score {x['score']:.0f})", fontsize=9.5, color=INK2,
            va="center")
    # key numbers
    panel(ax, 78, 20, 80, 44, "Pond")
    value(ax, 81, 54, "Pond level", f"{x['h']:.2f}", "m")
    value(ax, 101, 54, "Max operating level (MOL)", f"{x['mol']:.2f}", "m")
    value(ax, 131, 54, "Margin to MOL", f"{x['margin']:+.2f}", "m")
    value(ax, 81, 43, "Level target", f"{x['h_sp']:.2f}", "m")
    value(ax, 101, 43, "Outflow set-point", f"{x['q_sp']:.2f}", "m³/s")
    value(ax, 131, 43, "Control mode", x["mode"].replace("_", " ").title(), size=12)
    value(ax, 81, 32, "Seepage (measured / expected)", f"{x['ratio']:.2f}", "")
    value(ax, 101, 32, "Turbidity", f"{x['turb']:.0f}", "NTU")
    value(ax, 131, 32, "Beach (estimate)", f"{x['beach']:.0f}", "m")
    if x["reduced"]:
        badge(ax, 81, 22.5, 2, "HEAD REDUCED 0.5 m (engineer to clear)", w=40, h=3)
    # latest events
    panel(ax, 2, 4, 156, 14, f"Latest events  ({x['ev_count']} since start)")
    for k, (t, code) in enumerate(x["ev"][:4]):
        if code < 0:
            continue
        ax.text(4 + 39 * k, 9, f"day {t / 86400:.2f}", fontsize=9, color=INK2)
        ax.text(4 + 39 * k, 6.3, ev_name(code).replace("_", " ").lower(), fontsize=9.5, color=INK, weight="bold")
    return save(fig, "1_overview")


def s2_pond(snaps, day, note):
    x = at(snaps, day)
    win = window(snaps, day, 14)
    fig, ax = frame("Pond and design basis", "Pond", x, note)
    panel(ax, 2, 5, 102, 72)
    xs = [w["day"] for w in win]
    trend(fig, [0.06, 0.47, 0.56, 0.36], xs, [([w["h"] for w in win], "pond level", INK, 2)],
          refs=[([w["mol"] for w in win], "MOL", "#8a5a00"), ([w["h_sp"] for w in win], "target", MUTED),
                (7.7, "HH", "#8a2a2a")], ylabel="m", note="Level, last 14 days")
    trend(fig, [0.06, 0.09, 0.56, 0.28], xs,
          [([w["rate"] for w in win], "drop rate (24 h)", INK, 1.6)],
          refs=[([w["dd_max"] for w in win], "slope limit", "#8a2a2a")], ylabel="m/day", ylim=(-0.3, 0.3),
          note="Drawdown rate vs the stage's slope limit (below 0 = rising; storm rise off the scale)")
    panel(ax, 106, 5, 52, 72, "Design basis")
    value(ax, 109, 64, "Level", f"{x['h']:.2f}", "m")
    value(ax, 132, 64, "MOL", f"{x['mol']:.2f}", "m")
    badge(ax, 109, 55, 1 if x["above"] else 0, "ABOVE MOL" if x["above"] else "WITHIN MOL", w=20)
    value(ax, 109, 46, "Slope limit (this stage)", f"{x['dd_max']:.2f}", "m/day")
    value(ax, 109, 37, "Planned dewatering flow", f"{x['q_ff']:.2f}", "m³/s")
    value(ax, 109, 28, "Outflow set-point", f"{x['q_sp']:.2f}", "m³/s")
    ax.text(109, 19, "After a storm the agent lowers the pond\nat 90 % of the slope limit until it is\n"
            "back under MOL: it never trades dam\nstability for schedule.", fontsize=9, color=INK2, va="top")
    return save(fig, "2_pond")


def s3_deposition(snaps, day, note):
    x = at(snaps, day)
    win = window(snaps, day, 14)
    fig, ax = frame("Deposition: spigots and beach", "Deposition", x, note)
    panel(ax, 2, 5, 90, 72, "Plan view")
    ax.add_patch(Rectangle((8, 12), 78, 50, fc="#eeeeea", ec=EDGE))                     # impoundment
    ax.add_patch(Rectangle((8, 12), 78, 6, fc=PROC_DARK, ec="none"))                    # dam wall
    ax.text(47, 14.8, "DAM WALL", fontsize=9, color="#ffffff", ha="center", va="center", weight="bold")
    pond_y = 18 + 44 * min(max((x["beach"] - 40) / 100, 0.1), 0.9)
    ax.add_patch(Rectangle((8, pond_y), 78, 62 - pond_y, fc=WATER, ec="none"))
    ax.text(47, (pond_y + 62) / 2, "POND", fontsize=10, color=INK, ha="center", va="center")
    ax.annotate("", xy=(90, 18), xytext=(90, pond_y), arrowprops=dict(arrowstyle="<->", color=INK2))
    ax.text(88.5, (18 + pond_y) / 2, f"beach\n{x['beach']:.0f} m", fontsize=8.5, color=INK2, ha="right",
            va="center")
    pos = [(22, 20.5), (66, 20.5), (30, 59), (62, 59)]
    for i, (px, py) in enumerate(pos):
        cmd, fb = x["spig"][i], x["spig_fb"][i]
        blocked = x["spig_bl"][i]
        ax.add_patch(Circle((px, py), 2, fc=PROC_DARK if (cmd and fb) else PROC, ec=INK2))
        lbl = f"S{i + 1} " + ("wall" if i < 2 else "back")
        ax.text(px, py - 3.6 if i < 2 else py + 3.4, lbl, fontsize=8.5, ha="center", color=INK2)
        if blocked:
            badge(ax, px - 5, py + 2.4 if i < 2 else py - 5.6, 2, "BLOCKED", w=10, h=2.6, fs=8)
        else:
            ax.text(px + 2.8, py, "OPEN" if cmd else "closed", fontsize=8.5, va="center",
                    color=INK if cmd else MUTED, weight="bold" if cmd else "normal")
    panel(ax, 94, 40, 64, 37, "Beach length")
    xs = [w["day"] for w in win]
    trend(fig, [0.605, 0.47, 0.36, 0.28], xs,
          [([w["beach"] for w in win], "estimate", INK, 2)],
          refs=[(100, "target", MUTED), (60, "minimum", "#8a2a2a")], ylabel="m")
    panel(ax, 94, 5, 64, 33, "Agent")
    badge(ax, 97, 27, 2 if x["spig_blocked"] else 0, "SPIGOT BLOCKED" if x["spig_blocked"] else "SPIGOTS OK", w=22)
    badge(ax, 121, 27, 1 if x["beach_low"] else 0, "BEACH LOW" if x["beach_low"] else "BEACH OK", w=17)
    ax.text(97, 22, "Alternates wall / back spigots every 12 h to hold the beach\ntarget, swaps a blocked spigot "
            "for its partner within\n15 minutes, and asks the crew to clear it.", fontsize=9, color=INK2, va="top")
    button(ax, 97, 7, 26, 4, "Crew: spigot cleared")
    return save(fig, "3_deposition")


def s4_decant(snaps, day, note):
    x = at(snaps, day)
    win = window(snaps, day, 7)
    fig, ax = frame("Decant and treatment", "Decant & treatment", x, note)
    panel(ax, 2, 40, 76, 37, "Decant tower")
    value(ax, 5, 64, "Valve position", f"{100 * x['dec_pos']:.0f}", "%")
    value(ax, 28, 64, "Flow", f"{x['dec_flow']:.2f}", "m³/s")
    value(ax, 50, 64, "Set-point", f"{x['q_dec_sp']:.2f}", "m³/s")
    value(ax, 5, 53, "Capacity at this level", f"{x['dec_cap']:.2f}", "m³/s")
    badge(ax, 50, 51, 2 if x["dec_blocked"] else 0, "BLOCKED" if x["dec_blocked"] else "FLOWING", w=18)
    button(ax, 5, 43, 26, 4, "Crew: decant cleared")
    panel(ax, 80, 40, 78, 37, "Water treatment (discharge permit)")
    used = x["treated_today"] / 30000
    bar_gauge(ax, 86, 47, 6, 22, used, "permit used today", marks=[(1.0, "30 000 m³/day")],
              level=1 if x["permit"] else None, txt=f"{x['treated_today']:,.0f} m³")
    bar_gauge(ax, 112, 47, 6, 22, x["cp"], "contingency pond", marks=[(0.9, "high")])
    value(ax, 132, 64, "Treatment feed", f"{100 * x['treat_pos']:.0f}", "%")
    value(ax, 132, 54, "Treated flow", f"{x['treat_flow']:.2f}", "m³/s")
    if x["permit"]:
        badge(ax, 132, 45, 1, "PERMIT REACHED", w=22)
    panel(ax, 2, 5, 156, 33)
    xs = [w["day"] for w in win]
    trend(fig, [0.05, 0.09, 0.9, 0.28], xs,
          [([w["dec_flow"] for w in win], "decant flow", INK, 2),
           ([w["treat_flow"] for w in win], "treated flow", MUTED, 1.6)], ylabel="m³/s",
          note="Outflows, last 7 days")
    return save(fig, "4_decant_treatment")


def s5_seepage(snaps, day, note):
    x = at(snaps, day)
    win = window(snaps, day, 7)
    fig, ax = frame("Seepage and toe sump", "Seepage", x, note)
    panel(ax, 2, 40, 60, 37, "Toe sump")
    bar_gauge(ax, 8, 46, 8, 22, x["sump"], "sump level", marks=[(0.8, "high-high"), (0.6, "start"),
                                                                     (0.2, "stop")],
              level=2 if x["sump"] >= 0.8 else None)
    for i in range(2):
        pump_icon(ax, 36 + 14 * i, 58, x["sp"][i], x["sump_avail"][i], f"sump pump {i + 1}")
    if x["sump_fault"]:
        badge(ax, 30, 44, 2, "SUMP PUMP FAULT", w=26)
    panel(ax, 64, 40, 94, 37, "Seepage health")
    value(ax, 67, 64, "Seepage flow", f"{1000 * x['seep']:.0f}", "L/s")
    value(ax, 90, 64, "Measured / expected", f"{x['ratio']:.2f}", "")
    value(ax, 115, 64, "Turbidity", f"{x['turb']:.0f}", "NTU")
    value(ax, 67, 53, "7-day trend, seepage ratio", f"{x['seep_slope']:+.3f}", "/day", size=13)
    value(ax, 104, 53, "7-day trend, pore pressure", f"{x['ru_slope']:+.4f}", "/day", size=13)
    badge(ax, 67, 43, 2 if x["anomaly"] else 0, "SEEPAGE HIGH" if x["anomaly"] else "SEEPAGE NORMAL", w=22)
    badge(ax, 91, 43, 2 if x["turb_high"] else 0, "CLOUDY" if x["turb_high"] else "CLEAR", w=14)
    badge(ax, 107, 43, 3 if x["piping"] else 0, "PIPING WARNING" if x["piping"] else "NO PIPING", w=22)
    badge(ax, 131, 43, 1 if x["trend"] else 0, "TREND" if x["trend"] else "NO TREND", w=14)
    panel(ax, 2, 5, 156, 33)
    xs = [w["day"] for w in win]
    trend(fig, [0.05, 0.09, 0.42, 0.28], xs, [([w["ratio"] for w in win], "measured / expected", INK, 2)],
          refs=[(1.3, "warning", "#8a5a00")], note="Seepage ratio, last 7 days")
    trend(fig, [0.53, 0.09, 0.42, 0.28], xs, [([w["turb"] for w in win], "turbidity", INK, 2)],
          refs=[(25, "warning", "#8a5a00")], ylabel="NTU", note="Turbidity, last 7 days")
    return save(fig, "5_seepage")


def s6_pumps(snaps, day, note):
    x = at(snaps, day)
    win = window(snaps, day, 3)
    fig, ax = frame("Reclaim pumps and water supply", "Pumps", x, note)
    panel(ax, 2, 40, 96, 37, "Reclaim pump station")
    for i in range(3):
        pump_icon(ax, 16 + 26 * i, 60, x["run"][i], x["avail"][i], f"pump {i + 1}")
        ax.text(16 + 26 * i, 50, f"speed {100 * x['speed'][i]:.0f} %", fontsize=9, ha="center", color=INK2)
    value(ax, 5, 44, "Flow", f"{x['qpump']:.2f}", "m³/s", size=12)
    value(ax, 30, 44, "Set-point", f"{x['q_pump_sp']:.2f}", "m³/s", size=12)
    value(ax, 58, 44, "Discharge pressure", f"{x['p_disch']:.0f}", "kPa", size=12)
    button(ax, 82, 43, 14, 4, "Reset trip")
    panel(ax, 100, 40, 58, 37, "Plant water")
    bar_gauge(ax, 108, 47, 7, 22, x["tank"], "process water tank")
    value(ax, 126, 64, "Plant demand", f"{x['demand']:.2f}", "m³/s", size=12)
    value(ax, 126, 54, "Make-up valve", f"{100 * x['makeup']:.0f}", "%", size=12)
    panel(ax, 2, 5, 156, 33)
    xs = [w["day"] for w in win]
    trend(fig, [0.05, 0.09, 0.9, 0.28], xs, [([w["qpump"] for w in win], "reclaim flow", INK, 2),
                                             ([w["demand"] for w in win], "plant demand", MUTED, 1.4)],
          ylabel="m³/s", note="Reclaim flow vs plant demand, last 3 days")
    return save(fig, "6_pumps")


def s7_approvals(snaps, day, note):
    x = at(snaps, day)
    win = window(snaps, day, 7)
    fig, ax = frame("Approvals and inspections", "Approvals", x, note)
    panel(ax, 2, 40, 76, 37, "Waiting for you")
    if x["pending"]:
        ax.text(5, 69, "Stage change requested", fontsize=12, color=INK, weight="bold")
        ax.text(5, 64.5, f"{STAGE_LBL[x['phase']]}  →  {STAGE_LBL[x['req']]}", fontsize=12, color=INK)
        ax.text(5, 59, "On confirmation the agent applies the new stage's limits:\nMOL, level target, slope limit, "
                "equipment on/off.", fontsize=9, color=INK2, va="top")
        button(ax, 5, 44, 24, 5, "Confirm stage", primary=True)
        button(ax, 32, 44, 18, 5, "Not yet")
    else:
        ax.text(5, 66, "Nothing waiting.", fontsize=11, color=INK2)
    panel(ax, 80, 40, 78, 37, "Inspection")
    band = x["band"]
    ax.add_patch(Rectangle((84, 62), 60, 4, fc="#efefec", ec=EDGE))
    for b, (lo, hi) in enumerate([(0, 30), (30, 55), (55, 75), (75, 100)]):
        ax.add_patch(Rectangle((84 + 0.6 * lo, 62), 0.6 * (hi - lo), 1, fc=STATUS[b], ec="none"))
    ax.add_patch(Polygon([[84 + 0.6 * x["score"], 66.5], [83 + 0.6 * x["score"], 68.5],
                          [85 + 0.6 * x["score"], 68.5]], fc=INK))
    ax.text(84, 70.5, f"Score {x['score']:.0f} / 100", fontsize=11, color=INK, weight="bold")
    badge(ax, 115, 69, band, BAND_NAME[band], w=14)
    due_h = (x["due_t"] - x["t"]) / 3600
    value(ax, 84, 52, "Next inspection due in", f"{due_h:.0f}" if due_h < 72 else f"{due_h / 24:.1f}",
          "h" if due_h < 72 else "days")
    value(ax, 120, 52, "Inspections done", f"{x['done']}", "")
    if x["overdue"]:
        badge(ax, 84, 44, 2, "OVERDUE", w=14)
    button(ax, 132, 43, 23, 4.5, "Inspection done", primary=True)
    panel(ax, 2, 5, 156, 33)
    xs = [w["day"] for w in win]
    trend(fig, [0.05, 0.09, 0.9, 0.28], xs, [([w["score"] for w in win], "inspection score", INK, 2)],
          refs=[(30, "yellow", "#8a5a00"), (55, "orange", "#8a4a20"), (75, "red", "#8a2a2a")],
          ylim=(0, 100), note="Inspection score, last 7 days")
    return save(fig, "7_approvals_inspections")


def s8_events(snaps, day, note):
    x = at(snaps, day)
    fig, ax = frame("Event log (audit trail)", "Event log", x, note)
    panel(ax, 2, 5, 156, 72, f"Every new alarm and warning, with time  ({x['ev_count']} events)")
    rows, seen = [], set()
    for w in reversed(snaps[:snaps.index(x) + 1]):            # rebuild the list from the ring (newest first)
        for t, code in w["ev"]:
            if code >= 0 and (t, code) not in seen:
                seen.add((t, code))
                rows.append((t, code))
        if len(rows) >= 14:
            break
    rows = sorted(rows, reverse=True)[:14]
    ax.text(5, 70, "Time", fontsize=9.5, color=INK2, weight="bold")
    ax.text(30, 70, "Event", fontsize=9.5, color=INK2, weight="bold")
    ax.text(80, 70, "Word / bit", fontsize=9.5, color=INK2, weight="bold")
    ax.plot([4, 156], [68.5, 68.5], color=EDGE, lw=1)
    for i, (t, code) in enumerate(rows):
        y = 65 - 4.3 * i
        d = t / 86400
        ax.text(5, y, f"day {int(d)}  {int((d % 1) * 24):02d}:{int((d * 1440) % 60):02d}", fontsize=9.5,
                color=INK)
        ax.text(30, y, ev_name(code).replace("_", " ").lower(), fontsize=9.5, color=INK, weight="bold")
        ax.text(80, y, f"{'ALARMS' if code < 32 else 'ALARMS2'} bit {code % 32}", fontsize=9.5, color=INK2)
    ax.text(110, 65, "The same log feeds the generated monthly\nsurveillance report (GISTM evidence):\nno one "
            "writes it by hand.", fontsize=9.5, color=INK2, va="top")
    return save(fig, "8_event_log")


def s9_presenter(snaps, day, note):
    x = at(snaps, day)
    fig, ax = frame("Presenter panel (demo only)", "Presenter", x, note)
    panel(ax, 2, 40, 156, 37, "Start a fault in the model (writes TRUE to Model.Fault.*)")
    faults = ["PumpTrip", "L1Freeze", "LevelsLost", "ValveClosed", "Earthquake", "KillOptimizer", "SpigotBlock",
              "SumpPumpFail", "DecantBlock", "Piping", "PressureCreep", "SpillwayDebris"]
    for i, f in enumerate(faults):
        r, c = divmod(i, 6)
        button(ax, 5 + 25.5 * c, 62 - 10 * r, 23, 5.5, f, danger=True)
    panel(ax, 2, 5, 156, 33, "Crew and engineer actions")
    for i, (lbl, tip) in enumerate([("CrewRepair", "fixes everything found"),
                                    ("Spigot cleared", "DepositionControl.RESET"),
                                    ("Sump pump repaired", "SeepageControl.RESET"),
                                    ("Decant cleared", "DecantControl.RESET"),
                                    ("Accept seepage", "SeepageMonitor.RESET (engineer)"),
                                    ("Clear head reduction", "LifecycleManager.CLEAR (engineer)")]):
        r, c = divmod(i, 3)
        button(ax, 5 + 51 * c, 24 - 11 * r, 24, 5.5, lbl, primary=i == 0)
        ax.text(31 + 51 * c, 26.7 - 11 * r, tip, fontsize=8.5, color=INK2, va="center")
    return save(fig, "9_presenter")


def build():
    """Each screen at a moment of a reference run that shows what it is for."""
    out = []
    op5, _ = record("OP5_piping")
    t_ev = next((x["day"] for x in op5 if x["piping"]), 7.0)
    out.append(s1_overview(op5, t_ev + 0.1, "OP5_piping: seepage rising with cloudy water, piping warning raised"))
    out.append(s5_seepage(op5, t_ev + 0.1, "OP5_piping: the moment the agent raises the piping warning"))
    out.append(s8_events(op5, t_ev + 0.2, "OP5_piping: event log shortly after the warning"))
    rcl, _ = record("R_CL")
    out.append(s2_pond(rcl, 58.0, "R_CL: closure, three days after an 80 mm storm"))
    op1, _ = record("OP1_spigot_blocked")
    t_sp = next((x["day"] for x in op1 if x["spig_blocked"]), 3.5)
    out.append(s3_deposition(op1, t_sp + 0.05, "OP1_spigot_blocked: wall spigot S1 blocked, swapped for S2"))
    out.append(s6_pumps(op1, 12.0, "OP1_spigot_blocked: routine operation"))
    cl2, _ = record("CL2_storm_permit")
    t_pm = next((x["day"] for x in cl2 if x["permit"] and x["day"] > 20), 21.0)
    out.append(s4_decant(cl2, t_pm + 0.05, "CL2_storm_permit: closure storm, treatment held at the daily permit"))
    tph, _ = record("T_PHASE")
    t_pd = next((x["day"] for x in tph if x["pending"]), 5.0)
    out.append(s7_approvals(tph, t_pd + 0.01, "T_PHASE: the plant has stopped; closure waits for confirmation"))
    out.append(s9_presenter(tph, 10.0, "Presenter panel"))
    return out
