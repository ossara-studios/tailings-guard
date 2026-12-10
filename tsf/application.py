"""The site application: everything EAE runs each scan, for one strategy.

  status(s)      PumpStation STATUS: overpressure latch and available capacity (s["pump_cap"])
  scan(s, rec)   strategy logic (TSF_WaterControl or the fixed-rules baseline) -> reclaim flow setpoint,
                 PumpStation (pump run/speed commands), MakeupValveControl (valve position),
                 InspectionScheduler (score, band, due time) -> commands for the plant

The simulated operator answers approval prompts, resets overpressure trips and carries out inspections.
Offline runs, the Python EAE stand-in and the live demo all use this one class.
"""
import math

from .controller import FixedRulesController, EAEController
from . import eae_fbs
from .eae_fbs import BAND_NAME
from .params import P


def _ok(x):
    return x is not None and not math.isnan(x)


class Site:
    def __init__(self, p: P, strategy, operator, make=None):
        """make(name, p, **kw) builds an EAE block (default: the Python classes in eae_fbs.py)."""
        self.p, self.strategy, self.op = p, strategy, operator
        make = make or (lambda name, p, **kw: getattr(eae_fbs, name)(p, **kw))
        if strategy == "fixed_rules":
            self.ctl = FixedRulesController(p, operator)
        else:
            self.ctl = EAEController(p, operator, use_optimizer=(strategy == "predictive"), make=make)
        self.station = make("PumpStation", p)
        self.valve = make("MakeupValveControl", p)
        self.insp = None if strategy == "fixed_rules" else make("InspectionScheduler", p)
        self.active = set()
        self.events = []                                   # (t, alarm) rising edges of site-level alarms

    @property
    def h_last(self):
        """EAE's validated level, which EAE passes to the optimizer (the optimizer never reads field sensors)."""
        return getattr(self.ctl, "h_last", self.p.h_op)

    def status(self, s):
        p, st, t = self.p, self.station, s["t"]
        st.T, st.P_DISCH = t, s["P_disch"]
        st.AVAIL1, st.AVAIL2, st.AVAIL3 = s["AVAIL1"], s["AVAIL2"], s["AVAIL3"]
        st.RUN_FB1, st.RUN_FB2, st.RUN_FB3 = s["RUN1"], s["RUN2"], s["RUN3"]
        st.RESET = st.OVERPRESSURE and self.op.has_reacted(st.OVP_T, t)   # operator resets the trip on the HMI
        st.status()
        s["pump_cap"] = st.CAP

    def scan(self, s, rec=None):
        p, st, t = self.p, self.station, s["t"]
        q_sp, info = self.ctl.scan(s, rec)
        st.Q_SP = q_sp
        st.run()
        self.valve.TANK = s["tank_frac"]
        self.valve.run()

        site_alarms = set()
        if st.OVERPRESSURE:
            site_alarms.add("OVERPRESSURE_TRIP")
        if st.PUMP_FAULT:
            site_alarms.add("PUMP_FAULT")
        info["score"], info["band"] = -1.0, -1
        if self.insp is not None:
            f, ins = self.ctl.fb, self.insp
            ins.T, ins.RU, ins.H = t, f.RU, f.H
            ins.PP3_OK = _ok(s["PP3"])
            ins.PP3 = s["PP3"] if ins.PP3_OK else 0.0
            ins.LEVEL_OK = f.sel.LEVEL_OK
            ins.L1_FAULT, ins.L2_FAULT = f.sel.L1_FAULT, f.sel.L2_FAULT
            ins.PP_LOST, ins.AMBER, ins.HH = f.piezo.PP_LOST, f.piezo.AMBER, f.hhi.HH
            ins.RATE, ins.RATE_VALID = f.RATE, f.QIN_VALID
            ins.RAIN, ins.PGA = s["rain"], s["PGA"]
            ins.FC_RAIN72 = rec.get("fc_rain72", 0.0) if rec is not None else 0.0
            ins.FC_FRESH = f.wd.FRESH
            ins.DONE = self.op.inspects(ins.DUE_T, ins.DUE_SET_T, t)
            ins.run()
            info["score"], info["band"], info["overdue"] = ins.SCORE, ins.BAND, ins.OVERDUE
            if ins.BAND >= 2:
                site_alarms.add("INSPECT_" + BAND_NAME[ins.BAND])
            if ins.OVERDUE:
                site_alarms.add("INSPECTION_OVERDUE")
            if ins.EQ_LATCH:
                site_alarms.add("EARTHQUAKE")
        for a in site_alarms - self.active:
            self.events.append((t, a))
        self.active = site_alarms
        info["alarms"] = sorted(set(info["alarms"]) | site_alarms)
        cmd = dict(run=[st.RUN1, st.RUN2, st.RUN3], speed=[st.SPEED1, st.SPEED2, st.SPEED3], makeup=self.valve.POS,
                   q_set=q_sp)
        return cmd, info
