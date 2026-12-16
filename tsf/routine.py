"""People's routine at the facility, for both strategies, and the workload it costs.

MANUAL ("today"): the surveillance and operating routine of a facility run by people on a schedule
(shift checks, daily walk-over and sump check, weekly spigot rotation, data review and report, monthly engineer
inspection, event inspections after heavy rain; a weekly crew session in care & maintenance; a quarterly visit
after closure). Actions only happen when a task is due, so a problem waits for the next task that can see it.

AGENT: EAE runs the equipment and watches every reading every 5 minutes. People keep the visual inspections
(walk-over, engineer inspection, post-closure visit), sign off the generated weekly record, answer HMI prompts
and do the inspections and repairs the agent asks for.

Frequencies and hours are ASSUMPTIONS in params.py (wk_*), to validate against an operation, maintenance and
surveillance (OMS) manual and industry contacts. Both strategies get the same visual inspections and the same
repair times, so the comparison isolates what the agent changes.
"""
import math

H = 3600.0
DAY = 86400.0

# name: (phases, interval_h, first_h, hours_param, on_site)
MANUAL_TASKS = {
    "shift_check":       ((0,), 8, 6, "wk_shift_check_h", True),      # level, pumps, valves; adjust
    "walkover":          ((0, 2), 24, 8, "wk_walkover_h", True),
    "walkover_weekly":   ((1,), 168, 32, "wk_walkover_h", True),
    "sump_check":        ((0, 2), 24, 9, "wk_sump_check_h", True),
    "spigot_rotation":   ((0,), 168, 34, "wk_spigot_rot_h", True),
    "data_review":       ((0, 1, 2), 168, 58, "wk_data_review_h", True),
    "report":            ((0, 1, 2), 168, 62, "wk_report_h", False),
    "engineer_insp":     ((0, 1, 2), 720, 350, "wk_engineer_insp_h", True),
    "pump_session":      ((1,), 168, 30, "wk_pump_session_h", True),   # C&M crew: level, decant, pumps, sump
    "dewatering_adjust": ((2,), 24, 7, "wk_shift_check_h", True),      # closure: set decant / pumps / treatment
    "site_visit":        ((3,), 2160, 1080, "wk_site_visit_h", True),  # post-closure, quarterly
    "report_quarterly":  ((3,), 2160, 1090, "wk_report_h", False),
}
AGENT_TASKS = {
    "walkover":          ((0, 2), 24, 8, "wk_walkover_h", True),      # visual inspections stay
    "walkover_weekly":   ((1,), 168, 32, "wk_walkover_h", True),
    "engineer_insp":     ((0, 1, 2), 720, 350, "wk_engineer_insp_h", True),
    "report_signoff":    ((0, 1, 2), 168, 62, "wk_report_signoff_h", False),
    "site_visit":        ((3,), 2160, 1080, "wk_site_visit_h", True),
    "report_signoff_m":  ((3,), 720, 100, "wk_report_signoff_h", False),
}
# what a person on site can see on a visual inspection, and what each check can find
VISUAL = ("walkover", "walkover_weekly", "engineer_insp", "site_visit", "pump_session")


class Workload:
    """Every hour of people's time, by task: (t, phase, task, hours)."""

    def __init__(self):
        self.items = []

    def log(self, t, phase, task, hours):
        self.items.append((t, phase, task, hours))

    def hours(self, phase=None):
        return sum(h for _, ph, _, h in self.items if phase is None or ph == phase)

    def by_task(self):
        out = {}
        for _, _, task, h in self.items:
            out[task] = out.get(task, 0.0) + h
        return out


