"""The EAE application as IEC 61499-style function blocks (Python reference for the port).

Each class is one basic function block, written so it maps 1:1 to Structured Text:
- data inputs and outputs are UPPER_CASE attributes, internal variables are lower_case attributes;
- run() is the algorithm triggered by the REQ event: it reads inputs, updates internals, writes outputs;
- only fixed-size arrays, LREAL, BOOL, INT and DWORD values: no None, no growing lists, no strings;
- time comes only from the plant's simulated time T (seconds), never from a wall clock.

TSF_WaterControl is the composite that wires the blocks in priority order. Constants come from
params.P; in EAE they become CAT parameters (see eae/params.csv).
"""
import math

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
              "DRAWDOWN_LIMIT", "PP_AMBER", "PP_RED", "DRY_RUN", "REC_INVALID", "REC_LOW"]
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
        self.H, self.DEMAND, self.H_SP, self.Q_FF = p.h_op, 0.0, p.h_op, 0.0   # inputs (H_SP, Q_FF: LifecycleManager)
        self.H_FILT, self.Q = p.h_op, 0.0                     # outputs
        self.h_filt = p.h_op

    def run(self):
        p = self.p
        self.h_filt += (self.H - self.h_filt) * p.dt / (p.lc_tau_s + p.dt)
        self.H_FILT = self.h_filt
        self.Q = self.DEMAND + self.Q_FF + p.lc_gain * (self.h_filt - self.H_SP)


class PiezoCheck:
    """SensorValidation for the two piezometers and the amber/red pore-pressure triggers (with deadband). Red raises at
    once, and clears only after RU_RED_OFF_DELAY_S of valid readings below its deadband: near the trigger, sensor noise is
    wider than the deadband and would make the alarm flicker."""

    def __init__(self, p: P):
        self.p = p
        self.T = self.PP1 = self.PP2 = 0.0
        self.Q1_OK = self.Q2_OK = True                        # inputs
        self.RU, self.PP_LOST, self.AMBER, self.RED = 0.0, False, False, False      # outputs
        self.ru_last = 0.0
        self.amber = self.red = False
        self.below, self.below_t = False, 0.0                # red: timing a possible all-clear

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
        if ru > p.ru_red:
            self.red = True
        if self.red and not self.PP_LOST and ru <= p.ru_red - p.ru_hyst:
            if not self.below:
                self.below, self.below_t = True, self.T
            if self.T - self.below_t >= p.ru_red_off_delay_s:
                self.red = self.below = False
        else:
            self.below = False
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
    """The optimizer recommendation is used only if it is no older than WATCHDOG_S and its value makes sense:
    a number (not NaN), not negative, not above the installed outflow capacity (REC_QMAX: pumps plus decant). An invalid value is
    treated like a stale one (FALLBACK to level control) and raises REC_BAD; BAD_COUNT counts the occurrences."""

    def __init__(self, p: P):
        self.WATCHDOG_S, self.REC_QMAX = p.watchdog_s, p.rec_qmax
        self.T, self.REC_T, self.REC_VALID, self.REC_Q = 0.0, 0.0, False, 0.0   # inputs
        self.FRESH, self.REC_BAD, self.BAD_COUNT = False, False, 0               # outputs
        self.bad_last = False

    def run(self):
        q = self.REC_Q
        have = self.REC_VALID and self.REC_T > -1e17
        self.REC_BAD = have and ((q != q) or q < 0.0 or q > self.REC_QMAX)
        if self.REC_BAD and not self.bad_last:
            self.BAD_COUNT += 1
        self.bad_last = self.REC_BAD
        self.FRESH = have and self.T - self.REC_T <= self.WATCHDOG_S and not self.REC_BAD


