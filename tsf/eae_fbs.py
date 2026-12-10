"""The EAE application as IEC 61499-style function blocks (Python reference for the port).

Each class is one basic function block, written so it maps 1:1 to Structured Text:
- data inputs and outputs are UPPER_CASE attributes, internal variables are lower_case attributes;
- run() is the algorithm triggered by the REQ event: it reads inputs, updates internals, writes outputs;
- only fixed-size arrays, LREAL, BOOL, INT and DWORD values: no None, no growing lists, no strings;
- time comes only from the plant's simulated time T (seconds), never from a wall clock.

TSF_WaterControl is the composite that wires the blocks in priority order. Constants come from
params.P; in EAE they become CAT parameters (see eae/params.csv).
"""
from .params import P

# Level transmitter status (INT)
ST_OK, ST_BAD_QUALITY, ST_OUT_OF_RANGE, ST_FROZEN, ST_SPIKE = 0, 1, 2, 3, 4
STATUS_NAME = ["OK", "BAD_QUALITY", "OUT_OF_RANGE", "FROZEN", "SPIKE"]

# Operating mode (INT)
M_LEVEL_CONTROL, M_PREDICTIVE, M_FALLBACK, M_SAFE, M_HH = 0, 1, 2, 3, 4
MODE_NAME = ["LEVEL_CONTROL", "PREDICTIVE", "FALLBACK", "SAFE", "HH"]

# Alarm word (DWORD): bit i is set while alarm ALARM_BITS[i] is active
ALARM_BITS = ["LEVEL_DISAGREE", "L1_FAULT", "L2_FAULT", "LEVEL_LOST", "PP_LOST", "FORECAST_CAPACITY",
              "OPTIMIZER_STALE", "LEVEL_HH", "APPROVAL_PENDING", "APPROVAL_REJECTED", "CP_HIGH",
              "DRAWDOWN_LIMIT", "PP_AMBER", "PP_RED", "DRY_RUN"]
BIT = {n: 1 << i for i, n in enumerate(ALARM_BITS)}

# Operator answer held by the ApprovalGate (INT)
ANS_NONE, ANS_APPROVE, ANS_REJECT = 0, 1, 2


class LevelSensorCheck:
    """SensorValidation for one level transmitter: signal quality, range, spike and frozen-value checks."""
    N = 24                                   # frozen-value window: 2 h of 5-min scans

    def __init__(self, p: P):
        self.LO, self.HI, self.SPIKE_M, self.FROZEN_TOL = p.lvl_lo, p.lvl_hi, p.lvl_spike_m, p.lvl_frozen_tol
        self.X, self.QUALITY_OK = 0.0, True                  # inputs
        self.OK, self.STATUS = False, ST_OK                   # outputs
        self.buf = [0.0] * self.N
        self.head = 0
        self.count = 0
        self.last_good = 0.0
        self.has_good = False

    def run(self):
        x = self.X
        if not self.QUALITY_OK:
            self.STATUS, self.OK = ST_BAD_QUALITY, False
            self.count, self.head = 0, 0
            return
        if not (self.LO <= x <= self.HI):
            self.STATUS, self.OK = ST_OUT_OF_RANGE, False
            return
        self.buf[self.head] = x
        self.head = (self.head + 1) % self.N
        if self.count < self.N:
            self.count += 1
        if self.count == self.N:
            mx = mn = self.buf[0]
            for i in range(1, self.N):
                if self.buf[i] > mx:
                    mx = self.buf[i]
                if self.buf[i] < mn:
                    mn = self.buf[i]
            if mx - mn < self.FROZEN_TOL:
                self.STATUS, self.OK = ST_FROZEN, False
                return
        if self.has_good and abs(x - self.last_good) > self.SPIKE_M:
            self.STATUS, self.OK = ST_SPIKE, False
            return
        self.last_good, self.has_good = x, True
        self.STATUS, self.OK = ST_OK, True


class LevelSelect:
    """Combines the two validated transmitters: average, or the higher one if they disagree by > 0.25 m."""

    def __init__(self, p: P):
        self.DISAGREE_M = p.lvl_disagree_m
        self.L1 = self.L2 = 0.0
        self.OK1 = self.OK2 = False                           # inputs
        self.H_MEAS, self.LEVEL_OK = 0.0, False               # outputs
        self.DISAGREE = self.L1_FAULT = self.L2_FAULT = False

    def run(self):
        self.DISAGREE = self.L1_FAULT = self.L2_FAULT = False
        self.LEVEL_OK = self.OK1 or self.OK2
        if self.OK1 and self.OK2:
            if abs(self.L1 - self.L2) > self.DISAGREE_M:
                self.H_MEAS = max(self.L1, self.L2)
                self.DISAGREE = True
            else:
                self.H_MEAS = 0.5 * (self.L1 + self.L2)
        elif self.OK1:
            self.H_MEAS, self.L2_FAULT = self.L1, True
        elif self.OK2:
            self.H_MEAS, self.L1_FAULT = self.L2, True


