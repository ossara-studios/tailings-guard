"""Tailings facility simulator (the Python model's physics).

Each 5-minute step takes:
  - exogenous inputs from EAE's data list: rain (mm/h), evaporation (mm/day), plant water demand (m3/s),
    tailings water to the pond (m3/s), life stage (0 operation, 1 care & maintenance, 2 closure, 3 post-closure);
  - commands from EAE: reclaim pumps (run/speed), make-up valve, discharge spigots, decant valve, seepage sump
    pumps, treatment feed valve. Only pumps and valves: that is what a tailings facility's water is managed with.
It returns what the field instruments would read. Faults model the "routine slips" (a blocked spigot, a failed
sump pump, a partly blocked decant, piping, a pore-pressure creep, a blocked spillway) as well as sensor and pump
faults, a closed discharge valve and earthquakes.

Pore pressure, seepage and the beach are stand-ins (simple, labelled), NOT geotechnical models.
"""
import math
import random

from .params import P

LOG_HEADER = ["day", "level_m", "freeboard_m", "beach_m", "ru", "q_pump", "q_set", "demand",
              "runoff_m3s", "makeup_m3s", "cp_volume_m3", "tank_frac", "p_disch_kpa", "ru_found", "pumps_running",
              "phase", "q_decant", "q_seep", "sump_frac", "turbidity_ntu", "q_treat", "q_spill", "beach_dep_m",
              "pond_volume_m3", "wall_share"]
WALL = (0, 1)                                       # spigots 1-2 at the dam wall, 3-4 at the back


class Faults:
    """Fault times in seconds from the start of the run (None = no fault)."""

    def __init__(self, l1_stuck=None, levels_lost=None, pump_trip=None, pump_trip_n=1, valve_closed=None,
                 valve_closed_h=2.0, earthquake=None, pga_g=0.15, spigot_block=None, spigot_ids=(0,),
                 sump_pump_fail=None, sump_pump_ids=(0,), decant_block=None, decant_block_frac=0.7, piping=None,
                 piping_per_day=0.6, pp_creep=None, pp_creep_kpa_d=0.25, spillway_block=None,
                 spillway_block_frac=0.85, repair_h=8.0, pp_offset_kpa=0.0):
        self.l1_stuck = l1_stuck              # level transmitter L1 freezes (value still looks valid)
        self.levels_lost = levels_lost        # both level transmitters drop out (bad quality)
        self.pump_trip, self.pump_trip_n = pump_trip, pump_trip_n   # running reclaim pump(s) trip and stay off
        self.valve_closed, self.valve_closed_h = valve_closed, valve_closed_h   # discharge valve shut
        self.earthquake, self.pga_g = earthquake, pga_g
        self.spigot_block, self.spigot_ids = spigot_block, spigot_ids             # spigot(s) blocked
        self.sump_pump_fail, self.sump_pump_ids = sump_pump_fail, sump_pump_ids   # sump pump(s) fail
        self.decant_block, self.decant_block_frac = decant_block, decant_block_frac  # decant partly blocked
        self.piping, self.piping_per_day = piping, piping_per_day   # internal erosion: seepage and turbidity grow
        self.pp_creep, self.pp_creep_kpa_d = pp_creep, pp_creep_kpa_d   # slow pore-pressure rise (blocked drain)
        self.spillway_block, self.spillway_block_frac = spillway_block, spillway_block_frac  # debris on the spillway
        self.repair_h = repair_h              # time a crew needs on site to clear a fault once dispatched
        self.pp_offset_kpa = pp_offset_kpa    # wall starts with this much drain-blockage pressure (poor drainage)