class ModeSelect:
    """Chooses the flow request: optimizer recommendation (PREDICTIVE), level control (LEVEL_CONTROL or
    FALLBACK when the optimizer is stale, invalid or persistently too low), or level control on the soft sensor
    (SAFE). A fresh recommendation is never applied below a floor: the smaller of level control's flow and plant
    demand, less REC_FLOOR_TOL, and never above the pumps' capacity. The working optimizer never goes below it.
    Under the floor the request is raised and REC_LOW is set; under it for REC_LOW_S the optimizer is treated as
    broken and EAE falls back to level control until a recommendation clears the floor."""

    def __init__(self, p: P, use_optimizer=True):
        self.USE_OPT = use_optimizer
        self.TOL, self.REC_LOW_S = p.rec_floor_tol, p.rec_low_s
        self.LEVEL_OK, self.FRESH, self.REC_Q, self.REC_INFEASIBLE, self.Q_LEVEL = False, False, 0.0, False, 0.0
        self.DEMAND, self.CAP, self.T = 0.0, 0.0, 0.0                                       # inputs
        self.MODE, self.Q_REQ, self.FORECAST_CAPACITY, self.OPTIMIZER_STALE = M_LEVEL_CONTROL, 0.0, False, False
        self.REC_LOW = False                                  # output / alarm
        self.low_last, self.low_t = False, 0.0

    def run(self):
        self.FORECAST_CAPACITY = self.OPTIMIZER_STALE = self.REC_LOW = False
        if not self.LEVEL_OK:
            self.MODE, self.Q_REQ = M_SAFE, self.Q_LEVEL
            self.low_last = False
        elif self.USE_OPT and self.FRESH:
            floor = min(min(self.Q_LEVEL, self.DEMAND) - self.TOL, self.CAP)
            low = self.REC_Q < floor
            if low and not self.low_last:
                self.low_t = self.T
            self.low_last = low
            self.REC_LOW = low
            if low and self.T - self.low_t >= self.REC_LOW_S:
                self.MODE, self.Q_REQ = M_FALLBACK, self.Q_LEVEL
            else:
                self.MODE, self.Q_REQ = M_PREDICTIVE, max(self.REC_Q, floor) if low else self.REC_Q
                self.FORECAST_CAPACITY = self.REC_INFEASIBLE
        else:
            self.MODE = M_FALLBACK if self.USE_OPT else M_LEVEL_CONTROL
            self.Q_REQ = self.Q_LEVEL
            self.OPTIMIZER_STALE = self.USE_OPT
            self.low_last = False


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
    """No transfers into a contingency pond above cp_high. The HH interlock overrides this only when the dam is
    about to overtop (freeboard below cp_spill_free): then an overflow of the contingency pond is accepted to keep
    water off the wall. Otherwise a full contingency pond is never pumped into, since its overflow is a release."""

    def __init__(self, p: P):
        self.p = p
        self.Q_IN, self.CP_FRAC, self.HH, self.DEMAND, self.H = 0.0, 0.0, False, 0.0, p.h_op
        self.Q_OUT, self.CP_FULL = 0.0, False

    def run(self):
        p = self.p
        self.CP_FULL = self.CP_FRAC >= p.cp_high and not (self.HH and self.H >= p.crest - p.cp_spill_free)
        self.Q_OUT = min(self.Q_IN, self.DEMAND) if self.CP_FULL else self.Q_IN


class DrawdownGuard:
    """The m/day drawdown limit as a flow ceiling: Q <= Qin + 0.85 x limit x pond area. The limit is max_dd,
    max_dd_amber with pore pressure above amber, doubled above the HH level."""

    def __init__(self, p: P):
        self.p = p
        self.Q_IN, self.RATE, self.QIN, self.VALID, self.AMBER, self.HH, self.H = 0.0, 0.0, 0.0, False, False, False, 0.0
        self.DD_MAX = p.max_dd                                # input: life-stage drawdown limit (LifecycleManager)
        self.Q_OUT, self.LIMITING = 0.0, False

    def run(self):
        p = self.p
        dd = (min(p.max_dd_amber, self.DD_MAX) if self.AMBER else self.DD_MAX) * (2.0 if self.HH else 1.0)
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
        self.gbase = make("GateBase", p)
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
        self.H_SP, self.DD_MAX, self.PLANT_ON, self.Q_FF = p.h_op, p.max_dd, True, 0.0   # from LifecycleManager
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
        lc.H, lc.DEMAND, lc.H_SP, lc.Q_FF = h, self.DEMAND, self.H_SP, self.Q_FF
        lc.run()
        pz.T, pz.PP1, pz.Q1_OK, pz.PP2, pz.Q2_OK = self.T, self.PP1, self.PP1_OK, self.PP2, self.PP2_OK
        pz.run()
        inf.T, inf.H, inf.QPUMP, inf.LEVEL_OK, inf.QIN_MODEL = self.T, h, self.QPUMP, sel.LEVEL_OK, safe.QIN_MODEL
        inf.run()
        wd = self.wd
        wd.T, wd.REC_T, wd.REC_VALID, wd.REC_Q = self.T, self.REC_T, self.REC_VALID, self.REC_Q
        wd.run()
        ms = self.mode
        ms.LEVEL_OK, ms.FRESH, ms.REC_Q, ms.REC_INFEASIBLE, ms.Q_LEVEL = (sel.LEVEL_OK, wd.FRESH, self.REC_Q,
                                                                         self.REC_INFEASIBLE, lc.Q)
        ms.DEMAND, ms.CAP, ms.T = self.DEMAND, self.CAP, self.T
        ms.run()
        hhi = self.hhi
        hhi.H, hhi.CAP, hhi.Q_IN = h, self.CAP, ms.Q_REQ
        hhi.run()
        g = self.gate
        gb = self.gbase
        gb.DEMAND, gb.LQ, gb.PLANT_ON = self.DEMAND, lc.Q, self.PLANT_ON
        gb.run()
        g.MODE, g.HH, g.Q_IN, g.DEMAND, g.T = ms.MODE, hhi.HH, hhi.Q_OUT, gb.Q, self.T
        g.APPROVE, g.REJECT = self.APPROVE, self.REJECT
        g.run()
        cpg = self.cpg
        cpg.Q_IN, cpg.CP_FRAC, cpg.HH, cpg.DEMAND, cpg.H = g.Q_OUT, self.CP_FRAC, hhi.HH, self.DEMAND, h
        cpg.run()
        ddg = self.ddg
        ddg.Q_IN, ddg.RATE, ddg.QIN, ddg.VALID, ddg.AMBER, ddg.HH, ddg.H = (cpg.Q_OUT, inf.RATE, inf.QIN, inf.VALID,
                                                                          pz.AMBER, hhi.HH, h)
        ddg.DD_MAX = self.DD_MAX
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
                 pz.RED, pil.DRY_RUN, wd.REC_BAD, ms.REC_LOW]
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
        self.BEACH = p.beach(p.h_op)                        # m, beach estimate (DepositionControl.BEACH_EST)
        self.DD_MAX = p.max_dd                              # life-stage drawdown limit
        self.SEEP_WARN = self.TREND_WARN = self.ABOVE_MOL = False
        self.GREEN_S = p.insp_green_h * 3600                # routine interval for this life stage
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
        if band == 0:
            return self.GREEN_S
        return [p.insp_green_h, p.insp_yellow_h, p.insp_orange_h, red][band] * 3600

    def run(self):
        p, t = self.p, self.T
        # hourly history (rain totals, ru samples)
        ru_f_ok = self.PP3_OK and 0.0 <= self.PP3 <= 3 * p.pp_ref_found
        ru_f = self.PP3 / p.pp_ref_found if ru_f_ok else 0.0
        dd_limit = (min(p.max_dd_amber, self.DD_MAX) if self.AMBER else self.DD_MAX) * (2.0 if self.HH else 1.0)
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
        eq_new = self.PGA >= p.eq_pga_g and not self.eq     # a new earthquake: inspect now, whatever the band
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
        s_beach = p.w_beach * ramp(p.beach_design - self.BEACH, 0.0, p.beach_design - p.min_beach)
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
        s_new = 0.0                                     # lifecycle warnings from the monitoring blocks
        if self.SEEP_WARN:
            s_new += p.w_seepage
        if self.TREND_WARN:
            s_new += p.w_trend
        if self.ABOVE_MOL:
            s_new += p.w_basis
        score = min(s_lvl + s_trend + s_beach + s_rain + s_fc + s_load + s_health + s_new, 100.0)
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
        if eq_new and not just_done and t + p.insp_red_h * 3600 < self.due_t:
            self.worst = 3
            self.due_t, self.due_set_t = t + p.insp_red_h * 3600, t
        self.band = band
        self.SCORE, self.BAND, self.EQ_LATCH = score, band, self.eq
        self.DUE_T, self.DUE_SET_T = self.due_t, self.due_set_t
        self.DUE, self.OVERDUE = t >= self.due_t, t > self.due_t
        self.DONE_COUNT = self.done_count