class SafeModeEstimator:
    """Level soft sensor. With a valid level it tracks it; with none (SAFE mode) it dead-reckons the level
    from a water-balance model (design tailings water, seepage, evaporation, rain gauge) and pump flow."""

    def __init__(self, p: P):
        self.p = p
        self.LEVEL_OK, self.H_MEAS, self.RAIN, self.QPUMP = False, 0.0, 0.0, 0.0   # inputs
        self.H, self.QIN_MODEL, self.LEVEL_LOST = p.h_op, 0.0, False                 # outputs
        self.v_est = p.vol(p.h_op)

    def run(self):
        p = self.p
        if self.LEVEL_OK:
            self.H, self.LEVEL_LOST = self.H_MEAS, False
            self.v_est = p.vol(self.H)
        else:
            a_est = p.area(p.level(self.v_est))
            self.QIN_MODEL = (p.slurry_q - p.seep_loss - p.evap_mm_d / 86400 / 1000 * p.pan_k * a_est
                              + self.RAIN / 3.6e6 * (p.catch * p.runoff + a_est))
            self.v_est = max(self.v_est + (self.QIN_MODEL - self.QPUMP) * p.dt, 0.0)
            self.H, self.LEVEL_LOST = p.level(self.v_est), True


class LevelControl:
    """Filtered level (30 min) and the conventional proportional level-control flow request."""

    def __init__(self, p: P):
        self.p = p
        self.H, self.DEMAND = p.h_op, 0.0                     # inputs
        self.H_FILT, self.Q = p.h_op, 0.0                     # outputs
        self.h_filt = p.h_op

    def run(self):
        p = self.p
        self.h_filt += (self.H - self.h_filt) * p.dt / (p.lc_tau_s + p.dt)
        self.H_FILT = self.h_filt
        self.Q = self.DEMAND + p.lc_gain * (self.h_filt - p.h_op)


class PiezoCheck:
    """SensorValidation for the two piezometers and the amber/red pore-pressure triggers (with deadband)."""

    def __init__(self, p: P):
        self.p = p
        self.PP1 = self.PP2 = 0.0
        self.Q1_OK = self.Q2_OK = True                        # inputs
        self.RU, self.PP_LOST, self.AMBER, self.RED = 0.0, False, False, False      # outputs
        self.ru_last = 0.0
        self.amber = self.red = False

    def run(self):
        p = self.p
        hi = 3 * p.pp_ref
        s, n = 0.0, 0
        if self.Q1_OK and 0.0 <= self.PP1 <= hi:
            s, n = s + self.PP1, n + 1
        if self.Q2_OK and 0.0 <= self.PP2 <= hi:
            s, n = s + self.PP2, n + 1
        if n > 0:
            ru = s / n / p.pp_ref
            self.PP_LOST = False
        else:
            ru = max(self.ru_last, p.ru_amber + p.ru_hyst)    # no valid piezometer: assume at least amber
            self.PP_LOST = True
        self.ru_last = ru
        self.amber = ru > (p.ru_amber - p.ru_hyst if self.amber else p.ru_amber)
        self.red = ru > (p.ru_red - p.ru_hyst if self.red else p.ru_red)
        self.RU, self.AMBER, self.RED = ru, self.amber, self.red


class InflowEstimator:
    """Net inflow to the pond (excluding pumping) from a least-squares level slope over the last 12 h:
    Qin = mean pump flow + area x dh/dt, then a 4 h low-pass. In SAFE mode the soft-sensor model is used."""

    def __init__(self, p: P):
        self.p = p
        self.N = int(p.inflow_window_s / p.dt)
        self.N_MIN = int(p.inflow_min_s / p.dt)
        self.TAU = p.inflow_tau_s
        self.T = self.H = self.QPUMP = self.QIN_MODEL = 0.0
        self.LEVEL_OK = False                                 # inputs
        self.RATE, self.QIN, self.VALID = 0.0, 0.0, False     # outputs (RATE in m/day, + = falling)
        self.tb, self.hb, self.qb = [0.0] * self.N, [0.0] * self.N, [0.0] * self.N
        self.head = 0
        self.count = 0
        self.qin_f = 0.0
        self.has_qin_f = False

    def run(self):
        p = self.p
        if not self.LEVEL_OK:
            self.QIN = self.QIN_MODEL
            self.RATE = (self.QPUMP - self.QIN) / p.area(self.H) * 86400
            self.VALID = True
            return
        self.tb[self.head], self.hb[self.head], self.qb[self.head] = self.T, self.H, self.QPUMP
        self.head = (self.head + 1) % self.N
        if self.count < self.N:
            self.count += 1
        n = self.count
        if n < self.N_MIN:
            self.VALID = False
            return
        start = (self.head - n) % self.N                      # oldest sample
        st = sh = sq = 0
        for k in range(n):
            i = (start + k) % self.N
            st += self.tb[i]
            sh += self.hb[i]
        tm, hm = st / n, sh / n
        sxx = sxy = 0
        for k in range(n):
            i = (start + k) % self.N
            d = self.tb[i] - tm
            sxx += d * d
        for k in range(n):
            i = (start + k) % self.N
            sxy += (self.tb[i] - tm) * (self.hb[i] - hm)
        for k in range(n):
            sq += self.qb[(start + k) % self.N]
        slope = sxy / sxx                                     # m/s
        qin_raw = sq / n + p.area(hm) * slope
        if self.has_qin_f:
            self.qin_f = self.qin_f + (qin_raw - self.qin_f) * p.dt / (self.TAU + p.dt)
        else:
            self.qin_f, self.has_qin_f = qin_raw, True
        self.RATE, self.QIN, self.VALID = -slope * 86400, self.qin_f, True


