"""The site application: everything EAE runs each scan, for one strategy, plus the people's routine.

  status(s)      LifecycleManager (life stage -> limits, targets, equipment), PumpStation STATUS (overpressure
                 latch, pump capacity), OutflowAllocator STATUS (pumps + decant capacity) -> s["pump_cap"]
  scan(s, rec)   TSF_WaterControl (or the manual baseline) -> pond outflow, split over the reclaim pumps and the
                 decant; PumpStation, DecantControl, MakeupValveControl, DepositionControl (spigots),
                 SeepageControl (sump pumps), TreatmentControl; monitoring: DesignBasisGuard, SeepageMonitor,
                 SpillwayMonitor, TrendMonitor, InspectionScheduler, SurveillanceStatus, EventLog
                 -> commands for the plant (pumps and valves only)

strategy "fixed_rules" = today's manual routine: the reclaim pumps on fixed rules, everything else set by
people on their schedule (tsf/routine.py). The other strategies are the EAE agent.
The simulated operator answers prompts, resets trips and carries out inspections.
"""
import math

from .controller import FixedRulesController, EAEController
from . import eae_fbs
from .eae_fbs import BAND_NAME, ALARM2_BITS
from .params import P
from .routine import Routine

# agent alarm -> the fault type it detects (detection delay metric, crew dispatch)
DETECTS = {"SPIGOT_BLOCKED": "spigot_block", "SUMP_PUMP_FAULT": "sump_pump_fail", "DECANT_BLOCKED": "decant_block",
           "SEEPAGE_ANOMALY": "piping", "TURBIDITY_HIGH": "piping", "TREND_WARNING": "pp_creep",
           "PP_AMBER": "pp_creep", "SPILLWAY_BLOCKED": "spillway_block"}


def _ok(x):
    return x is not None and not math.isnan(x)