# ------------------------------------------------------------------------------------------------------------------
# Life-cycle blocks
# ------------------------------------------------------------------------------------------------------------------
PH_OPERATION, PH_CARE, PH_CLOSURE, PH_POST = 0, 1, 2, 3
PHASE_NAME = ["OPERATION", "CARE_AND_MAINTENANCE", "CLOSURE", "POST_CLOSURE"]


class LifecycleManager:
    """Turns the life stage into the settings in force: maximum operating level (MOL, keeps the design storm
    allowance), level target, drawdown limit, which equipment runs. The stage comes from the data list
    (PHASE_REQ); a change is only adopted after the operator confirms it on the HMI (CONFIRM). A piping or trend
    warning (MOL_REDUCE) lowers MOL and the target to take head off the dam."""

    def __init__(self, p: P):
        self.p = p
        self.T, self.PHASE_REQ, self.CONFIRM, self.MOL_REDUCE, self.CLEAR, self.H = 0.0, 0, False, False, False, p.h_op
        self.PHASE, self.PHASE_PENDING, self.MOL, self.H_SP, self.DD_MAX = -1, False, p.mol_op, p.h_op, p.max_dd
        self.PUMPS_ON = self.DECANT_ON = self.DEPOSITION_ON = self.PLANT_ON = self.OPT_ON = True
        self.TREAT_ON = self.TREND_ON = self.REDUCED = False
        self.PROMPT_T, self.INSP_GREEN_S, self.Q_FF = 0.0, p.insp_green_h * 3600, 0.0
        self.closure_t0 = 0.0
        self.closure_h0 = p.h_op
        self.pending = False
        self.reduced = False

    def run(self):
        p = self.p
        if self.PHASE < 0:                                  # first scan: adopt the listed stage
            self.PHASE = self.PHASE_REQ
            self.closure_t0, self.closure_h0 = self.T, self.H
        self.PHASE_PENDING = self.PHASE_REQ != self.PHASE
        if self.PHASE_PENDING and not self.pending:
            self.PROMPT_T = self.T                          # HMI prompt: confirm the change of life stage
        self.pending = self.PHASE_PENDING
        if self.MOL_REDUCE:
            self.reduced = True                             # latched until the engineer clears it
        if self.CLEAR:
            self.reduced = False
        self.REDUCED = self.reduced
        if self.PHASE_PENDING and self.CONFIRM:
            self.PHASE = self.PHASE_REQ
            self.PHASE_PENDING = False
            if self.PHASE == PH_CLOSURE:
                self.closure_t0, self.closure_h0 = self.T, self.H
        ph = self.PHASE
        if ph == PH_OPERATION:
            self.MOL, self.H_SP, self.DD_MAX = p.mol_op, p.h_op, p.max_dd
        elif ph == PH_CARE:
            self.MOL, self.H_SP, self.DD_MAX = p.mol_cm, p.cm_h_sp, p.max_dd
        elif ph == PH_CLOSURE:
            tgt = max(p.closure_h_final, self.closure_h0 - p.closure_rate * (self.T - self.closure_t0) / 86400)
            # aim at tomorrow's point on the curve (as the crew does when it sets the day's flow)
            self.MOL, self.H_SP, self.DD_MAX = tgt + p.mol_margin, max(p.closure_h_final, tgt - p.closure_rate), p.closure_dd
        else:
            self.MOL, self.H_SP, self.DD_MAX = p.mol_pc, p.mol_pc - 0.5, p.closure_dd
        if self.reduced and ph != PH_POST:                  # post-closure: no pumps, the spillway sets the level
            self.MOL = self.MOL - p.mol_reduce_m
            self.H_SP = self.H_SP - p.mol_reduce_m
        if ph == PH_POST:
            self.INSP_GREEN_S = p.manual_visit_days * 86400   # routine visits stay quarterly after closure
        else:
            self.INSP_GREEN_S = p.insp_green_h * 3600
        self.Q_FF = 0.0                                     # planned dewatering flow (feed-forward to level control)
        if ph == PH_CLOSURE and self.H_SP > p.closure_h_final:
            self.Q_FF = p.closure_rate * p.area(self.H_SP) / 86400
        if (ph == PH_CARE or ph == PH_CLOSURE) and self.H > self.MOL:   # after a storm: recover at the slope limit
            q_rec = p.mol_recover_frac * self.DD_MAX * p.area(self.H) / 86400 - p.lc_gain * (self.H - self.H_SP)
            self.Q_FF = max(self.Q_FF, q_rec)               # level control total = the recovery flow
        self.PLANT_ON = ph == PH_OPERATION
        self.DEPOSITION_ON = ph == PH_OPERATION
        self.PUMPS_ON = ph != PH_POST
        self.DECANT_ON = (ph == PH_CARE) or (ph == PH_CLOSURE) or (ph == PH_OPERATION and p.decant_in_operation)
        self.TREAT_ON = (ph == PH_CARE) or (ph == PH_CLOSURE)
        self.OPT_ON = ph != PH_POST
        self.TREND_ON = True                                # slow trends are watched in every stage