class Watchdog:
    """The optimizer recommendation is fresh if it is no older than WATCHDOG_S."""

    def __init__(self, p: P):
        self.WATCHDOG_S = p.watchdog_s
        self.T, self.REC_T, self.REC_VALID = 0.0, 0.0, False  # inputs
        self.FRESH = False                                    # output

    def run(self):
        self.FRESH = self.REC_VALID and self.REC_T > -1e17 and self.T - self.REC_T <= self.WATCHDOG_S


class ModeSelect:
    """Chooses the flow request: optimizer recommendation (PREDICTIVE), level control (LEVEL_CONTROL or
    FALLBACK when the optimizer is stale), or level control on the soft sensor (SAFE)."""

    def __init__(self, p: P, use_optimizer=True):
        self.USE_OPT = use_optimizer
        self.LEVEL_OK, self.FRESH, self.REC_Q, self.REC_INFEASIBLE, self.Q_LEVEL = False, False, 0.0, False, 0.0
        self.MODE, self.Q_REQ, self.FORECAST_CAPACITY, self.OPTIMIZER_STALE = M_LEVEL_CONTROL, 0.0, False, False

    def run(self):
        self.FORECAST_CAPACITY = self.OPTIMIZER_STALE = False
        if not self.LEVEL_OK:
            self.MODE, self.Q_REQ = M_SAFE, self.Q_LEVEL
        elif self.USE_OPT and self.FRESH:
            self.MODE, self.Q_REQ = M_PREDICTIVE, self.REC_Q
            self.FORECAST_CAPACITY = self.REC_INFEASIBLE
        else:
            self.MODE = M_FALLBACK if self.USE_OPT else M_LEVEL_CONTROL
            self.Q_REQ = self.Q_LEVEL
            self.OPTIMIZER_STALE = self.USE_OPT


class HighLevelInterlock:
    """Above h_hh the pumps run at full capacity, overriding everything except the dry-run interlock.
    Resets at h_hh_reset (deadband)."""

    def __init__(self, p: P):
        self.p = p
        self.H, self.CAP, self.Q_IN = 0.0, 0.0, 0.0           # inputs
        self.HH, self.Q_OUT = False, 0.0                      # outputs
        self.hh = False

    def run(self):
        p = self.p
        self.hh = self.H > (p.h_hh_reset if self.hh else p.h_hh)
        self.HH = self.hh
        self.Q_OUT = self.CAP if self.hh else self.Q_IN


class ApprovalGate:
    """Optimizer setpoints more than approve_band above demand wait for the operator (HMI APPROVE / REJECT).
    An approval lasts until requests have been back in band for 6 h. After a rejection, ask again after 6 h."""

    def __init__(self, p: P):
        self.p, self.HOLD_S = p, p.approve_hold_s
        self.MODE, self.HH, self.Q_IN, self.DEMAND, self.T = M_LEVEL_CONTROL, False, 0.0, 0.0, 0.0
        self.APPROVE = self.REJECT = False                    # inputs (HMI buttons)
        self.Q_OUT, self.PENDING, self.A_PENDING, self.A_REJECTED = 0.0, False, False, False
        self.PROMPT_ACTIVE, self.PROMPT_T = False, 0.0        # outputs (HMI prompt)
        self.PROMPTS = self.APPROVALS = self.REJECTIONS = 0   # outputs (counters for the HMI / audit)
        self.active = False
        self.prompt_t = self.t_ans = self.t_inband = 0.0
        self.answer = ANS_NONE
        self.inband = False
        self.prompts = self.approvals = self.rejections = 0

    def run(self):
        p, t = self.p, self.T
        band = self.DEMAND + p.approve_band
        self.Q_OUT, self.PENDING, self.A_PENDING, self.A_REJECTED = self.Q_IN, False, False, False
        if self.MODE == M_PREDICTIVE and not self.HH:
            if self.Q_IN > band:
                if not self.active:
                    self.active, self.prompt_t, self.answer, self.inband = True, t, ANS_NONE, False
                    self.prompts += 1
                self.inband = False
                if self.answer == ANS_NONE:
                    if self.APPROVE:
                        self.answer, self.t_ans = ANS_APPROVE, t
                        self.approvals += 1
                    elif self.REJECT:
                        self.answer, self.t_ans = ANS_REJECT, t
                        self.rejections += 1
                if self.answer == ANS_REJECT and t - self.t_ans > self.HOLD_S:
                    self.active = False                       # ask again after 6 h if still needed
                if not (self.active and self.answer == ANS_APPROVE):
                    self.Q_OUT, self.PENDING = band, True
                    if not self.active or self.answer == ANS_NONE:
                        self.A_PENDING = True
                    else:
                        self.A_REJECTED = True
            elif self.active:
                if not self.inband:
                    self.inband, self.t_inband = True, t
                if t - self.t_inband > self.HOLD_S:
                    self.active = False                       # 6 h back in band: approval expires
        elif self.MODE != M_PREDICTIVE:
            self.active = False
        self.PROMPT_ACTIVE, self.PROMPT_T = self.active, self.prompt_t
        self.PROMPTS, self.APPROVALS, self.REJECTIONS = self.prompts, self.approvals, self.rejections


