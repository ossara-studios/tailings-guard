"""Parameters for the Ossara tailings storage facility (TSF) demo.

All values are ASSUMPTIONS for a generic 50,000 t/day arid copper mine, not site data.
On a real site the dam-safety limits come from the engineer of record (EOR / RTFE).
"""
import math
from dataclasses import dataclass


@dataclass
class P:
    dt: float = 300.0            # s, scan cycle of controller and simulator (5 min)

    # --- pond geometry: stage-storage V(h) = A0*h + 0.5*A1*h^2 ---
    A0: float = 0.30e6           # m2 pond area at h = 0
    A1: float = 0.05e6           # m2 of extra area per m of level
    crest: float = 10.0          # m dam crest (pond datum)
    catch: float = 12e6          # m2 catchment draining to the pond
    runoff: float = 0.6          # runoff coefficient during storms

    # --- operating point (same for every strategy, so the comparison is fair) ---
    h_op: float = 6.0            # m normal operating level = start level = level-control setpoint

    # --- water balance (m3/s) ---
    slurry_q: float = 0.95       # net water to pond with the tailings (after water locked in voids)
    seep_loss: float = 0.02      # loss to ground
    evap_mm_d: float = 6.0       # mean pan evaporation, mm/day
    pan_k: float = 0.7           # pan-to-lake factor
    demand_mean: float = 0.95    # plant process-water demand

    # --- reclaim pump station (barge): 3 pumps, at most 2 run (2 duty + 1 standby) ---
    n_pumps: int = 3
    n_duty: int = 2
    pump_cap: float = 1.0        # m3/s each at full speed
    pump_min_speed: float = 0.3  # fraction of full speed (VFD minimum)
    q_start: float = 0.15        # m3/s station setpoint at which the lead pump starts
    q_stop: float = 0.10         # m3/s ... and stops (hysteresis)
    lag_start: float = 0.98      # x pump_cap: second pump starts above this setpoint
    lag_stop: float = 0.85       # x pump_cap: second pump stops below this setpoint
    static_kpa: float = 785.0    # kPa discharge pressure from 80 m static head
    friction_k: float = 49.0     # kPa per (m3/s)^2 of station flow (about 20 m friction at 2 m3/s)
    shutoff_kpa: float = 1250.0  # kPa against a closed discharge valve (dead-head)
    p_trip_kpa: float = 1100.0   # kPa overpressure trip (latched until reset on the HMI)
    h_min: float = 2.0           # m pump suction floor (dry-run)
    ramp_up: float = 0.05        # m3/s per scan, setpoint ramp limit up (0.6 m3/s per hour)
    ramp_down: float = 0.05      # m3/s per scan, setpoint ramp limit down (interlocks can cut faster)
    pump_head_m: float = 80.0    # total head pond -> plant, for energy
    pump_eff: float = 0.75

    # --- contingency (emergency) water pond at the plant ---
    # Reclaim water above plant demand is stored here and returned to the plant later,
    # so pre-storm drawdown water is banked, not lost. Finite: EAE stops transfers when full.
    cp_cap: float = 1.0e6        # m3 capacity
    cp_init: float = 0.0         # m3 at start (empty, so make-up water use is visible)
    cp_high: float = 0.95        # fraction full at which EAE blocks transfers
    cp_spill_free: float = 0.5   # m freeboard below which the HH interlock may still pump into a full contingency
                                 # pond (its overflow is a release: accepted only when the dam is about to overtop)
    cp_return_max: float = 0.5   # m3/s max return flow to the plant water tank
    cp_return_below: float = 0.7  # tank fraction below which the contingency pond starts returning water

    # --- plant process-water tank and make-up water valve ---
    tank_cap: float = 20000.0    # m3 (about 6 h of demand)
    tank_init: float = 0.6       # fraction full at start
    tank_divert: float = 0.9     # above this fraction, reclaim beyond demand is diverted to the contingency pond
    tank_sp: float = 0.5         # make-up valve PI setpoint (fraction full), below the pond-return threshold
    makeup_max: float = 1.2      # m3/s with the make-up valve fully open
    makeup_kp: float = 4.0       # PI gain (valve fraction per tank fraction)
    makeup_ti_s: float = 7200.0  # PI integral time

    # --- dam safety limits (EAE hard limits) ---
    min_free: float = 1.5        # m minimum freeboard
    min_beach: float = 60.0      # m minimum beach length
    beach0: float = 220.0        # m beach length at h = 0
    beach_k: float = 20.0        # m of beach lost per m of level
    max_dd: float = 0.30         # m/day max drawdown rate
    max_dd_amber: float = 0.10   # m/day max drawdown rate when pore pressure above amber
    ru_amber: float = 0.85       # pore-pressure trigger levels (ratio to reference)
    ru_red: float = 0.95
    ru_hyst: float = 0.02        # deadband on the trigger levels
    ru_red_off_delay_s: float = 3600.0  # s of valid readings below the deadband before red clears (raising is immediate)
    h_hh: float = 7.7            # m very-high-level interlock (trip)
    h_hh_reset: float = 7.6      # m interlock reset (deadband stops chattering on sensor noise)
    h_alarm: float = 7.5         # m high-level alarm (operator action in the fixed-rules baseline)

    # --- pore-pressure stand-ins (NOT a geotechnical model) ---
    kp: float = 0.55             # wall piezometers PP1/PP2: kPa per (9.81 x m of pond level)
    tau_pp_h: float = 36.0       # wall response time
    k_inf: float = 0.011         # kPa per mm of recent rain infiltrating the beach (~ +0.05 ru for 200 mm)
    tau_inf_h: float = 48.0      # infiltration store decay time
    kp_found: float = 0.40       # foundation piezometer PP3
    tau_found_h: float = 240.0   # foundation response time (10 days)
    eq_kpa_per_g: float = 20.0   # excess pore pressure per g of peak ground acceleration
    tau_eq_h: float = 24.0       # decay of earthquake excess pore pressure

    # --- inspection-priority score (surveillance prioritisation, NOT a liquefaction model) ---
    # every weight and threshold is a placeholder to be set by the engineer of record
    w_pp_level: float = 25.0     # points at ru >= ru_red, 0 at ru <= insp_ru0
    insp_ru0: float = 0.75
    w_pp_trend: float = 20.0     # points at a 24 h rise >= insp_trend_hi (ru per day), 0 at <= insp_trend_lo
    insp_trend_lo: float = 0.005
    insp_trend_hi: float = 0.05
    w_beach: float = 20.0        # points at the minimum beach, 0 at the design beach
    beach_design: float = 100.0  # m (beach at the 6.0 m operating level)
    w_rain: float = 10.0         # points at >= insp_rain_hi mm in 72 h, 0 at <= insp_rain_lo
    insp_rain_lo: float = 10.0
    insp_rain_hi: float = 100.0
    w_loading: float = 10.0      # up to 5 as drawdown nears its limit (50-100 %) + 5 if the level was above its limit in 24 h
    w_health: float = 15.0       # 15 level lost, 8 piezometers lost, 5 one level transmitter faulty
    w_forecast: float = 10.0     # points at >= insp_fc_hi mm of forecast rain in the next 72 h (from the optimizer)
    insp_fc_lo: float = 20.0
    insp_fc_hi: float = 100.0
    eq_pga_g: float = 0.05       # g: an earthquake above this forces Red until the next inspection
    band_yellow: float = 25.0
    band_orange: float = 50.0
    band_red: float = 75.0
    band_hyst: float = 5.0       # a band steps down only when the score is this far below its threshold ...
    band_off_delay_s: float = 21600.0  # ... for 6 h (escalation is immediate)
    insp_green_h: float = 168.0  # required inspection interval per band (hours)
    insp_yellow_h: float = 24.0
    insp_orange_h: float = 12.0
    insp_red_h: float = 1.0      # first inspection after escalating to Red
    insp_red_repeat_h: float = 6.0  # then repeat every 6 h while Red (continuous surveillance in between)

    # --- EAE function-block constants (array sizes in the Structured Text must match the windows) ---
    lvl_lo: float = 0.0          # m level transmitter valid range
    lvl_hi: float = 11.0
    lvl_spike_m: float = 0.3     # m largest believable change in one scan
    lvl_frozen_tol: float = 1e-4 # m: a 2 h window (24 scans) varying less than this is a frozen transmitter
    lvl_disagree_m: float = 0.25 # m: transmitters further apart than this disagree (use the higher)
    inflow_window_s: float = 43200.0   # 12 h least-squares window (144 scans)
    inflow_min_s: float = 10800.0      # 3 h of data before the estimate is valid
    inflow_tau_s: float = 14400.0      # 4 h low-pass on the inflow estimate
    lc_tau_s: float = 1800.0     # level-control filter time constant
    lc_gain: float = 0.5         # m3/s per m of level error
    watchdog_s: float = 7200.0   # optimizer recommendation older than this = stale
    rec_qmax: float = 4.8        # m3/s: above installed outflow (3 pumps + decant at the crest, 4.73) = invalid
    rec_floor_tol: float = 0.05  # m3/s: a recommendation this far below min(level control, plant demand) is raised
    rec_low_s: float = 3600.0    # s: a recommendation under the floor this long = optimizer broken, FALLBACK
    approve_hold_s: float = 21600.0  # approval expiry / re-ask after rejection
    dd_margin: float = 0.85      # drawdown ceiling uses this fraction of the limit
    dd_engage: float = 0.25      # ceiling applies once the pond falls faster than this fraction of the limit
    dry_margin_m: float = 0.3    # dry-run stop at h_min + this

    # --- human in the loop ---
    approve_band: float = 0.15   # m3/s above demand that EAE applies without operator approval
    operator_delay_h: float = 0.5  # default time for the operator to answer an HMI prompt

    # --- life stages (phase 0 operation, 1 care & maintenance, 2 closure, 3 post-closure) ---
    mol_op: float = 6.5          # m maximum operating level in operation: keeps room for the 120 mm design storm
    mol_cm: float = 6.5          # m ... in care & maintenance
    cm_h_sp: float = 5.0         # m agent's level target in care & maintenance: decant inlet + 1 m. Holding the
                                 # lowest level the decant serves needs continuous control; the weekly crew
                                 # keeps the OMS manual's h_op - 0.5 m for margin between visits
    closure_h_final: float = 3.5  # m pond level at the end of closure dewatering
    closure_rate: float = 0.05   # m/day planned dewatering rate (target curve), sized to the treatment permit
    closure_dd: float = 0.15     # m/day drawdown limit during closure (dam slopes saturated after years of operation)
    mol_margin: float = 0.3      # m: in closure, MOL = dewatering target + this
    mol_pc: float = 6.0          # m after closure: spillway crest + 0.5 m (the spillway passes the design storm below it)
    mol_recover_frac: float = 0.9  # above MOL after closure: win the storm allowance back at this share of the slope limit
    mol_reduce_m: float = 0.5    # m: on a piping or trend warning the agent lowers MOL and target by this

    # --- deposition: 4 discharge spigots (1-2 at the dam wall, 3-4 at the back of the facility) ---
    beach_rate_m_d: float = 1.0  # m/day the beach grows (all tailings at the wall) or shrinks (all at the back)
    beach_dep_max: float = 40.0  # m bound on the deposition effect on the beach
    beach_target: float = 100.0  # m beach the deposition plan keeps (design beach at the operating level)
    beach_band: float = 5.0      # m deadband around the target
    beach_hyst: float = 2.0      # m: beach-low clears this far above its trip point (no flapping)
    spig_rot_h: float = 12.0     # h agent rotation period
    beach_survey_noise: float = 1.0  # m, daily beach survey (drone / satellite) uncertainty

    # --- decant tower (gravity outlet to the contingency / closure pond) ---
    dec_k: float = 0.707         # m3/s per sqrt(m) of head over the inlet with the valve fully open
    dec_inlet: float = 4.0       # m decant inlet level
    decant_in_operation: bool = False  # this facility reclaims by barge while operating; decant is the idle-plant outlet

    # --- seepage collection at the dam toe ---
    seep_k: float = 0.015        # m3/s of collected seepage per m of pond above seep_h0
    seep_h0: float = 4.0
    sump_cap: float = 1500.0     # m3 toe sump
    sump_pump_cap: float = 0.05  # m3/s each, 2 pumps returning seepage to the pond
    sump_on: float = 0.6         # fraction: lead pump starts
    sump_hh: float = 0.8         # fraction: second pump starts / high alarm
    sump_hyst: float = 0.1       # sump-high clears this far below high-high (no flapping)
    sump_off: float = 0.2        # fraction: pumps stop
    turb_base: float = 5.0       # NTU clear seepage
    turb_warn: float = 25.0      # NTU agent seepage warning
    turb_hyst: float = 3.0       # NTU: turbidity-high clears only this far below the warning (no flapping)
    turb_visual: float = 50.0    # NTU cloudy enough to notice by eye on a sump check
    seep_ratio_warn: float = 1.3  # measured / expected seepage above this for seep_warn_h = anomaly
    seep_warn_h: float = 6.0

    # --- treatment and permitted discharge (closure / idle plant) ---
    treat_cap: float = 0.4       # m3/s treatment capacity
    permit_m3_day: float = 30000.0  # m3/day discharge permit
    spill_crest: float = 5.5     # m post-closure spillway crest
    spill_k: float = 17.0        # m3/s per m^1.5: 10 m broad-crested spillway (1.7 x 10 m)

    # --- trends (post-closure) ---
    trend_ru_per_day: float = 0.003  # pore-pressure ratio rise per day (7-day fit) that counts as a trend
    trend_seep_per_day: float = 0.02  # seepage ratio rise per day that counts as a trend
    w_seepage: float = 15.0      # inspection points for a seepage anomaly / piping warning
    w_trend: float = 15.0        # inspection points for a weekly pore-pressure or seepage trend
    w_basis: float = 0.0         # inspection points above the max operating level (0: storms use the allowance by design; level is scored as loading)

    # --- workload: ASSUMPTIONS to validate against an OMS manual and industry contacts (hours per task) ---
    wk_shift_check_h: float = 0.25    # manual: level and pump check, 3 shifts a day
    wk_walkover_h: float = 1.0        # manual: daily dam walk-over; agent: walk-over at the scheduler's interval
    wk_sump_check_h: float = 0.5      # manual: daily seepage sump check
    wk_spigot_rot_h: float = 2.0      # manual: weekly spigot rotation
    wk_data_review_h: float = 2.0     # manual: weekly piezometer / seepage data review
    wk_report_h: float = 3.0          # manual: weekly compliance record; agent: 0.5 h sign-off of the generated one
    wk_report_signoff_h: float = 0.5
    wk_engineer_insp_h: float = 4.0   # both: monthly engineer inspection
    wk_event_insp_h: float = 2.0      # manual: inspection after heavy rain; agent: Red inspection
    wk_approval_h: float = 0.25       # agent: answering an HMI prompt
    wk_remote_review_h: float = 1.0   # agent, post-closure: engineer reviews a Yellow alert remotely (no site trip)
    wk_reset_h: float = 0.5           # both: resetting a trip / clearing a fault on site
    wk_repair_h: float = 2.0          # both: people's time per repair (blocked spigot, sump pump, decant, ...)
    wk_pump_session_h: float = 4.0    # manual, care & maintenance: weekly pumping session
    wk_site_visit_h: float = 16.0     # manual, post-closure: quarterly visit including travel
    manual_inspect_days: float = 30.0  # engineer inspection interval (both)
    manual_visit_days: float = 90.0    # post-closure visit interval (manual)
    heavy_rain_mm: float = 25.0        # mm in 24 h that triggers a manual event inspection

    @property
    def h_max(self):             # tightest of the freeboard and beach-length limits
        return min(self.crest - self.min_free, (self.beach0 - self.min_beach) / self.beach_k)

    def area(self, h):
        return self.A0 + self.A1 * h

    def vol(self, h):
        return self.A0 * h + 0.5 * self.A1 * h * h

    def level(self, v):
        a, b = 0.5 * self.A1, self.A0
        return (-b + math.sqrt(b * b + 4 * a * v)) / (2 * a)

    def beach(self, h):
        return self.beach0 - self.beach_k * h

    @property
    def pp_ref(self):
        return 9.81 * self.kp * self.h_max

    @property
    def pp_ref_found(self):
        return 9.81 * self.kp_found * self.h_max

    def kwh_per_m3(self):
        return 1000 * 9.81 * self.pump_head_m / self.pump_eff / 3.6e6