class DesignBasisGuard:
    """Alarm while the pond is above its maximum operating level, i.e. while the design storm allowance is not
    there (resets 0.05 m below). The recovery itself is done by level control / the optimizer."""

    def __init__(self, p: P):
        self.H, self.MOL, self.LEVEL_OK = p.h_op, p.mol_op, True       # inputs
        self.ABOVE_MOL, self.MARGIN = False, 0.0                       # outputs (MARGIN = MOL - H, m)

    def run(self):
        if self.ABOVE_MOL:
            self.ABOVE_MOL = self.H > self.MOL - 0.05
        else:
            self.ABOVE_MOL = self.H > self.MOL
        self.MARGIN = self.MOL - self.H


class GateBase:
    """The flow the operator expects without being asked (ApprovalGate's normal band is around it): plant demand
    in operation, the planned level-control outflow when no plant is running."""

    def __init__(self, p: P):
        self.DEMAND, self.LQ, self.PLANT_ON = 0.0, 0.0, True
        self.Q = 0.0

    def run(self):
        self.Q = self.DEMAND
        if not self.PLANT_ON:
            self.Q = max(self.LQ, 0.0)


class OutflowAllocator:
    """Splits the pond outflow requested by TSF_WaterControl between the reclaim pumps and the gravity decant.
    STATUS: total outlet capacity for this stage (pumps + decant). REQ: the split. While the plant runs, the
    pumps feed it first; otherwise the decant goes first (no power) and the pumps make up the rest."""

    def __init__(self, p: P):
        self.p = p
        self.PUMP_CAP, self.H, self.PUMPS_ON, self.DECANT_ON, self.PLANT_ON = 0.0, p.h_op, True, False, True
        self.DEC_FACTOR, self.Q_REQ = 1.0, 0.0                # inputs (DEC_FACTOR from DecantControl)
        self.CAP, self.DEC_CAP, self.Q_PUMP_SP, self.Q_DEC_SP = 0.0, 0.0, 0.0, 0.0   # outputs

    def status(self):
        p = self.p
        if self.DECANT_ON:
            self.DEC_CAP = p.dec_k * math.sqrt(max(self.H - p.dec_inlet, 0.0)) * self.DEC_FACTOR
        else:
            self.DEC_CAP = 0.0
        pc = self.PUMP_CAP if self.PUMPS_ON else 0.0
        self.CAP = pc + self.DEC_CAP

    def run(self):
        pc = self.PUMP_CAP if self.PUMPS_ON else 0.0
        q = max(self.Q_REQ, 0.0)
        if self.PLANT_ON:
            self.Q_PUMP_SP = min(q, pc)
            self.Q_DEC_SP = min(q - self.Q_PUMP_SP, self.DEC_CAP)
        else:
            self.Q_DEC_SP = min(q, self.DEC_CAP)
            self.Q_PUMP_SP = min(q - self.Q_DEC_SP, pc)


