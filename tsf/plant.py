"""Tailings facility simulator (the Python model's physics).

Each 5-minute step takes:
  - exogenous inputs (in the live demo they come from EAE's data list): rain (mm/h), evaporation (mm/day),
    plant water demand (m3/s), tailings water to the pond (m3/s);
  - commands from EAE: run/stop and speed for each of the 3 reclaim pumps, make-up valve position.
It returns what the field instruments would read: two pond level transmitters, three piezometers, reclaim
flow, discharge pressure, pump run feedback and availability, plant tank level, contingency pond level and an
accelerometer. Faults can be injected (frozen or lost level signals, pump trips, closed discharge valve,
earthquake).

Pore pressure here is a stand-in (lagged response to pond level, rain infiltration and earthquakes), NOT a
geotechnical model.
"""
import math
import random

from .params import P

LOG_HEADER = ["day", "level_m", "freeboard_m", "beach_m", "ru", "q_pump", "q_set", "demand",
              "runoff_m3s", "makeup_m3s", "cp_volume_m3", "tank_frac", "p_disch_kpa", "ru_found", "pumps_running"]


class Faults:
    """Fault times in seconds from the start of the run (None = no fault)."""

    def __init__(self, l1_stuck=None, levels_lost=None, pump_trip=None, pump_trip_n=1, valve_closed=None,
                 valve_closed_h=2.0, earthquake=None, pga_g=0.15):
        self.l1_stuck = l1_stuck              # level transmitter L1 freezes (value still looks valid)
        self.levels_lost = levels_lost        # both level transmitters drop out (bad quality)
        self.pump_trip, self.pump_trip_n = pump_trip, pump_trip_n   # running pump(s) trip and stay off
        self.valve_closed, self.valve_closed_h = valve_closed, valve_closed_h   # discharge valve shut
        self.earthquake, self.pga_g = earthquake, pga_g


class Plant:
    def __init__(self, p: P, faults=None, seed=3):
        self.p, self.f = p, faults or Faults()
        self.t = 0.0
        self.h = p.h_op
        self.V = self.V0 = p.vol(self.h)
        self.pp = 9.81 * p.kp * self.h                     # wall piezometer zone (lagged)
        self.pp_found = 9.81 * p.kp_found * self.h          # foundation piezometer zone (slow)
        self.r_inf = 0.0                                    # rain infiltration store (mm)
        self.eq_excess = 0.0                                # earthquake excess pore pressure (kPa)
        self.pga = 0.0                                      # accelerometer reading for the last step
        self.cp = self.cp0 = p.cp_init
        self.tank = self.tank0 = p.tank_init * p.tank_cap
        self.tripped = [False] * p.n_pumps
        self.running = [i == 0 for i in range(p.n_pumps)]  # steady state: lead pump supplying the plant
        self.q_act = p.demand_mean
        self.p_disch = p.static_kpa + p.friction_k * self.q_act ** 2
        self.rnd = random.Random(seed)
        self.stuck_val = None
        self.log = []
        self._trip_done = self._eq_done = False
        # running totals (m3, kWh)
        self.spill = self.cp_spill = self.tank_over = 0.0
        self.to_tank = self.to_cp = self.cp_returned = self.makeup = self.draw = self.shortfall = 0.0
        self.pumped = self.evap = self.energy_kwh = 0.0
        self.slurry_in = self.runoff_in = self.seeped = self.demand_total = 0.0
        self.min_free = 99.0
        self.max_ru = 0.0

    # --- helpers ---
    def ru(self):
        return (self.pp + self.eq_excess) / self.p.pp_ref

    def valve_is_closed(self):
        f = self.f
        return f.valve_closed is not None and f.valve_closed <= self.t < f.valve_closed + f.valve_closed_h * 3600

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
        return s

    def step(self, cmd, ext):
        """cmd: run (list of bool), speed (list of 0-1), makeup (0-1), q_set (for the log).
        ext: rain_mm_h, evap_mm_d, demand (m3/s), slurry (m3/s)."""
        p, dt, f = self.p, self.p.dt, self.f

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

        # --- pump station ---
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

        # --- pond water balance ---
        demand = ext["demand"]
        rain = ext["rain_mm_h"] / 3600 / 1000                # m/s
        runoff = rain * p.catch * p.runoff + rain * p.area(self.h)
        evap = ext["evap_mm_d"] / 86400 / 1000 * p.area(self.h) * p.pan_k
        self.V = max(self.V + (ext["slurry"] + runoff - evap - p.seep_loss - q) * dt, 0.0)
        if p.level(self.V) > p.crest:                        # overtopping
            self.spill += self.V - p.vol(p.crest)
            self.V = p.vol(p.crest)
        h_new = p.level(self.V)

        # --- pore-pressure stand-ins ---
        self.r_inf += -self.r_inf * dt / (p.tau_inf_h * 3600) + ext["rain_mm_h"] * dt / 3600
        target = 9.81 * p.kp * h_new + p.k_inf * self.r_inf
        self.pp += (target - self.pp) * dt / (p.tau_pp_h * 3600)
        self.pp_found += (9.81 * p.kp_found * h_new - self.pp_found) * dt / (p.tau_found_h * 3600)
        self.eq_excess -= self.eq_excess * dt / (p.tau_eq_h * 3600)

        # --- plant water tank, contingency pond, make-up valve ---
        tank_frac = self.tank / p.tank_cap
        to_tank = q if tank_frac < p.tank_divert else min(q, demand)
        to_cp = q - to_tank
        self.cp += to_cp * dt
        if self.cp > p.cp_cap:                               # contingency pond overflows
            self.cp_spill += self.cp - p.cp_cap
            self.cp = p.cp_cap
        ret = min(p.cp_return_max * min(max((p.cp_return_below - tank_frac) / 0.1, 0.0), 1.0), self.cp / dt)
        self.cp -= ret * dt
        mk = min(max(cmd["makeup"], 0.0), 1.0) * p.makeup_max
        avail = self.tank / dt + to_tank + ret + mk
        draw = min(demand, avail)
        self.tank += (to_tank + ret + mk - draw) * dt
        if self.tank > p.tank_cap:
            self.tank_over += self.tank - p.tank_cap
            self.tank = p.tank_cap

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
        self.h, self.q_act = h_new, q
        free = p.crest - self.h
        self.min_free = min(self.min_free, free)
        ru = self.ru()
        self.max_ru = max(self.max_ru, ru)
        self.log.append((self.t / 86400, self.h, free, p.beach(self.h), ru, q, cmd.get("q_set", 0.0), demand,
                         runoff, mk, self.cp, self.tank / p.tank_cap, self.p_disch,
                         self.pp_found / p.pp_ref_found, sum(self.running)))
        self.t += dt