class ContingencyPondGuard:
    """No transfers into a contingency pond above cp_high (the HH interlock overrides this)."""

    def __init__(self, p: P):
        self.p = p
        self.Q_IN, self.CP_FRAC, self.HH, self.DEMAND = 0.0, 0.0, False, 0.0
        self.Q_OUT, self.CP_FULL = 0.0, False

    def run(self):
        self.CP_FULL = self.CP_FRAC >= self.p.cp_high and not self.HH
        self.Q_OUT = min(self.Q_IN, self.DEMAND) if self.CP_FULL else self.Q_IN


class DrawdownGuard:
    """The m/day drawdown limit as a flow ceiling: Q <= Qin + 0.85 x limit x pond area. The limit is max_dd,
    max_dd_amber with pore pressure above amber, doubled above the HH level."""

    def __init__(self, p: P):
        self.p = p
        self.Q_IN, self.RATE, self.QIN, self.VALID, self.AMBER, self.HH, self.H = 0.0, 0.0, 0.0, False, False, False, 0.0
        self.Q_OUT, self.LIMITING = 0.0, False

    def run(self):
        p = self.p
        dd = (p.max_dd_amber if self.AMBER else p.max_dd) * (2.0 if self.HH else 1.0)
        self.Q_OUT, self.LIMITING = self.Q_IN, False
        if self.VALID and self.RATE > p.dd_engage * dd:
            ceiling = self.QIN + p.dd_margin * dd * p.area(self.H) / 86400
            if self.Q_IN > ceiling:
                self.Q_OUT, self.LIMITING = ceiling, True


class PorePressureGuard:
    """Above the red trigger the pond must not rise: Q >= Qin (within pump capacity)."""

    def __init__(self, p: P):
        self.Q_IN, self.RED, self.QIN, self.VALID, self.CAP = 0.0, False, 0.0, False, 0.0
        self.Q_OUT = 0.0

    def run(self):
        self.Q_OUT = self.Q_IN
        if self.RED and self.VALID:
            self.Q_OUT = max(self.Q_IN, min(self.QIN, self.CAP))


class RampLimiter:
    """Setpoint changes limited to ramp_up / ramp_down per scan. HH may step straight up to capacity."""

    def __init__(self, p: P):
        self.p = p
        self.Q_IN, self.Q_LAST, self.HH, self.CAP = 0.0, 0.0, False, 0.0
        self.Q_OUT = 0.0

    def run(self):
        p = self.p
        lo = self.Q_LAST - p.ramp_down
        hi = self.CAP if self.HH else self.Q_LAST + p.ramp_up
        self.Q_OUT = min(max(self.Q_IN, lo), hi)


class PumpInterlocks:
    """Dry-run stop below h_min + 0.3 m (with a valid level), then clamp to [0, capacity]."""

    def __init__(self, p: P):
        self.p = p
        self.Q_IN, self.LEVEL_OK, self.H, self.CAP = 0.0, False, 0.0, 0.0
        self.Q_OUT, self.DRY_RUN = 0.0, False

    def run(self):
        q = self.Q_IN
        self.DRY_RUN = self.LEVEL_OK and self.H < self.p.h_min + self.p.dry_margin_m
        if self.DRY_RUN:
            q = 0.0
        self.Q_OUT = max(0.0, min(q, self.CAP))