class DecantControl:
    """Decant valve position from the requested flow and the head over the inlet (feed-forward), and blockage
    detection: valve open but measured flow well below what the head should give for 6 scans. DEC_FACTOR (the
    measured / expected ratio, smoothed) tells the allocator how much the decant can really deliver."""

    def __init__(self, p: P):
        self.p = p
        self.Q_SP, self.DEC_FLOW, self.H, self.RESET = 0.0, 0.0, p.h_op, False   # inputs
        self.POS, self.BLOCKED, self.DEC_FACTOR = 0.0, False, 1.0               # outputs
        self.pos_last = 0.0
        self.low_count = 0

    def run(self):
        p = self.p
        full = p.dec_k * math.sqrt(max(self.H - p.dec_inlet, 0.0))
        expected = self.pos_last * full                     # the flow the last command should be giving now
        if expected > 0.05:
            ratio = self.DEC_FLOW / expected
            self.DEC_FACTOR = self.DEC_FACTOR + (min(ratio, 1.0) - self.DEC_FACTOR) * 0.2
            if ratio < 0.6:
                self.low_count += 1
            else:
                self.low_count = 0
            if self.low_count >= 6:
                self.BLOCKED = True
        if self.RESET:
            self.BLOCKED, self.low_count, self.DEC_FACTOR = False, 0, 1.0
        if full > 0.001 and self.DEC_FACTOR > 0.05:
            self.POS = min(max(self.Q_SP / (full * self.DEC_FACTOR), 0.0), 1.0)
        else:
            self.POS = 0.0
        self.pos_last = self.POS


class DepositionControl:
    """Discharge spigots 1-2 (dam wall) and 3-4 (back). Holds the beach at its target: wall spigots when the
    beach is short, back spigots when it is long, otherwise a wall + back pair alternating every SPIG_ROT_H.
    A spigot commanded open with no flow for 3 scans is blocked (alarm, replaced by the other one on that side).
    Keeps a continuous beach estimate: the daily survey corrected for level changes since."""

    def __init__(self, p: P):
        self.p = p
        self.T, self.ENABLE, self.BEACH_SURVEY, self.H, self.RESET = 0.0, True, p.beach(p.h_op), p.h_op, False
        self.SFB1 = self.SFB2 = self.SFB3 = self.SFB4 = False           # spigot flow feedback
        self.S1, self.S2, self.S3, self.S4 = True, False, True, False  # open commands
        self.SPIGOT_BLOCKED, self.BEACH_LOW, self.BEACH_EST = False, False, p.beach(p.h_op)
        self.blocked = [False] * 4
        self.miss = [0] * 4
        self.cmd = [True, False, True, False]
        self.alt = 0
        self.next_rot = 0.0
        self.survey_last = -1.0
        self.dep_est = 0.0

    def run(self):
        p = self.p
        if self.BEACH_SURVEY != self.survey_last:           # a new daily survey: re-estimate the deposition part
            self.survey_last = self.BEACH_SURVEY
            self.dep_est = self.BEACH_SURVEY - (p.beach0 - p.beach_k * self.H)
        self.BEACH_EST = p.beach0 - p.beach_k * self.H + self.dep_est
        lo = p.beach_target - p.beach_band
        self.BEACH_LOW = self.BEACH_EST < lo or (self.BEACH_LOW and self.BEACH_EST < lo + p.beach_hyst)
        fb = [self.SFB1, self.SFB2, self.SFB3, self.SFB4]
        if self.RESET:
            for i in range(4):
                self.blocked[i], self.miss[i] = False, 0
        if not self.ENABLE:
            for i in range(4):
                self.cmd[i] = False
                self.miss[i] = 0
        else:
            for i in range(4):
                if self.cmd[i] and not fb[i]:
                    self.miss[i] += 1
                else:
                    self.miss[i] = 0
                if self.miss[i] >= 3:
                    self.blocked[i] = True
            if self.T >= self.next_rot:
                self.alt = 1 - self.alt
                self.next_rot = self.T + p.spig_rot_h * 3600
            want = [False] * 4
            if self.BEACH_EST < p.beach_target - p.beach_band:
                want[0], want[1] = True, True                # build the beach at the wall
            elif self.BEACH_EST > p.beach_target + p.beach_band:
                want[2], want[3] = True, True
            else:
                want[self.alt], want[2 + self.alt] = True, True
            for side in range(2):                           # replace a blocked spigot by the other on its side
                a, b = 2 * side, 2 * side + 1
                if want[a] and self.blocked[a] and not self.blocked[b]:
                    want[a], want[b] = False, True
                elif want[b] and self.blocked[b] and not self.blocked[a]:
                    want[b], want[a] = False, True
            n_open = 0
            for i in range(4):
                if want[i] and not self.blocked[i]:
                    self.cmd[i] = True
                    n_open += 1
                else:
                    self.cmd[i] = False
            if n_open == 0:                                 # never shut every spigot while slurry is coming
                for i in range(4):
                    if n_open == 0 and not self.blocked[i]:
                        self.cmd[i] = True
                        n_open += 1
        self.SPIGOT_BLOCKED = self.blocked[0] or self.blocked[1] or self.blocked[2] or self.blocked[3]
        self.S1, self.S2, self.S3, self.S4 = self.cmd[0], self.cmd[1], self.cmd[2], self.cmd[3]


