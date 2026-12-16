"""Control strategies.

FixedRulesController  baseline: constant reclaim, operator-style manual drawdown on the level alarm.
EAEController         the EAE application, built from the IEC 61499-style function blocks in eae_fbs.py.
                      use_optimizer=False -> 'reactive' strategy (level control only).
                      use_optimizer=True  -> 'predictive' strategy (optimizer setpoints, checked by EAE).
"""
import math

from .eae_fbs import TSF_WaterControl, MODE_NAME, alarm_names
from .params import P


def _ok(x):
    return x is not None and not math.isnan(x)


class FixedRulesController:
    """Constant reclaim at the plant's mean demand. When the high-level alarm on transmitter L1 is on,
    the operator starts a manual drawdown at full pump capacity after their response time and stops it
    once the level is 0.5 m below the alarm. A lowering ordered by the engineer (weekly review) is pumped at the
    OMS manual's rate: MOL_RECOVER_FRAC of the drawdown limit, like the agent. Only the pump's own low-level
    trip, no other limits."""
    name = "fixed_rules"

    def __init__(self, p: P, operator):
        self.p, self.op = p, operator
        self.alarm_t = None
        self.drawdown = False
        self.reduce = False                  # engineer ordered the pond lowered (piping / pressure trend found)
        self.lowering = False
        self.lower_to = None
        self.mode_log, self.events = [], []

    def scan(self, s, rec=None):
        p, t, l1 = self.p, s["t"], s["L1"]
        if _ok(l1) and l1 > p.h_alarm:
            if self.alarm_t is None:
                self.alarm_t = t
                self.events.append((t, "LEVEL_H"))
            if not self.drawdown and self.op.has_reacted(self.alarm_t, t):
                self.drawdown = True
        elif _ok(l1) and l1 < p.h_alarm - 0.5:
            self.drawdown, self.alarm_t = False, None
        elif not self.drawdown:
            self.alarm_t = None
        tgt = None                                        # a lowering ordered by the engineer: pump down
        if self.reduce:                                   # piping / pressure trend: hold 0.5 m lower
            tgt = p.h_op - p.mol_reduce_m
        if self.lower_to is not None:                     # weekly review found the pond above its MOL
            tgt = self.lower_to if tgt is None else min(tgt, self.lower_to)
        if tgt is not None and _ok(l1):
            self.lowering = l1 > (tgt if self.lowering else tgt + 0.1)
            if s["cp_frac"] >= p.cp_high:
                self.lowering = False                     # nowhere to put the water: wait
            if not self.lowering and self.lower_to is not None and l1 <= self.lower_to:
                self.lower_to = None                      # order carried out
        q = p.demand_mean
        if self.lowering:
            q = p.demand_mean + p.mol_recover_frac * p.max_dd * p.area(l1) / 86400
        if self.drawdown:
            q = s["pump_cap"]
        if _ok(l1) and l1 < p.h_min + 0.3:
            q = 0.0
        mode = "MANUAL_DRAWDOWN" if (self.drawdown or self.lowering) else "FIXED"
        self.mode_log.append(mode)
        return max(0.0, min(q, s["pump_cap"])), dict(mode=mode, alarms=[], pending=False)


class EAEController:
    """Adapter between the simulator's sensor dict and the EAE function blocks in eae_fbs.py.

    All control decisions are made by TSF_WaterControl. This class only converts inputs (NaN -> bad quality,
    operator answers -> HMI APPROVE/REJECT) and outputs (alarm word -> names, mode INT -> name), and keeps the
    logs the metrics use. EAE does the same conversions in its OPC UA and HMI wiring."""

    def __init__(self, p: P, operator, use_optimizer=True, make=None):
        self.p, self.op = p, operator
        self.use_opt = use_optimizer
        self.name = "predictive" if use_optimizer else "reactive"
        self.fb = TSF_WaterControl(p, use_optimizer, make)
        self.h_last = p.h_op                 # EAE's validated level (what the optimizer receives)
        self.active = set()
        self.events = []                     # (t, alarm) on each alarm's rising edge
        self.mode_log = []

    prompts = property(lambda self: self.fb.gate.PROMPTS)
    approvals = property(lambda self: self.fb.gate.APPROVALS)
    rejections = property(lambda self: self.fb.gate.REJECTIONS)

    def scan(self, s, rec=None):
        f, t = self.fb, s["t"]
        f.T = t
        f.L1, f.L1_OK = (s["L1"], True) if _ok(s["L1"]) else (0.0, False)
        f.L2, f.L2_OK = (s["L2"], True) if _ok(s["L2"]) else (0.0, False)
        f.PP1, f.PP1_OK = (s["PP1"], True) if _ok(s["PP1"]) else (0.0, False)
        f.PP2, f.PP2_OK = (s["PP2"], True) if _ok(s["PP2"]) else (0.0, False)
        q_out = s["Qpump"] + s.get("DEC_FLOW", 0.0)        # measured pond outflow: reclaim pumps + decant
        f.QPUMP, f.RAIN, f.CAP, f.DEMAND, f.CP_FRAC = q_out, s["rain"], s["pump_cap"], s["demand"], s["cp_frac"]
        f.REC_VALID = True                    # EAE wires TRUE; "no recommendation yet" is Rec.T = -1E18
        if rec is not None:
            f.REC_T, f.REC_Q, f.REC_INFEASIBLE = rec["t"], rec["q"], bool(rec.get("infeasible"))
        else:
            f.REC_T, f.REC_Q, f.REC_INFEASIBLE = -1e18, 0.0, False
        # the operator answers an open prompt (or one this scan would open) on the HMI
        g = f.gate
        a = self.op.answer(g.PROMPT_T if g.PROMPT_ACTIVE else t, t)
        f.APPROVE, f.REJECT = a == "approve", a == "reject"
        f.run()

        alarms = set(alarm_names(f.ALARMS, f.v1.STATUS, f.v2.STATUS))
        for name in alarms - self.active:
            self.events.append((t, name))
        self.active = alarms
        self.h_last = f.H
        mode = MODE_NAME[f.MODE]
        self.mode_log.append(mode)
        return f.Q_SP, dict(h=f.H, ru=f.RU, rate=f.RATE if f.QIN_VALID else None,
                            qin=f.QIN if f.QIN_VALID else None, mode=mode, alarms=sorted(alarms),
                            pending=f.PENDING)