class TSF_WaterControl:
    """Composite FB: the whole EAE application for one scan, blocks in priority order.

    Inputs : T, L1, L1_OK, L2, L2_OK, PP1, PP1_OK, PP2, PP2_OK, QPUMP, RAIN, CAP, DEMAND, CP_FRAC,
             REC_T, REC_VALID, REC_Q, REC_INFEASIBLE, APPROVE, REJECT
    Outputs: Q_SP (reclaim flow setpoint), MODE, ALARMS (DWORD), H, RU, RATE, QIN, QIN_VALID, PENDING,
             PROMPT_ACTIVE, PROMPT_T, plus each sub-block's outputs for the HMI.
    """

    def __init__(self, p: P, use_optimizer=True, make=None):
        """make(name, p, **kw) builds a sub-block; default = the Python classes in this module. The Structured
        Text check passes a factory that builds the blocks from eae/fb/*.st instead."""
        self.p = p
        make = make or (lambda name, p, **kw: globals()[name](p, **kw))
        self.v1, self.v2 = make("LevelSensorCheck", p), make("LevelSensorCheck", p)
        self.sel = make("LevelSelect", p)
        self.safe = make("SafeModeEstimator", p)
        self.lc = make("LevelControl", p)
        self.piezo = make("PiezoCheck", p)
        self.inflow = make("InflowEstimator", p)
        self.wd = make("Watchdog", p)
        self.mode = make("ModeSelect", p, use_optimizer=use_optimizer)
        self.hhi = make("HighLevelInterlock", p)
        self.gate = make("ApprovalGate", p)
        self.cpg = make("ContingencyPondGuard", p)
        self.ddg = make("DrawdownGuard", p)
        self.ppg = make("PorePressureGuard", p)
        self.ramp = make("RampLimiter", p)
        self.pil = make("PumpInterlocks", p)
        # inputs
        self.T = self.L1 = self.L2 = self.PP1 = self.PP2 = self.QPUMP = self.RAIN = 0.0
        self.CAP = self.DEMAND = self.CP_FRAC = self.REC_T = self.REC_Q = 0.0
        self.L1_OK = self.L2_OK = self.PP1_OK = self.PP2_OK = True
        self.REC_VALID = self.REC_INFEASIBLE = self.APPROVE = self.REJECT = False
        # outputs
        self.Q_SP, self.MODE, self.ALARMS = p.demand_mean, M_LEVEL_CONTROL, 0
        self.H, self.RU, self.RATE, self.QIN, self.QIN_VALID, self.PENDING = p.h_op, 0.0, 0.0, 0.0, False, False
        self.q_last = p.demand_mean                           # start in steady state

    def run(self):
        v1, v2, sel, safe, lc, pz, inf = self.v1, self.v2, self.sel, self.safe, self.lc, self.piezo, self.inflow
        v1.X, v1.QUALITY_OK = self.L1, self.L1_OK
        v1.run()
        v2.X, v2.QUALITY_OK = self.L2, self.L2_OK
        v2.run()
        sel.L1, sel.L2, sel.OK1, sel.OK2 = self.L1, self.L2, v1.OK, v2.OK
        sel.run()
        safe.LEVEL_OK, safe.H_MEAS, safe.RAIN, safe.QPUMP = sel.LEVEL_OK, sel.H_MEAS, self.RAIN, self.QPUMP
        safe.run()
        h = safe.H
        lc.H, lc.DEMAND = h, self.DEMAND
        lc.run()
        pz.PP1, pz.Q1_OK, pz.PP2, pz.Q2_OK = self.PP1, self.PP1_OK, self.PP2, self.PP2_OK
        pz.run()
        inf.T, inf.H, inf.QPUMP, inf.LEVEL_OK, inf.QIN_MODEL = self.T, h, self.QPUMP, sel.LEVEL_OK, safe.QIN_MODEL
        inf.run()
        wd = self.wd
        wd.T, wd.REC_T, wd.REC_VALID = self.T, self.REC_T, self.REC_VALID
        wd.run()
        ms = self.mode
        ms.LEVEL_OK, ms.FRESH, ms.REC_Q, ms.REC_INFEASIBLE, ms.Q_LEVEL = (sel.LEVEL_OK, wd.FRESH, self.REC_Q,
                                                                         self.REC_INFEASIBLE, lc.Q)
        ms.run()
        hhi = self.hhi
        hhi.H, hhi.CAP, hhi.Q_IN = h, self.CAP, ms.Q_REQ
        hhi.run()
        g = self.gate
        g.MODE, g.HH, g.Q_IN, g.DEMAND, g.T = ms.MODE, hhi.HH, hhi.Q_OUT, self.DEMAND, self.T
        g.APPROVE, g.REJECT = self.APPROVE, self.REJECT
        g.run()
        cpg = self.cpg
        cpg.Q_IN, cpg.CP_FRAC, cpg.HH, cpg.DEMAND = g.Q_OUT, self.CP_FRAC, hhi.HH, self.DEMAND
        cpg.run()
        ddg = self.ddg
        ddg.Q_IN, ddg.RATE, ddg.QIN, ddg.VALID, ddg.AMBER, ddg.HH, ddg.H = (cpg.Q_OUT, inf.RATE, inf.QIN, inf.VALID,
                                                                          pz.AMBER, hhi.HH, h)
        ddg.run()
        ppg = self.ppg
        ppg.Q_IN, ppg.RED, ppg.QIN, ppg.VALID, ppg.CAP = ddg.Q_OUT, pz.RED, inf.QIN, inf.VALID, self.CAP
        ppg.run()
        rl = self.ramp
        rl.Q_IN, rl.Q_LAST, rl.HH, rl.CAP = ppg.Q_OUT, self.q_last, hhi.HH, self.CAP
        rl.run()
        pil = self.pil
        pil.Q_IN, pil.LEVEL_OK, pil.H, pil.CAP = rl.Q_OUT, sel.LEVEL_OK, h, self.CAP
        pil.run()
        self.q_last = pil.Q_OUT

        flags = [sel.DISAGREE, sel.L1_FAULT, sel.L2_FAULT, safe.LEVEL_LOST, pz.PP_LOST, ms.FORECAST_CAPACITY,
                 ms.OPTIMIZER_STALE, hhi.HH, g.A_PENDING, g.A_REJECTED, cpg.CP_FULL, ddg.LIMITING, pz.AMBER,
                 pz.RED, pil.DRY_RUN]
        word = 0
        for i, f in enumerate(flags):
            if f:
                word |= 1 << i
        self.Q_SP, self.ALARMS = pil.Q_OUT, word
        self.MODE = M_HH if (hhi.HH and ms.MODE != M_SAFE) else ms.MODE
        self.H, self.RU, self.RATE, self.QIN, self.QIN_VALID = h, pz.RU, inf.RATE, inf.QIN, inf.VALID
        self.PENDING, self.PROMPT_ACTIVE, self.PROMPT_T = g.PENDING, g.PROMPT_ACTIVE, g.PROMPT_T