class Site:
    def __init__(self, p: P, strategy, operator, make=None, slips=None):
        """make(name, p, **kw) builds an EAE block (default: the Python classes in eae_fbs.py)."""
        self.p, self.strategy, self.op = p, strategy, operator
        make = make or (lambda name, p, **kw: getattr(eae_fbs, name)(p, **kw))
        self.manual = strategy == "fixed_rules"
        if self.manual:
            self.ctl = FixedRulesController(p, operator)
        else:
            self.ctl = EAEController(p, operator, use_optimizer=(strategy == "predictive"), make=make)
        self.station = make("PumpStation", p)
        self.valve = make("MakeupValveControl", p)
        self.routine = Routine(p, self.manual, slips)
        self.insp = None
        if not self.manual:
            self.lcm = make("LifecycleManager", p)
            self.alloc = make("OutflowAllocator", p)
            self.dbg = make("DesignBasisGuard", p)
            self.dec = make("DecantControl", p)
            self.dep = make("DepositionControl", p)
            self.sump = make("SeepageControl", p)
            self.seep = make("SeepageMonitor", p)
            self.spw = make("SpillwayMonitor", p)
            self.trend = make("TrendMonitor", p)
            self.treat = make("TreatmentControl", p)
            self.insp = make("InspectionScheduler", p)
            self.surv = make("SurveillanceStatus", p)
            self.elog = make("EventLog", p)
            self.apack2 = make("AlarmPack2", p)
        self.phase = 0
        self.active = set()
        self.alarms_now = set()
        self.events = []                                   # (t, alarm) rising edges of site-level alarms
        self.resets = set()                                # blocks the crew resets after a repair (one scan)
        self.insp_bands = []                               # band of each inspection done (workload)
        self.prompts_seen = 0
        self.phase_confirms = 0
        self.phase_confirm_t = []                          # times the operator approved a stage change
        self.word2 = 0

    @property
    def h_last(self):
        """EAE's validated level, which EAE passes to the optimizer (the optimizer never reads field sensors)."""
        return getattr(self.ctl, "h_last", self.p.h_op)

    @property
    def cap(self):
        return self.station.CAP if self.manual else self.alloc.CAP

    def optimizer_inputs(self):
        """What EAE passes to the IT layer on every step."""
        d = dict(level=self.h_last, cap=self.cap, phase=self.phase)
        if not self.manual:
            d.update(h_sp=self.lcm.H_SP, mol=self.lcm.MOL, q_ff=self.lcm.Q_FF, opt_on=self.lcm.OPT_ON,
                     phase=self.lcm.PHASE)
        return d

    def status(self, s):
        p, st, t = self.p, self.station, s["t"]
        req = int(s.get("phase", 0))
        if not self.manual:
            m = self.lcm
            m.T, m.PHASE_REQ, m.H = t, req, self.h_last
            ans = self.op.answer(m.PROMPT_T, t) if m.PHASE_PENDING else None
            m.CONFIRM = ans == "approve"
            if m.CONFIRM and m.PHASE_PENDING:
                self.phase_confirms += 1
                self.phase_confirm_t.append(t)
            m.MOL_REDUCE = self.seep.WARN or self.trend.WARN
            m.CLEAR = False
            m.run()
            self.phase = m.PHASE
        else:
            self.phase = req
        st.T, st.P_DISCH = t, s["P_disch"]
        st.AVAIL1, st.AVAIL2, st.AVAIL3 = s["AVAIL1"], s["AVAIL2"], s["AVAIL3"]
        st.RUN_FB1, st.RUN_FB2, st.RUN_FB3 = s["RUN1"], s["RUN2"], s["RUN3"]
        st.RESET = st.OVERPRESSURE and self.op.has_reacted(st.OVP_T, t)   # operator resets the trip on the HMI
        st.status()
        if not self.manual:
            a, m = self.alloc, self.lcm
            a.PUMP_CAP, a.H, a.PUMPS_ON, a.DECANT_ON, a.PLANT_ON = st.CAP, self.h_last, m.PUMPS_ON, m.DECANT_ON, m.PLANT_ON
            a.DEC_FACTOR = self.dec.DEC_FACTOR
            a.status()
        s["pump_cap"] = self.cap

    def scan(self, s, rec=None):
        if self.manual:
            return self._scan_manual(s, rec)
        return self._scan_agent(s, rec)

    # ------------------------------------------------------------------------------------------------------
    def _scan_manual(self, s, rec):
        p, st, t, r = self.p, self.station, s["t"], self.routine
        r.tick(s, t, self.phase)
        if self.phase == 0:
            self.ctl.reduce = r.reduce
            if r.order is not None:
                self.ctl.lower_to, r.order = r.order, None
            q_sp, info = self.ctl.scan(s, rec)
            q_pump, dec = q_sp, 0.0
        else:
            q_pump, dec = r.q_pump, r.dec_pos
            q_sp = q_pump
            self.ctl.mode_log.append("MANUAL")
            info = dict(mode="MANUAL", alarms=[], pending=False)
        st.Q_SP = q_pump
        st.run()
        self.valve.TANK = s["tank_frac"]
        self.valve.run()
        alarms = set()
        if st.OVERPRESSURE:
            alarms.add("OVERPRESSURE_TRIP")
        if st.PUMP_FAULT:
            alarms.add("PUMP_FAULT")
        self._edges(t, alarms)
        info["alarms"] = sorted(set(info["alarms"]) | alarms)
        info["score"], info["band"] = -1.0, -1
        cmd = dict(run=[st.RUN1, st.RUN2, st.RUN3], speed=[st.SPEED1, st.SPEED2, st.SPEED3], makeup=self.valve.POS,
                   q_set=q_sp, spig=list(r.spig), dec_pos=dec, sump_run=list(r.sump_cmd), treat_pos=r.treat_pos)
        return cmd, info

    # ------------------------------------------------------------------------------------------------------
    def _scan_agent(self, s, rec):
        p, st, t, m, f = self.p, self.station, s["t"], self.lcm, self.ctl.fb
        reset = self.resets
        self.resets = set()
        f.H_SP, f.DD_MAX, f.PLANT_ON, f.Q_FF = m.H_SP, m.DD_MAX, m.PLANT_ON, m.Q_FF
        q_sp, info = self.ctl.scan(s, rec)
        a = self.alloc
        a.Q_REQ = q_sp
        a.run()
        st.Q_SP = a.Q_PUMP_SP
        st.run()
        dc = self.dec
        dc.Q_SP, dc.DEC_FLOW, dc.H, dc.RESET = a.Q_DEC_SP, s["DEC_FLOW"], f.H, "decant_block" in reset
        dc.run()
        self.valve.TANK = s["tank_frac"]
        self.valve.run()
        dp = self.dep
        dp.T, dp.ENABLE, dp.BEACH_SURVEY, dp.H, dp.RESET = t, m.DEPOSITION_ON, s["BEACH_SURVEY"], f.H, "spigot_block" in reset
        dp.SFB1, dp.SFB2, dp.SFB3, dp.SFB4 = s["SPIG_FB1"], s["SPIG_FB2"], s["SPIG_FB3"], s["SPIG_FB4"]
        dp.run()
        sc = self.sump
        sc.SUMP, sc.RFB1, sc.RFB2, sc.AV1, sc.AV2 = s["SUMP_FRAC"], s["SUMP_RUN1"], s["SUMP_RUN2"], s["SUMP_AVAIL1"], s["SUMP_AVAIL2"]
        sc.RESET = "sump_pump_fail" in reset
        sc.run()
        sm = self.seep
        sm.H, sm.LEVEL_OK, sm.SEEP, sm.TURB = f.H, f.sel.LEVEL_OK, s["SEEP_FLOW"], s["TURB"]
        sm.RESET = "piping" in reset                        # engineer accepts the repaired seepage as the new normal
        sm.run()
        sw = self.spw
        sw.H, sw.SPILL_FLOW, sw.ENABLE, sw.RESET = f.H, s["SPILL_FLOW"], m.PHASE == 3, "spillway_block" in reset
        sw.run()
        tr = self.trend
        tr.ENABLE, tr.RU, tr.H, tr.SEEP_RATIO, tr.RESET = m.TREND_ON, f.RU, f.H, sm.RATIO, bool(reset & {"pp_creep", "piping"})
        tr.RAIN, tr.SEEP_OK = s["rain"], sm.RATIO_OK
        tr.run()
        tc = self.treat
        tc.ENABLE, tc.CP_FRAC, tc.TREATED_TODAY = m.TREAT_ON, s["cp_frac"], s["TREATED_TODAY"]
        tc.run()
        db = self.dbg
        db.H, db.MOL, db.LEVEL_OK = f.H, m.MOL, f.sel.LEVEL_OK
        db.run()

        # inspections (people do them when due; not while the crew is away)
        ins = self.insp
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
        ins.BEACH, ins.DD_MAX, ins.GREEN_S = dp.BEACH_EST, m.DD_MAX, m.INSP_GREEN_S
        ins.SEEP_WARN, ins.TREND_WARN, ins.ABOVE_MOL = sm.WARN, tr.WARN, db.ABOVE_MOL
        ins.DONE = self.op.inspects(ins.DUE_T, ins.DUE_SET_T, t) and not self.routine.crew_away(t)
        ins.run()
        if ins.DONE:
            self.insp_bands.append((t, ins.BAND))

        flags2 = [m.PHASE_PENDING, db.ABOVE_MOL, dp.SPIGOT_BLOCKED, dp.BEACH_LOW, dc.BLOCKED, sc.PUMP_FAULT,
                  sc.SUMP_HIGH, sc.OVERFLOW, sm.ANOMALY, sm.TURB_HIGH, sm.PIPING, tr.WARN, tc.PERMIT_REACHED,
                  sw.BLOCKED, st.OVERPRESSURE, st.PUMP_FAULT, ins.OVERDUE, ins.EQ_LATCH, ins.BAND == 2, ins.BAND == 3]
        ap = self.apack2
        for i, x in enumerate(flags2):
            setattr(ap, "A%d" % i, bool(x))
        ap.run()
        self.word2 = ap.ALARM_WORD
        sv = self.surv
        sv.H, sv.MOL, sv.ABOVE_MOL, sv.AMBER, sv.RED, sv.TREND_WARN = f.H, m.MOL, db.ABOVE_MOL, f.piezo.AMBER, f.piezo.RED, tr.WARN
        sv.SUMP_HIGH, sv.TURB_HIGH, sv.SEEP_ANOMALY, sv.SUMP_OVERFLOW = sc.SUMP_HIGH, sm.TURB_HIGH, sm.ANOMALY, sc.OVERFLOW
        sv.BEACH = dp.BEACH_EST
        sv.PUMP_FAULT, sv.OVERPRESSURE, sv.SPIGOT_BLOCKED, sv.DECANT_BLOCKED = st.PUMP_FAULT, st.OVERPRESSURE, dp.SPIGOT_BLOCKED, dc.BLOCKED
        sv.SUMP_PUMP_FAULT, sv.SPILL_BLOCKED = sc.PUMP_FAULT, sw.BLOCKED
        sv.L1_FAULT, sv.L2_FAULT, sv.LEVEL_LOST, sv.PP_LOST = f.sel.L1_FAULT, f.sel.L2_FAULT, f.safe.LEVEL_LOST, f.piezo.PP_LOST
        sv.INSP_BAND = ins.BAND
        sv.run()
        el = self.elog
        el.T, el.WORD1, el.WORD2 = t, f.ALARMS, self.word2
        el.run()

        site_alarms = {ALARM2_BITS[i] for i, x in enumerate(flags2) if x}
        site_alarms = {("INSPECT_" + BAND_NAME[ins.BAND]) if a.startswith("INSPECT_") else a for a in site_alarms}
        self._edges(t, site_alarms)
        self.alarms_now = site_alarms | set(info["alarms"])
        info["alarms"] = sorted(self.alarms_now)
        info["score"], info["band"], info["overdue"] = ins.SCORE, ins.BAND, ins.OVERDUE
        info["status"] = sv.ST_OVERALL
        self.routine.spig = [dp.S1, dp.S2, dp.S3, dp.S4]    # what people on a walk-over expect to see running
        self.routine.tick(s, t, self.phase)
        cmd = dict(run=[st.RUN1, st.RUN2, st.RUN3], speed=[st.SPEED1, st.SPEED2, st.SPEED3], makeup=self.valve.POS,
                   q_set=q_sp, spig=[dp.S1, dp.S2, dp.S3, dp.S4], dec_pos=dc.POS, sump_run=[sc.P1, sc.P2],
                   treat_pos=tc.POS)
        return cmd, info

    def _edges(self, t, alarms):
        for a in alarms - self.active:
            self.events.append((t, a))
        self.active = alarms

    def findings(self):
        """(t, fault type) for everything the strategy has noticed so far."""
        if self.manual:
            return list(self.routine.found)
        out = [(t, DETECTS[a]) for t, a in self.events if a in DETECTS]
        out += [(t, DETECTS[a]) for t, a in self.ctl.events if a in DETECTS]
        return sorted(out + list(self.routine.found))

    def repaired(self, what):
        """The crew has fixed `what` on site: reset the block that latched it."""
        self.resets.add(what)
        self.routine.repaired(what)