class SeepageControl:
    """Toe sump: lead pump starts at SUMP_ON, both at SUMP_HH, stop at SUMP_OFF; the lead alternates. A pump
    commanded on that does not run (or reports unavailable) is a fault: the other one takes over at once."""

    def __init__(self, p: P):
        self.p = p
        self.SUMP, self.RFB1, self.RFB2, self.AV1, self.AV2, self.RESET = 0.3, False, False, True, True, False
        self.P1, self.P2, self.PUMP_FAULT, self.SUMP_HIGH, self.OVERFLOW = False, False, False, False, False
        self.lead = 0
        self.n_on = 0
        self.fault = [False, False]
        self.miss = [0, 0]
        self.cmd = [False, False]

    def run(self):
        p = self.p
        fb, av = [self.RFB1, self.RFB2], [self.AV1, self.AV2]
        if self.RESET:
            self.fault = [False, False]
            self.miss = [0, 0]
        for i in range(2):
            if self.cmd[i] and not fb[i]:
                self.miss[i] += 1
            else:
                self.miss[i] = 0
            if self.miss[i] >= 2 or not av[i]:
                self.fault[i] = True
        if self.SUMP >= p.sump_hh:
            self.n_on = 2
        elif self.SUMP >= p.sump_on and self.n_on == 0:
            self.n_on = 1
        elif self.SUMP <= p.sump_off and self.n_on > 0:
            self.n_on = 0
            self.lead = 1 - self.lead
        order = [self.lead, 1 - self.lead]
        self.cmd = [False, False]
        k = 0
        for j in range(2):
            i = order[j]
            if k < self.n_on and not self.fault[i]:
                self.cmd[i] = True
                k += 1
        self.P1, self.P2 = self.cmd[0], self.cmd[1]
        self.PUMP_FAULT = self.fault[0] or self.fault[1]
        self.SUMP_HIGH = self.SUMP >= p.sump_hh or (self.SUMP_HIGH and self.SUMP >= p.sump_hh - p.sump_hyst)
        self.OVERFLOW = self.SUMP >= 0.999


class SeepageMonitor:
    """Expected seepage from the pond level vs the measured seepage, plus turbidity. Measured / expected above
    SEEP_RATIO_WARN for SEEP_WARN_H = anomaly; cloudy water = turbidity high. Either one asks for an inspection;
    both together (or turbidity rising past the warning) = piping warning: the agent takes head off the dam."""

    def __init__(self, p: P):
        self.p = p
        self.H, self.LEVEL_OK, self.SEEP, self.TURB, self.RESET = p.h_op, True, 0.0, p.turb_base, False   # inputs
        self.RATIO, self.ANOMALY, self.TURB_HIGH, self.PIPING, self.WARN = 1.0, False, False, False, False
        self.RATIO_OK = True                                # the ratio is live (pond above the seepage threshold)
        self.ratio_f = 1.0
        self.base = 1.0                                     # accepted seepage ratio (engineer re-baselines after a repair)
        self.over = 0

    def run(self):
        p = self.p
        expected = p.seep_k * max(self.H - p.seep_h0, 0.0)
        ok = self.LEVEL_OK and expected > 0.002
        if ok:
            r = self.SEEP / expected
            if self.RATIO_OK:
                self.ratio_f = self.ratio_f + (r - self.ratio_f) * p.dt / (3600.0 + p.dt)
            else:                                           # live again after a spell below the threshold
                self.ratio_f = r
        self.RATIO_OK = ok
        if self.RESET:
            self.base = self.ratio_f
            self.over = 0
        self.RATIO = self.ratio_f / self.base
        if self.RATIO > p.seep_ratio_warn:
            self.over += 1
        else:
            self.over = 0
        self.ANOMALY = self.over * p.dt >= p.seep_warn_h * 3600
        self.TURB_HIGH = self.TURB > p.turb_warn or (self.TURB_HIGH and self.TURB > p.turb_warn - p.turb_hyst)
        self.PIPING = self.ANOMALY and self.TURB_HIGH
        self.WARN = self.ANOMALY or self.TURB_HIGH


class SpillwayMonitor:
    """Post-closure: the pond is over the spillway crest but the spillway is carrying far less than it should
    (debris) for 6 scans = blocked spillway."""

    def __init__(self, p: P):
        self.p = p
        self.H, self.SPILL_FLOW, self.ENABLE, self.RESET = p.h_op, 0.0, False, False
        self.BLOCKED = False
        self.count = 0

    def run(self):
        p = self.p
        head = self.H - p.spill_crest
        if self.ENABLE and head > 0.1:
            expected = p.spill_k * head * math.sqrt(head)
            if self.SPILL_FLOW < 0.5 * expected:
                self.count += 1
            else:
                self.count = 0
        else:
            self.count = 0
        if self.count >= 6:
            self.BLOCKED = True
        if self.RESET:
            self.BLOCKED, self.count = False, 0