class PumpStation:
    """Reclaim pump station: 3 pumps, at most n_duty running (the rest standby).

    STATUS event (status()): overpressure trip latch and available capacity CAP, run before TSF_WaterControl.
    REQ event (run()): number of pumps from Q_SP with hysteresis, lead/lag selection by fewest run hours,
    automatic standby start when a running pump trips, equal speed split, run-hour counting."""

    def __init__(self, p: P):
        self.p = p
        n = p.n_pumps
        assert n == 3, "the EAE PumpStation block has I/O for 3 pumps"
        self.T, self.Q_SP, self.P_DISCH, self.RESET = 0.0, 0.0, 0.0, False          # inputs
        self.AVAIL1 = self.AVAIL2 = self.AVAIL3 = True
        self.RUN_FB1 = self.RUN_FB2 = self.RUN_FB3 = False
        self.RUN1 = self.RUN2 = self.RUN3 = False                                   # outputs
        self.SPEED1 = self.SPEED2 = self.SPEED3 = 0.0
        self.CAP, self.N_RUN, self.OVERPRESSURE, self.PUMP_FAULT, self.OVP_T = 0.0, 0, False, False, 0.0
        self.STARTS, self.TRIPS = 0, 0
        self.avail, self.runfb, self.speed = [True] * n, [False] * n, [0.0] * n
        self.run_cmd = [i == 0 for i in range(n)]          # steady state: lead pump running
        self.hours = [0.0] * n
        self.n_on = 1
        self.ovp = False
        self.starts = 0
        self.trips = 0

    def status(self):
        p = self.p
        if self.P_DISCH > p.p_trip_kpa and not self.ovp:
            self.ovp, self.OVP_T = True, self.T
            self.trips += 1
        elif self.ovp and self.RESET and self.P_DISCH <= p.p_trip_kpa:
            self.ovp = False
        self.avail[0], self.avail[1], self.avail[2] = self.AVAIL1, self.AVAIL2, self.AVAIL3
        n_avail = 0
        for i in range(3):
            if self.avail[i]:
                n_avail += 1
        self.CAP = 0.0 if self.ovp else min(n_avail, p.n_duty) * p.pump_cap
        self.OVERPRESSURE = self.ovp
        self.PUMP_FAULT = n_avail < p.n_pumps
        self.TRIPS = self.trips

    def run(self):
        p, n = self.p, self.p.n_pumps
        self.avail[0], self.avail[1], self.avail[2] = self.AVAIL1, self.AVAIL2, self.AVAIL3
        self.runfb[0], self.runfb[1], self.runfb[2] = self.RUN_FB1, self.RUN_FB2, self.RUN_FB3
        q = min(self.Q_SP, self.CAP)
        if self.n_on == 0:
            if q >= p.q_start:
                self.n_on = 1
        elif q < p.q_stop:
            self.n_on = 0
        elif self.n_on == 1:
            if q > p.lag_start * p.pump_cap:
                self.n_on = 2
        elif q < p.lag_stop * p.pump_cap:
            self.n_on = 1
        n_avail = 0
        for i in range(n):
            if not self.avail[i]:
                self.run_cmd[i] = False                   # tripped pump: stop it (standby takes over below)
            else:
                n_avail += 1
        target = 0 if self.ovp else min(self.n_on, n_avail, p.n_duty)
        running = 0
        for i in range(n):
            if self.run_cmd[i]:
                running += 1
        while running < target:                           # start the available pump with the fewest hours
            best = -1
            for i in range(n):
                if self.avail[i] and not self.run_cmd[i] and (best < 0 or self.hours[i] < self.hours[best]):
                    best = i
            self.run_cmd[best] = True
            self.starts += 1
            running += 1
        while running > target:                           # stop the running pump with the most hours
            worst = -1
            for i in range(n):
                if self.run_cmd[i] and (worst < 0 or self.hours[i] >= self.hours[worst]):
                    worst = i
            self.run_cmd[worst] = False
            running -= 1
        for i in range(n):
            if self.run_cmd[i] and target > 0:
                self.speed[i] = min(max(q / target / p.pump_cap, p.pump_min_speed), 1.0)
            else:
                self.speed[i] = 0.0
            if self.runfb[i]:
                self.hours[i] += p.dt / 3600
        self.RUN1, self.RUN2, self.RUN3 = self.run_cmd[0], self.run_cmd[1], self.run_cmd[2]
        self.SPEED1, self.SPEED2, self.SPEED3 = self.speed[0], self.speed[1], self.speed[2]
        self.N_RUN, self.STARTS = running, self.starts