class Plant:
    def __init__(self, p: P, faults=None, seed=3, h0=None, phase0=0, cp0=None):
        self.p, self.f = p, faults or Faults()
        self.t = 0.0
        self.h = p.h_op if h0 is None else h0
        self.V = self.V0 = p.vol(self.h)
        self.pp_creep = self.f.pp_offset_kpa                # kPa of drain-blockage pressure build-up
        self.pp = 9.81 * p.kp * self.h + self.pp_creep      # wall piezometer zone (lagged)
        self.pp_found = 9.81 * p.kp_found * self.h + 0.5 * self.pp_creep   # foundation piezometer zone (slow)
        self.r_inf = 0.0                                    # rain infiltration store (mm)
        self.eq_excess = 0.0                                # earthquake excess pore pressure (kPa)
        self.pga = 0.0                                      # accelerometer reading for the last step
        self.cp = self.cp0 = p.cp_init if cp0 is None else cp0
        self.tank = self.tank0 = p.tank_init * p.tank_cap
        self.tripped = [False] * p.n_pumps
        op = phase0 == 0
        self.running = [op and i == 0 for i in range(p.n_pumps)]   # operating: lead pump supplying the plant
        self.q_act = p.demand_mean if op else 0.0
        self.p_disch = p.static_kpa + p.friction_k * self.q_act ** 2 if op else 0.0
        self.rnd = random.Random(seed)                      # existing instruments
        self.rnd2 = random.Random(seed + 1000)              # new instruments (separate stream)
        self.stuck_val = None
        self.log = []
        self._trip_done = self._eq_done = False
        # new equipment state
        self.beach_dep = 0.0                                # m deposition effect on the beach
        self.spig_flow = [False] * 4                        # spigots actually discharging
        self.spig_blocked = [False] * 4
        self.wall_share = 0.5
        self.beach_survey = p.beach(self.h)                 # last daily survey reading
        self.sump = self.sump0 = 0.3 * p.sump_cap
        self.sump_running = [False, False]
        self.sump_failed = [False, False]
        self.piping = 0.0                                   # relative extra seepage from internal erosion
        self.dec_blocked = 0.0
        self.dec_pos = 0.0
        self.q_dec = self.q_seep = self.q_sump = self.q_treat = self.q_spill = 0.0
        self.spill_blocked = 0.0
        self.treated_today = 0.0
        self.day = 0
        self.phase = phase0
        self.slurry_now = phase0 == 0
        self.repaired = set()                               # faults cleared by a crew
        self.effect = {}                                    # fault -> first time it mattered (a blocked spigot in use)
        # running totals (m3, kWh)
        self.spill = self.cp_spill = self.tank_over = 0.0
        self.to_tank = self.to_cp = self.cp_returned = self.makeup = self.draw = self.shortfall = 0.0
        self.pumped = self.evap = self.energy_kwh = 0.0
        self.slurry_in = self.runoff_in = self.seeped = self.demand_total = 0.0
        self.seep_collected = self.sump_returned = self.sump_overflow = 0.0
        self.decanted = self.treated = self.over_permit = self.spillway_out = 0.0
        self.vol_sum = 0.0
        self.release_log = []                               # cumulative untreated release per step (m3)
        self.min_free = 99.0
        self.max_ru = 0.0

    # --- helpers ---
    def ru(self):
        return (self.pp + self.eq_excess) / self.p.pp_ref

    def valve_is_closed(self):
        f = self.f
        return f.valve_closed is not None and f.valve_closed <= self.t < f.valve_closed + f.valve_closed_h * 3600

    def _active(self, name):
        start = getattr(self.f, name)
        return start is not None and self.t >= start and name not in self.repaired

    def repair(self, name):
        """A crew on site clears a fault (blocked spigot, failed sump pump, decant or spillway debris, drain)."""
        self.repaired.add(name)
        if name == "spigot_block":
            self.spig_blocked = [False] * 4
        if name == "sump_pump_fail":
            self.sump_failed = [False, False]
        if name == "decant_block":
            self.dec_blocked = 0.0
        if name == "spillway_block":
            self.spill_blocked = 0.0

    def turbidity(self):
        """Fines carried by the seepage: grows with internal erosion, clears once a filter is placed (repair)."""
        k = 0.5 if "piping" in self.repaired else 6.0
        return self.p.turb_base * (1 + k * self.piping)

    def beach(self):
        return self.p.beach(self.h) + self.beach_dep

    def expected_seep(self, h):
        p = self.p
        return p.seep_k * max(h - p.seep_h0, 0.0)

    def sensors(self):
        """Field instrument readings (what EAE reads). NaN = bad quality."""
        p = self.p
        l1 = self.h + self.rnd.gauss(0, 0.02)
        l2 = self.h + self.rnd.gauss(0, 0.02)
        if self.f.l1_stuck is not None and self.t >= self.f.l1_stuck:
            if self.stuck_val is None:
                self.stuck_val = l1
            l1 = self.stuck_val
        if self.f.levels_lost is not None and self.t >= self.f.levels_lost:
            l1 = l2 = math.nan
        ppw = self.pp + self.eq_excess
        s = dict(t=self.t, L1=l1, L2=l2,
                 PP1=ppw + self.rnd.gauss(0, 0.5), PP2=ppw + self.rnd.gauss(0, 0.5),
                 PP3=self.pp_found + self.rnd.gauss(0, 0.5),
                 Qpump=self.q_act, P_disch=self.p_disch, PGA=self.pga,
                 tank_frac=self.tank / p.tank_cap, cp_frac=self.cp / p.cp_cap)
        for i in range(p.n_pumps):
            s[f"RUN{i + 1}"] = self.running[i]
            s[f"AVAIL{i + 1}"] = not self.tripped[i]
        r = self.rnd2
        turb = self.turbidity()
        s.update(SEEP_FLOW=max(self.q_seep * (1 + r.gauss(0, 0.03)), 0.0), TURB=max(turb + r.gauss(0, 0.5), 0.0),
                 SUMP_FRAC=self.sump / p.sump_cap, DEC_FLOW=max(self.q_dec * (1 + r.gauss(0, 0.02)), 0.0),
                 DEC_POS=self.dec_pos, BEACH_SURVEY=self.beach_survey, TREAT_FLOW=self.q_treat,
                 TREATED_TODAY=self.treated_today, SPILL_FLOW=self.q_spill, PHASE_NOW=self.phase,
                 SLURRY_ON=self.slurry_now)
        for i in range(2):
            s[f"SUMP_RUN{i + 1}"] = self.sump_running[i]
            s[f"SUMP_AVAIL{i + 1}"] = not self.sump_failed[i]
        for i in range(4):
            s[f"SPIG_FB{i + 1}"] = self.spig_flow[i]
        return s

    def step(self, cmd, ext):
        """cmd: run, speed (reclaim pumps), makeup (0-1), q_set (log), spig (4 bools), dec_pos (0-1),
        sump_run (2 bools), treat_pos (0-1).  ext: rain_mm_h, evap_mm_d, demand, slurry, phase."""
        p, dt, f = self.p, self.p.dt, self.f
        phase = int(ext.get("phase", 0))
        self.phase = phase
        self.slurry_now = ext["slurry"] > 0

        # --- faults that act at a moment in time ---
        if f.pump_trip is not None and self.t >= f.pump_trip and not self._trip_done:
            order = [i for i in range(p.n_pumps) if self.running[i]] + \
                    [i for i in range(p.n_pumps) if not self.running[i]]
            for i in order[:f.pump_trip_n]:
                self.tripped[i] = True
            self._trip_done = True
        self.pga = 0.0
        if f.earthquake is not None and self.t >= f.earthquake and not self._eq_done:
            self.pga, self._eq_done = f.pga_g, True
            self.eq_excess += p.eq_kpa_per_g * f.pga_g
        if self._active("spigot_block"):
            for i in f.spigot_ids:
                self.spig_blocked[i] = True
        if self._active("sump_pump_fail"):
            for i in f.sump_pump_ids:
                self.sump_failed[i] = True
        if self._active("decant_block"):
            self.dec_blocked = f.decant_block_frac
        if self._active("spillway_block"):
            self.spill_blocked = f.spillway_block_frac
        if self._active("piping"):
            self.piping = min(self.piping + f.piping_per_day * dt / 86400, 3.0)
        if self._active("pp_creep"):
            self.pp_creep += f.pp_creep_kpa_d * dt / 86400

        # --- reclaim pump station ---
        q = 0.0
        for i in range(p.n_pumps):
            self.running[i] = bool(cmd["run"][i]) and not self.tripped[i]
            if self.running[i]:
                q += min(max(cmd["speed"][i], p.pump_min_speed), 1.0) * p.pump_cap
        any_run = any(self.running)
        if self.h <= p.h_min:                                # physical dry-run: no suction
            q = 0.0
        if self.valve_is_closed():
            q = 0.0
            self.p_disch = p.shutoff_kpa if any_run else 0.0
        else:
            self.p_disch = (p.static_kpa + p.friction_k * q * q) if any_run else 0.0

        # --- decant tower (gravity, to the contingency / closure pond) ---
        self.dec_pos = min(max(cmd.get("dec_pos", 0.0), 0.0), 1.0)
        q_dec = self.dec_pos * p.dec_k * math.sqrt(max(self.h - p.dec_inlet, 0.0)) * (1.0 - self.dec_blocked)

        # --- seepage to the toe sump, sump pumps back to the pond ---
        q_seep = self.expected_seep(self.h) * (1.0 + self.piping)
        q_sump = 0.0
        sr = cmd.get("sump_run", [False, False])
        for i in range(2):
            self.sump_running[i] = bool(sr[i]) and not self.sump_failed[i]
            if self.sump_running[i]:
                q_sump += p.sump_pump_cap
        q_sump = min(q_sump, self.sump / dt + q_seep)
        self.sump += (q_seep - q_sump) * dt
        if self.sump > p.sump_cap:                           # sump overflows to the environment
            self.sump_overflow += self.sump - p.sump_cap
            self.sump = p.sump_cap

        # --- post-closure spillway (passive) ---
        q_spill = 0.0
        if phase == 3 and self.h > p.spill_crest:
            q_spill = p.spill_k * (1.0 - self.spill_blocked) * (self.h - p.spill_crest) ** 1.5

        # --- pond water balance ---
        demand = ext["demand"]
        rain = ext["rain_mm_h"] / 3600 / 1000                # m/s
        runoff = rain * p.catch * p.runoff + rain * p.area(self.h)
        evap = ext["evap_mm_d"] / 86400 / 1000 * p.area(self.h) * p.pan_k
        self.V = max(self.V + (ext["slurry"] + runoff - evap - p.seep_loss - q - q_dec - q_seep + q_sump - q_spill)
                     * dt, 0.0)
        if p.level(self.V) > p.crest:                        # overtopping
            self.spill += self.V - p.vol(p.crest)
            self.V = p.vol(p.crest)
        h_new = p.level(self.V)

        # --- pore-pressure stand-ins ---
        self.r_inf += -self.r_inf * dt / (p.tau_inf_h * 3600) + ext["rain_mm_h"] * dt / 3600
        target = 9.81 * p.kp * h_new + p.k_inf * self.r_inf + self.pp_creep
        self.pp += (target - self.pp) * dt / (p.tau_pp_h * 3600)
        self.pp_found += (9.81 * p.kp_found * h_new + 0.5 * self.pp_creep - self.pp_found) * dt / (p.tau_found_h * 3600)
        self.eq_excess -= self.eq_excess * dt / (p.tau_eq_h * 3600)

        # --- deposition: tailings through the open, unblocked spigots shape the beach ---
        sp = cmd.get("spig", [True, False, True, False])
        flowing = [bool(sp[i]) and not self.spig_blocked[i] for i in range(4)]
        if "spigot_block" not in self.effect and ext["slurry"] > 0 and any(sp[i] and self.spig_blocked[i] for i in range(4)):
            self.effect["spigot_block"] = self.t
        self.spig_flow = flowing if ext["slurry"] > 0 else [False] * 4
        n = sum(flowing)
        if ext["slurry"] > 0:
            self.wall_share = (sum(flowing[i] for i in WALL) / n) if n else 0.5
            self.beach_dep += p.beach_rate_m_d * (self.wall_share - 0.5) * 2.0 * dt / 86400
            self.beach_dep = min(max(self.beach_dep, -p.beach_dep_max), p.beach_dep_max)

        # --- plant water tank, contingency pond, make-up valve, treatment ---
        tank_frac = self.tank / p.tank_cap
        if phase == 0:
            to_tank = q if tank_frac < p.tank_divert else min(q, demand)
        else:
            to_tank = 0.0                                    # no plant running: pumped water goes to the pond
        to_cp = q - to_tank
        self.cp += (to_cp + q_dec) * dt
        q_treat = min(min(max(cmd.get("treat_pos", 0.0), 0.0), 1.0) * p.treat_cap, self.cp / dt)
        self.cp -= q_treat * dt
        if self.cp > p.cp_cap:                               # contingency pond overflows: untreated release
            self.cp_spill += self.cp - p.cp_cap
            self.cp = p.cp_cap
        ret = 0.0
        if phase == 0:
            ret = min(p.cp_return_max * min(max((p.cp_return_below - tank_frac) / 0.1, 0.0), 1.0), self.cp / dt)
        self.cp -= ret * dt
        mk = min(max(cmd["makeup"], 0.0), 1.0) * p.makeup_max
        avail = self.tank / dt + to_tank + ret + mk
        draw = min(demand, avail)
        self.tank += (to_tank + ret + mk - draw) * dt
        if self.tank > p.tank_cap:
            self.tank_over += self.tank - p.tank_cap
            self.tank = p.tank_cap
        # treated water is discharged under the permit (counted per day)
        day = int(self.t // 86400)
        if day != self.day:
            self.day, self.treated_today = day, 0.0
        before = self.treated_today
        self.treated_today += q_treat * dt
        self.over_permit += max(self.treated_today - max(before, p.permit_m3_day), 0.0)

        # --- daily beach survey (drone / satellite) ---
        if int((self.t + dt) // 86400) != int(self.t // 86400):
            self.beach_survey = self.p.beach(h_new) + self.beach_dep + self.rnd2.gauss(0, p.beach_survey_noise)

        # --- totals and log ---
        self.to_tank += to_tank * dt
        self.to_cp += to_cp * dt
        self.cp_returned += ret * dt
        self.makeup += mk * dt
        self.draw += draw * dt
        self.shortfall += (demand - draw) * dt
        self.pumped += q * dt
        self.energy_kwh += q * dt * p.kwh_per_m3()
        self.evap += evap * dt
        self.slurry_in += ext["slurry"] * dt
        self.runoff_in += runoff * dt
        self.seeped += p.seep_loss * dt
        self.demand_total += demand * dt
        self.seep_collected += q_seep * dt
        self.sump_returned += q_sump * dt
        self.decanted += q_dec * dt
        self.treated += q_treat * dt
        self.spillway_out += q_spill * dt
        self.q_dec, self.q_seep, self.q_sump, self.q_treat, self.q_spill = q_dec, q_seep, q_sump, q_treat, q_spill
        self.h, self.q_act = h_new, q
        self.vol_sum += self.V * dt
        self.release_log.append(self.cp_spill + self.sump_overflow + self.spill)
        free = p.crest - self.h
        self.min_free = min(self.min_free, free)
        ru = self.ru()
        self.max_ru = max(self.max_ru, ru)
        self.log.append((self.t / 86400, self.h, free, self.beach(), ru, q, cmd.get("q_set", 0.0), demand,
                         runoff, mk, self.cp, self.tank / p.tank_cap, self.p_disch,
                         self.pp_found / p.pp_ref_found, sum(self.running),
                         phase, q_dec, q_seep, self.sump / p.sump_cap, self.turbidity(),
                         q_treat, q_spill, self.beach_dep, self.V, self.wall_share))
        self.t += dt