class TrendMonitor:
    """Slow trends: 7-day least-squares slope of the pore-pressure ratio left over after the part the pond level and
    recent rain explain (the piezometer response the engineer of record calibrates: KP per m of pond, K_INF per mm
    of infiltrating rain, lag TAU_PP_H), and of the seepage ratio. A sustained rise is a warning (a blocked drain,
    internal erosion) that a weekly review or a quarterly visit would catch late."""
    N = 168                                                 # hourly samples, 7 days

    def __init__(self, p: P):
        self.p = p
        self.ENABLE, self.RU, self.H, self.SEEP_RATIO, self.RESET = False, 0.0, p.h_op, 1.0, False
        self.RAIN = 0.0                                     # mm/h, data list
        self.SEEP_OK = True                                 # SeepageMonitor.RATIO_OK
        self.seep_n = 0                                     # consecutive hourly samples with a live seepage ratio
        self.RU_SLOPE, self.SEEP_SLOPE, self.WARN = 0.0, 0.0, False
        self.rb = [0.0] * self.N
        self.sb = [0.0] * self.N
        self.pp_exp = 9.81 * p.kp * p.h_op                 # kPa, expected wall pressure (level + rain, lagged)
        self.r_mem = 0.0                                    # mm, infiltrating rain still in the beach
        self.lag_init = False
        self.head = 0
        self.count = 0
        self.scan_in_hour = 0

    def run(self):
        p = self.p
        if not self.lag_init:
            self.pp_exp, self.lag_init = 9.81 * p.kp * self.H, True
        self.r_mem += -self.r_mem * p.dt / (p.tau_inf_h * 3600) + self.RAIN * p.dt / 3600
        self.pp_exp += (9.81 * p.kp * self.H + p.k_inf * self.r_mem - self.pp_exp) * p.dt / (p.tau_pp_h * 3600)
        if not self.ENABLE or self.RESET:
            self.count, self.head, self.scan_in_hour, self.WARN, self.seep_n = 0, 0, 0, False, 0
            self.RU_SLOPE, self.SEEP_SLOPE = 0.0, 0.0
        else:
            self.scan_in_hour += 1
            if self.scan_in_hour * p.dt >= 3600:
                self.scan_in_hour = 0
                self._hourly()

    def _hourly(self):                                      # ST: the body of the IF above
        p = self.p
        resid = self.RU - self.pp_exp / p.pp_ref
        self.rb[self.head], self.sb[self.head] = resid, self.SEEP_RATIO
        self.head = (self.head + 1) % self.N
        if self.count < self.N:
            self.count += 1
        if self.SEEP_OK:
            self.seep_n = min(self.seep_n + 1, self.N)
        else:
            self.seep_n = 0
        n = self.count
        if n < 72:                                          # need 3 days
            return                                          # ST: IF n >= 72 THEN ... END_IF
        start = (self.head - n + self.N) % self.N
        xm = (n - 1) / 2.0
        sr = ss = 0.0
        for k in range(n):
            i = (start + k) % self.N
            sr += self.rb[i]
            ss += self.sb[i]
        rm, sm = sr / n, ss / n
        sxx = sxr = sxs = 0.0
        for k in range(n):
            i = (start + k) % self.N
            dx = k - xm
            sxx += dx * dx
            sxr += dx * (self.rb[i] - rm)
            sxs += dx * (self.sb[i] - sm)
        self.RU_SLOPE = sxr / sxx * 24.0                     # per day
        self.SEEP_SLOPE = sxs / sxx * 24.0 if self.seep_n >= n else 0.0     # only over a live window
        self.WARN = self.RU_SLOPE > p.trend_ru_per_day or self.SEEP_SLOPE > p.trend_seep_per_day


class TreatmentControl:
    """Treatment feed valve (care & maintenance, closure): treat what is in the contingency / closure pond at up to
    TREAT_CAP, but never past the daily discharge permit."""

    def __init__(self, p: P):
        self.p = p
        self.ENABLE, self.CP_FRAC, self.TREATED_TODAY = False, 0.0, 0.0      # inputs
        self.POS, self.PERMIT_REACHED = 0.0, False                          # outputs

    def run(self):
        p = self.p
        remaining = p.permit_m3_day - self.TREATED_TODAY
        self.PERMIT_REACHED = self.ENABLE and remaining <= 0.0
        if not self.ENABLE or remaining <= 0.0 or self.CP_FRAC < 0.00001:
            self.POS = 0.0
        else:                                               # near empty: drain with a 1 h time constant (no chatter)
            rate = min(p.treat_cap, remaining / p.dt, self.CP_FRAC * p.cp_cap / 3600.0)
            self.POS = rate / p.treat_cap


ST_NAMES = ["DESIGN_BASIS", "DAM_WALL", "SEEPAGE", "BEACH", "EQUIPMENT", "INSTRUMENTS"]