class Routine:
    """The people's schedule for one strategy. tick() runs the tasks that are due and returns what they found
    (names of the fault types: spigot_block, sump_pump_fail, decant_block, piping, pp_creep, spillway_block).
    For the manual strategy it also holds the equipment settings people make by hand."""

    def __init__(self, p, manual, slips=None):
        self.p, self.manual = p, manual
        self.slips = slips or {}
        self.tasks = MANUAL_TASKS if manual else AGENT_TASKS
        self.next = {k: v[2] * H for k, v in self.tasks.items()}
        self.work = Workload()
        self.found = []                                    # (t, finding)
        self.phase = None
        # manual equipment settings
        self.spig = [True, False, True, False]
        self.spig_blocked_known = [False] * 4
        self.wall_week = False
        self.dec_pos = 0.0
        self.q_pump = 0.0
        self.treat_pos = 0.0
        self.sump_auto = [True, False]                     # pump 1 on its float switch, pump 2 manual standby
        self.sump_cmd = [False, False]
        self.reduce = False                                # engineer ordered the pond lowered (piping, trend)
        self.order = None                                  # one-off lowering order from the weekly review
        self.ru_review = None
        self.seep_review = None
        self.closure_t0, self.closure_h0 = 0.0, p.h_op
        self.rain24 = [0.0] * 288
        self.rain_i = 0
        self.event_armed = True
        self.event_due = None

    # --- slips ---
    def crew_away(self, t):
        a = self.slips.get("crew_away")
        return a is not None and a[0] * DAY <= t < (a[0] + a[1]) * DAY

    def skipped(self, task, t):
        sk = self.slips.get("skip", {})
        if task in sk:
            d0, d1 = sk[task]
            return d0 * DAY <= t < d1 * DAY
        return False

    # --- one scan ---
    def tick(self, s, t, phase):
        p = self.p
        if phase != self.phase:
            if phase == 2:
                self.closure_t0 = t
                self.closure_h0 = s["L1"] if not math.isnan(s["L1"]) else p.h_op
            self.phase = phase
            if phase != 0:
                self.spig = [False] * 4                       # no tailings outside operation
            if phase == 3:
                self.dec_pos = self.q_pump = self.treat_pos = 0.0   # decommissioned: spillway only
        # heavy-rain event inspection (manual): 24 h rain >= heavy_rain_mm, done the next morning
        self.rain24[self.rain_i] = s.get("rain", 0.0) * p.dt / H
        self.rain_i = (self.rain_i + 1) % len(self.rain24)
        r24 = sum(self.rain24)
        if self.manual and phase in (0, 1, 2):
            if r24 >= p.heavy_rain_mm and self.event_armed:
                self.event_armed, self.event_due = False, t + 12 * H
            elif r24 < 5.0:
                self.event_armed = True
        if self.event_due is not None and t >= self.event_due and not self.crew_away(t):
            self.work.log(t, phase, "event_insp", p.wk_event_insp_h)
            self._visual(s, t)
            self.event_due = None
        for name, (phases, every, _, hp, on_site) in self.tasks.items():
            if t < self.next[name]:
                continue
            every = self.slips.get("interval", {}).get(name, every)   # a task done less often than the manual says
            while self.next[name] <= t:
                self.next[name] += every * H
            if phase not in phases:
                continue
            if (on_site and self.crew_away(t)) or self.skipped(name, t):
                continue
            self.work.log(t, phase, name, getattr(p, hp))
            if name in VISUAL:
                self._visual(s, t)
            if self.manual:
                getattr(self, "_" + name, lambda s, t: None)(s, t)
        if self.manual:
            self._sump_floats(s)

    def _find(self, t, what):
        self.found.append((t, what))

    # --- what people see ---
    def _visual(self, s, t):
        for i in range(4):                                 # a spigot that should be running but is dry
            if self.spig[i] and not s["SPIG_FB%d" % (i + 1)] and s.get("slurry_on", True):
                self._find(t, "spigot_block")
                self.spig_blocked_known[i] = True
        if self.manual:
            self._spig_fix()
        if s.get("VIS_SPILL_DEBRIS", False):
            self._find(t, "spillway_block")
        if s["TURB"] > self.p.turb_visual:
            self._find(t, "piping")
        if self.manual:
            self._sump_check(s, t, log=False)

    # --- manual tasks ---
    def _shift_check(self, s, t):
        pass                                               # reclaim handled by FixedRulesController

    def _spigot_rotation(self, s, t):
        p, b = self.p, s["BEACH_SURVEY"]
        if b < p.beach_target - p.beach_band:
            pair = (0, 1)                                   # build the beach at the wall
        elif b > p.beach_target + p.beach_band:
            pair = (2, 3)
        else:
            self.wall_week = not self.wall_week
            pair = (0, 1) if self.wall_week else (2, 3)
        self.spig = [i in pair for i in range(4)]
        self._spig_fix()

    def _spig_fix(self):
        for side in (0, 1):                                 # use the other spigot on a side with a known block
            a, b = 2 * side, 2 * side + 1
            if self.spig[a] and self.spig_blocked_known[a] and not self.spig_blocked_known[b]:
                self.spig[a], self.spig[b] = False, True
            if self.spig[b] and self.spig_blocked_known[b] and not self.spig_blocked_known[a]:
                self.spig[b], self.spig[a] = False, True

    def _sump_check(self, s, t, log=False):
        p = self.p
        if not s["SUMP_AVAIL1"] or not s["SUMP_AVAIL2"] or (s["SUMP_FRAC"] >= p.sump_hh and not s["SUMP_RUN1"]):
            self._find(t, "sump_pump_fail")
        if s["SUMP_FRAC"] >= p.sump_hh:
            self.sump_auto = [True, True]                    # put the standby pump on its float switch too
            if s["SUMP_AVAIL1"] and s["SUMP_AVAIL2"]:
                self._find(t, "piping")                      # pumps fine but cannot keep up: more seepage
        if not s["SUMP_AVAIL1"]:
            self.sump_auto = [False, True]
        if s["TURB"] > p.turb_visual:
            self._find(t, "piping")

    def _data_review(self, s, t):
        p = self.p
        if self.phase == 0 and not math.isnan(s["L1"]) and s["L1"] > p.mol_op:
            self.order = p.h_op                              # pond above its MOL: engineer orders it lowered
        ru = (s["PP1"] + s["PP2"]) / 2 / p.pp_ref
        if (self.ru_review is not None and ru - self.ru_review > 0.05) or ru > p.ru_amber:
            self._find(t, "pp_creep")
        self.ru_review = ru
        h = s["L1"]
        exp = p.seep_k * max(h - p.seep_h0, 0.0) if not math.isnan(h) else 0.0
        if exp > 0.002 and s["SEEP_FLOW"] / exp > p.seep_ratio_warn:
            self._find(t, "piping")

    def _target(self, t):
        p = self.p
        if self.phase == 1:
            return p.h_op - 0.5
        if self.phase == 2:
            rate = self.slips.get("closure_rate", p.closure_rate)
            return max(p.closure_h_final, self.closure_h0 - rate * ((t - self.closure_t0) / DAY + 1.0))
        return p.h_op

    def _set_outflow(self, s, t, horizon_s):
        """Crew sets the decant valve (and pumps if the decant cannot do it) to reach the target by the next
        visit. They read the decant flow meter: a decant giving far less than its table is a blockage."""
        p = self.p
        h = s["L1"]
        if math.isnan(h):
            return
        if self.dec_pos > 0.05:
            exp = self.dec_pos * p.dec_k * math.sqrt(max(h - p.dec_inlet, 0.0))
            if exp > 0.05 and s["DEC_FLOW"] < 0.6 * exp:
                self._find(t, "decant_block")
        tgt = self._target(t) - (p.mol_reduce_m if self.reduce else 0.0)
        q = max((p.vol(h) - p.vol(min(tgt, h))) / horizon_s, 0.0)
        if not self.slips.get("rush_schedule"):             # the OMS manual's lowering rate (slope limit)
            dd = p.closure_dd if self.phase == 2 else p.max_dd
            q = min(q, p.mol_recover_frac * dd * p.area(h) / DAY)
        full = p.dec_k * math.sqrt(max(h - p.dec_inlet, 0.0))
        known_block = any(f == "decant_block" for _, f in self.found)
        dec_eff = full * (1.0 - (0.7 if known_block else 0.0))   # they know it is partly blocked
        self.dec_pos = min(q / dec_eff, 1.0) if dec_eff > 0.01 else 0.0
        self.q_pump = max(q - self.dec_pos * dec_eff, 0.0)
        if 0 < self.q_pump < p.q_start:                     # a pump has a minimum flow: start one only if worth it
            self.q_pump = p.q_start if self.q_pump >= 0.5 * p.q_start else 0.0
        self.treat_pos = min(p.permit_m3_day / DAY / p.treat_cap, 1.0) if s["cp_frac"] > 0.001 else 0.0

    def _pump_session(self, s, t):
        self._set_outflow(s, t, 7 * DAY)
        self._sump_check(s, t)
        self._data_review(s, t)

    def _dewatering_adjust(self, s, t):
        self._set_outflow(s, t, DAY)

    def _site_visit(self, s, t):
        self._sump_check(s, t)
        self._data_review(s, t)
        self.ru_review = None                               # a quarter apart: compare with the design line
        p = self.p
        ru = (s["PP1"] + s["PP2"]) / 2 / p.pp_ref
        h = s["L1"]
        if not math.isnan(h) and ru - 9.81 * p.kp * h / p.pp_ref > 0.08:
            self._find(t, "pp_creep")                        # 90 days of logger data show the rise

    def _sump_floats(self, s):
        """Local float switches (no remote monitoring): a pump on auto starts at sump_on and stops at sump_off."""
        p, f = self.p, s["SUMP_FRAC"]
        for i in range(2):
            if not self.sump_auto[i]:
                self.sump_cmd[i] = False
            elif f >= p.sump_on:
                self.sump_cmd[i] = True
            elif f <= p.sump_off:
                self.sump_cmd[i] = False

    def repaired(self, what):
        if what == "spigot_block":
            self.spig_blocked_known = [False] * 4
        if what == "sump_pump_fail":
            self.sump_auto = [True, False]