class MakeupValveControl:
    """PI control of the plant water tank level with the make-up water valve (conditional-integration
    anti-windup). The setpoint sits below the level where the contingency pond starts returning water,
    so banked water is used before bought water."""

    def __init__(self, p: P):
        self.p = p
        self.TANK = p.tank_init                             # input: tank level (fraction)
        self.POS = 0.0                                      # output: valve position (fraction open)
        self.integ = 0.0

    def run(self):
        p = self.p
        e = p.tank_sp - self.TANK
        u = p.makeup_kp * e + self.integ
        if (0.0 < u < 1.0) or (u >= 1.0 and e < 0) or (u <= 0.0 and e > 0):
            self.integ += p.makeup_kp * e * p.dt / p.makeup_ti_s
        self.POS = min(max(p.makeup_kp * e + self.integ, 0.0), 1.0)


BAND_NAME = ["GREEN", "YELLOW", "ORANGE", "RED"]


class InspectionScheduler:
    """Inspection-priority score (0-100) and the required manual inspection interval.

    A surveillance prioritisation tool, NOT a liquefaction model: it combines the monitored warning signs
    (pore-pressure level and 24 h rise, beach length, recent and forecast rain, loading, monitoring health) and forces
    Red after an earthquake. The worst band since the last inspection sets when the next one is due.
    Weights and thresholds are placeholders for the engineer of record."""
    HIST = 25                                           # hourly samples (24 h ago + now)
    RAIN_H = 72                                         # hours of rain history

    def __init__(self, p: P):
        self.p = p
        self.T, self.RU, self.PP3, self.PP3_OK, self.H, self.LEVEL_OK = 0.0, 0.0, 0.0, False, p.h_op, True
        self.L1_FAULT = self.L2_FAULT = self.AMBER = self.HH = False
        self.PP_LOST, self.RATE, self.RATE_VALID, self.RAIN, self.PGA, self.DONE = False, 0.0, False, 0.0, 0.0, False
        self.FC_RAIN72, self.FC_FRESH = 0.0, False          # forecast rain next 72 h (mm), used only when fresh
        self.SCORE, self.BAND, self.DUE_T, self.DUE_SET_T, self.DUE, self.OVERDUE, self.EQ_LATCH = 0.0, 0, 0.0, 0.0, False, False, False
        self.DONE_COUNT = 0
        self.ru_hist, self.ruf_hist = [0.0] * self.HIST, [0.0] * self.HIST
        self.n_hist = 0
        self.rain_hist = [0.0] * self.RAIN_H
        self.rain_head = 0
        self.acc_rain = 0.0
        self.scan_in_hour = 0
        self.above_t = -1e18
        self.band = 0
        self.worst = 0
        self.t_last = 0.0
        self.due_t = p.insp_green_h * 3600
        self.due_set_t = 0.0
        self.eq = False
        self.done_count = 0
        self.below = False                                  # band off-delay timer running
        self.below_t = 0.0

    def interval_s(self, band, first=True):
        """Required time to the next inspection: the response time on escalation, the repeat interval after."""
        p = self.p
        red = p.insp_red_h if first else p.insp_red_repeat_h
        return [p.insp_green_h, p.insp_yellow_h, p.insp_orange_h, red][band] * 3600

    def run(self):
        p, t = self.p, self.T
        # hourly history (rain totals, ru samples)
        ru_f_ok = self.PP3_OK and 0.0 <= self.PP3 <= 3 * p.pp_ref_found
        ru_f = self.PP3 / p.pp_ref_found if ru_f_ok else 0.0
        dd_limit = (p.max_dd_amber if self.AMBER else p.max_dd) * (2.0 if self.HH else 1.0)
        self.acc_rain += self.RAIN * p.dt / 3600
        self.scan_in_hour += 1
        if self.scan_in_hour * p.dt >= 3600:
            self.rain_hist[self.rain_head] = self.acc_rain
            self.rain_head = (self.rain_head + 1) % self.RAIN_H
            self.acc_rain, self.scan_in_hour = 0.0, 0
            for i in range(self.HIST - 1):              # shift: index 0 = 24 h ago, HIST-1 = now
                self.ru_hist[i], self.ruf_hist[i] = self.ru_hist[i + 1], self.ruf_hist[i + 1]
            self.ru_hist[self.HIST - 1], self.ruf_hist[self.HIST - 1] = self.RU, ru_f
            if self.n_hist < self.HIST:
                self.n_hist += 1
        if self.LEVEL_OK and self.H > p.h_max:
            self.above_t = t
        if self.PGA >= p.eq_pga_g:
            self.eq = True
        just_done = self.DONE                           # inspection done (HMI button, audit-logged)
        if just_done:
            self.eq = False                             # an inspection after an earthquake clears the latch

        def ramp(x, lo, hi):
            return min(max((x - lo) / (hi - lo), 0.0), 1.0)

        s_lvl = p.w_pp_level * ramp(self.RU, p.insp_ru0, p.ru_red)
        rise = 0.0
        if self.n_hist == self.HIST:
            rise = self.RU - self.ru_hist[0]
            if ru_f_ok and ru_f - self.ruf_hist[0] > rise:
                rise = ru_f - self.ruf_hist[0]
        s_trend = p.w_pp_trend * ramp(rise, p.insp_trend_lo, p.insp_trend_hi)
        beach = p.beach0 - p.beach_k * self.H
        s_beach = p.w_beach * ramp(p.beach_design - beach, 0.0, p.beach_design - p.min_beach)
        r72 = self.acc_rain
        for x in self.rain_hist:
            r72 += x
        s_rain = p.w_rain * ramp(r72, p.insp_rain_lo, p.insp_rain_hi)
        s_fc = p.w_forecast * ramp(self.FC_RAIN72 if self.FC_FRESH else 0.0, p.insp_fc_lo, p.insp_fc_hi)
        s_load = 0.0
        if self.RATE_VALID:
            s_load += 0.5 * p.w_loading * ramp(self.RATE, 0.5 * dd_limit, dd_limit)
        if t - self.above_t <= 24 * 3600:
            s_load += 0.5 * p.w_loading
        degraded = self.L1_FAULT or self.L2_FAULT
        s_health = (15.0 if not self.LEVEL_OK else 5.0 if degraded else 0.0) + (8.0 if self.PP_LOST else 0.0)
        s_health = min(s_health, p.w_health)
        score = min(s_lvl + s_trend + s_beach + s_rain + s_fc + s_load + s_health, 100.0)
        if self.eq:
            score = 100.0
        # band with hysteresis
        thr = [p.band_yellow, p.band_orange, p.band_red]
        band = self.band
        while band < 3 and score >= thr[band]:
            band += 1
        if band == self.band and band > 0 and score < thr[band - 1] - p.band_hyst:
            if not self.below:                          # off-delay: step down only after a sustained drop
                self.below, self.below_t = True, t
            if t - self.below_t >= p.band_off_delay_s:
                band -= 1
                self.below = False
        else:
            self.below = False
        if just_done:
            self.t_last, self.worst = t, band
            self.due_t, self.due_set_t = t + self.interval_s(band, first=False), t
            self.done_count += 1
        elif band > self.band and band > self.worst:    # escalation: inspect within the new band's interval
            self.worst = band
            if t + self.interval_s(band) < self.due_t:
                self.due_t, self.due_set_t = t + self.interval_s(band), t
        self.band = band
        self.SCORE, self.BAND, self.EQ_LATCH = score, band, self.eq
        self.DUE_T, self.DUE_SET_T = self.due_t, self.due_set_t
        self.DUE, self.OVERDUE = t >= self.due_t, t > self.due_t
        self.DONE_COUNT = self.done_count


def alarm_names(word, st1=ST_OK, st2=ST_OK):
    """Alarm word -> sorted list of names for logs and the HMI (sensor faults carry their status)."""
    out = []
    for i, name in enumerate(ALARM_BITS):
        if word & (1 << i):
            if name == "L1_FAULT":
                name = "L1_" + STATUS_NAME[st1]
            elif name == "L2_FAULT":
                name = "L2_" + STATUS_NAME[st2]
            out.append(name)
    return sorted(out)