class SurveillanceStatus:
    """The agent's view of the facility for the HMI overview: green 0 / yellow 1 / orange 2 / red 3 for each
    subsystem, the overall status (including the inspection band) and a packed status word (2 bits each)."""

    def __init__(self, p: P):
        self.p = p
        self.H, self.MOL, self.ABOVE_MOL, self.AMBER, self.RED, self.TREND_WARN = p.h_op, p.mol_op, False, False, False, False
        self.SUMP_HIGH, self.TURB_HIGH, self.SEEP_ANOMALY, self.SUMP_OVERFLOW = False, False, False, False
        self.BEACH = p.beach(p.h_op)
        self.PUMP_FAULT, self.OVERPRESSURE, self.SPIGOT_BLOCKED, self.DECANT_BLOCKED = False, False, False, False
        self.SUMP_PUMP_FAULT, self.SPILL_BLOCKED = False, False
        self.L1_FAULT, self.L2_FAULT, self.LEVEL_LOST, self.PP_LOST = False, False, False, False
        self.INSP_BAND = 0
        self.ST_BASIS = self.ST_WALL = self.ST_SEEP = self.ST_BEACH = self.ST_EQUIP = self.ST_INSTR = 0
        self.ST_OVERALL, self.STATUS_WORD = 0, 0

    def run(self):
        p = self.p
        b = 0
        if self.ABOVE_MOL:
            b = 1
        if self.H > p.h_hh:
            b = 2
        if self.H > p.h_max:
            b = 3
        w = 0
        if self.TREND_WARN:
            w = 1
        if self.AMBER:
            w = 2
        if self.RED:
            w = 3
        s = 0
        if self.SUMP_HIGH:
            s = 1
        if self.TURB_HIGH or self.SEEP_ANOMALY:
            s = 2
        if (self.TURB_HIGH and self.SEEP_ANOMALY) or self.SUMP_OVERFLOW:
            s = 3
        be = 0
        if self.BEACH < p.beach_target - p.beach_band:
            be = 1
        if self.BEACH < p.min_beach + 10.0:
            be = 2
        if self.BEACH < p.min_beach:
            be = 3
        n = int(self.PUMP_FAULT) + int(self.SPIGOT_BLOCKED) + int(self.DECANT_BLOCKED) + \
            int(self.SUMP_PUMP_FAULT) + int(self.SPILL_BLOCKED)
        e = min(n, 2)
        if self.OVERPRESSURE:
            e = 2
        i = 0
        if self.L1_FAULT or self.L2_FAULT or self.PP_LOST:
            i = 1
        if self.LEVEL_LOST:
            i = 2
        self.ST_BASIS, self.ST_WALL, self.ST_SEEP, self.ST_BEACH, self.ST_EQUIP, self.ST_INSTR = b, w, s, be, e, i
        self.ST_OVERALL = max(b, w, s, be, e, i, self.INSP_BAND)
        self.STATUS_WORD = b + 4 * w + 16 * s + 64 * be + 256 * e + 1024 * i + 4096 * self.ST_OVERALL


ALARM2_BITS = ["PHASE_PENDING", "ABOVE_MOL", "SPIGOT_BLOCKED", "BEACH_LOW", "DECANT_BLOCKED", "SUMP_PUMP_FAULT",
               "SUMP_HIGH", "SUMP_OVERFLOW", "SEEPAGE_ANOMALY", "TURBIDITY_HIGH", "PIPING_WARNING", "TREND_WARNING",
               "PERMIT_REACHED", "SPILLWAY_BLOCKED", "OVERPRESSURE_TRIP", "PUMP_FAULT", "INSPECTION_OVERDUE",
               "EARTHQUAKE", "INSPECT_ORANGE", "INSPECT_RED"]


class EventLog:
    """Audit trail for the HMI: each new alarm (rising edge in either alarm word) becomes an event (time, code);
    code = bit number, +32 for the second word. Keeps the last 5 for the HMI and a running count."""
    N = 32

    def __init__(self, p: P):
        self.T, self.WORD1, self.WORD2 = 0.0, 0, 0
        self.COUNT, self.LAST_T, self.LAST_CODE = 0, 0.0, -1
        self.E_T = [0.0] * 5
        self.E_CODE = [-1] * 5
        self.prev1 = self.prev2 = 0
        self.bt = [0.0] * self.N
        self.bc = [0] * self.N
        self.head = 0

    def run(self):
        for w in range(2):                                  # bit by bit, oldest bit first (ST has no SHR here)
            if w == 0:
                a, b = self.WORD1, self.prev1
            else:
                a, b = self.WORD2, self.prev2
            for i in range(32):
                ba = a % 2
                bb = b % 2
                a = (a - ba) // 2
                b = (b - bb) // 2
                if ba == 1 and bb == 0:
                    code = 32 * w + i
                    self.bt[self.head], self.bc[self.head] = self.T, code
                    self.head = (self.head + 1) % self.N
                    self.COUNT += 1
                    self.LAST_T, self.LAST_CODE = self.T, code
        self.prev1, self.prev2 = self.WORD1, self.WORD2
        for k in range(5):
            if k < self.COUNT:
                j = (self.head - 1 - k + self.N) % self.N
                self.E_T[k], self.E_CODE[k] = self.bt[j], self.bc[j]


class AlarmPack2:
    """Second alarm DWORD (ALARM2_BITS): inputs A0..A19, output ALARM_WORD."""

    def __init__(self, p: P):
        for i in range(len(ALARM2_BITS)):
            setattr(self, "A%d" % i, False)
        self.ALARM_WORD = 0

    def run(self):
        w = 0
        for i in range(len(ALARM2_BITS)):
            if getattr(self, "A%d" % i):
                w += 1 << i
        self.ALARM_WORD = w


def pack(flags):
    word = 0
    for i, f in enumerate(flags):
        if f:
            word |= 1 << i
    return word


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
