"""Forecast-driven optimizer (IT layer, outside EAE, advisory only).

Every hour it takes the 72 h rain forecast, builds a 24-member ensemble around it (forecast error that
grows with lead time, plus a 40 mm 'design allowance' storm at a random time in each member, so a dry
forecast is never trusted blindly), and picks the reclaim flow whose 90th-percentile peak pond level stays
below the level target. Among the flows that meet it, it picks the one that best matches plant demand,
does not overfill the contingency pond, and does not jump around from one hour to the next. EAE decides whether and how the recommendation is applied.
"""
import numpy as np

from .params import P


class Optimizer:
    name = "optimizer"

    def __init__(self, p: P, n_members=24, horizon_h=72, level_cap=7.5, allowance_mm=40.0, seed=11):
        self.p, self.nm, self.H = p, n_members, horizon_h
        self.cap_lvl, self.allow, self.seed = level_cap, allowance_mm, seed
        self.base_grid = [0.4, 0.6, 0.8, 1.1, 1.3, 1.6, 2.0]
        self.q_last = None                                   # previous recommendation (move suppression)

    def _members(self, fc):
        rng = np.random.default_rng(self.seed)              # common random numbers: stable decisions
        fc = np.asarray(fc, dtype=float)
        k = np.arange(self.H)
        sig = 0.3 + 0.4 * k / self.H
        m = fc[None, :] * np.exp(rng.normal(0.0, 1.0, (self.nm, self.H)) * sig - sig * sig / 2)
        t0 = rng.integers(6, self.H - 24, self.nm)
        for i, s0 in enumerate(t0):
            m[i, s0:s0 + 18] += self.allow / 18
        return m

    def recommend(self, s, h, fc, evap_mm_d, slurry=None, h_sp=None, mol=None, q_ff=0.0):
        """Operation (h_sp None): reclaim flow that keeps the storm peak below the level cap and matches plant
        demand. Other life stages: total pond outflow that follows EAE's level target h_sp (closure curve,
        care & maintenance level) and keeps the storm peak below mol + the operation storm allowance."""
        p = self.p
        demand, cap = s["demand"], s["pump_cap"]
        slurry = p.slurry_q if slurry is None else slurry
        cap_lvl = self.cap_lvl
        q_tgt = None
        if h_sp is not None:
            cap_lvl = mol + (self.cap_lvl - p.mol_op)
            q_tgt = min(max(q_ff + p.lc_gain * (h - h_sp), 0.0), cap)
            grid = np.unique(np.minimum(np.array([0.0] + self.base_grid + [q_tgt]), cap))
        else:
            grid = np.unique(np.minimum(np.array(self.base_grid + [demand]), cap))
        mem = self._members(fc)                              # (M, H) mm/h
        V = np.full((grid.size, self.nm), p.vol(h))
        peak = np.full_like(V, h)
        ev_rate = evap_mm_d / 86400 / 1000 * p.pan_k
        a, b = 0.5 * p.A1, p.A0
        for k in range(self.H):
            lv = (-b + np.sqrt(b * b + 4 * a * V)) / (2 * a)
            area = p.A0 + p.A1 * lv
            run = mem[None, :, k] / 1000 / 3600 * (p.catch * p.runoff + area)
            V = np.maximum(V + (slurry + run - ev_rate * area - p.seep_loss - grid[:, None]) * 3600, 0.0)
            peak = np.maximum(peak, (-b + np.sqrt(b * b + 4 * a * V)) / (2 * a))
        p90 = np.sort(peak, axis=1)[:, int(0.9 * self.nm) - 1]
        viol = np.maximum(p90 - cap_lvl, 0.0)
        short = np.maximum(demand - grid, 0.0)               # m3/s the plant must take from elsewhere
        extra = np.maximum(grid - demand, 0.0)               # m3/s sent to the contingency pond
        room = max(p.cp_cap * p.cp_high - s["cp_frac"] * p.cp_cap, 0.0)
        cp_over = np.maximum(extra * self.H * 3600 - room, 0.0) / (self.H * 3600)
        move = 0.0 if self.q_last is None else 0.5 * np.abs(grid - self.q_last)   # do not flip-flop hourly
        if q_tgt is None:
            cost = 1e4 * viol + 50.0 * cp_over + 1.0 * short + 0.2 * extra + move
            base = demand
        else:                                                # follow the target; storm room first
            cost = 1e4 * viol + 50.0 * cp_over + 1.0 * np.abs(grid - q_tgt) + move
            base = q_tgt
        i = int(np.argmin(cost))
        q = float(grid[i])
        self.q_last = q
        return dict(t=s["t"], q=q, p90=float(p90[i]), emergency=q > base + p.approve_band,
                    infeasible=bool(viol[i] > 0), fc_rain72=float(np.sum(fc)))
