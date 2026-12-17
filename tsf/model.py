"""The Python model: plant physics + forecast optimizer, with no networking.

One call per EAE scan:  sensors, rec = model.step(cmd, ext, eae)
  cmd : EAE's commands (pump run/speed, make-up valve, reclaim setpoint for the log)
  ext : this step's exogenous inputs from EAE's data list (rain, evaporation, demand, tailings water)
  eae : values EAE passes to the IT layer (validated level, available outlet capacity, and outside operation
        the life stage's level target and maximum operating level)
returns the instrument readings for the next scan and the latest optimizer recommendation.

The OPC UA server (opcua_link.py) makes exactly this call when EAE has written Model.In, so an EAE run against
the server and an offline run give the same numbers.
"""
from .plant import Plant, Faults
from .optimizer import Optimizer


class Model:
    def __init__(self, p, wx, faults=None, fc_mode="normal", use_optimizer=True, opt_dead=None, h0=None, cp0=None,
                 opt_bad=None):
        self.p, self.wx, self.fc_mode = p, wx, fc_mode
        self.plant = Plant(p, faults or Faults(), h0=h0, phase0=wx.ext(0.0).get("phase", 0), cp0=cp0)
        self.opt = Optimizer(p) if use_optimizer else None
        self.opt_dead = opt_dead if opt_dead is not None else 1e18
        self.opt_bad = opt_bad                      # fault injection: (t0, q) the optimizer outputs q from t0 on
        self.optimizer_killed = False
        self.rec = None
        self.last_opt = -1e18
        self.data_mismatch = 0                      # EAE's data list differs from the model's copy
        self._optimize(dict(level=self.plant.h, cap=p.n_duty * p.pump_cap))
        self.s = self.plant.sensors()               # instrument readings are taken once per step

    def sensors(self):
        return dict(self.s)

    def _optimize(self, eae):
        t = self.plant.t
        if self.opt is None or self.optimizer_killed or t >= self.opt_dead or t - self.last_opt < 3600:
            return
        s = dict(t=t, demand=self.wx.demand(t), pump_cap=eae["cap"], cp_frac=self.plant.cp / self.p.cp_cap)
        fc = self.wx.forecast(t, 72, self.fc_mode)
        if eae.get("phase", 0) == 0:
            self.rec = self.opt.recommend(s, eae["level"], fc, self.p.evap_mm_d)
        elif eae.get("opt_on", True):
            self.rec = self.opt.recommend(s, eae["level"], fc, self.p.evap_mm_d, slurry=0.0, h_sp=eae["h_sp"],
                                          mol=eae["mol"], q_ff=eae.get("q_ff", 0.0))
        else:
            return
        if self.opt_bad is not None and t >= self.opt_bad[0]:
            self.rec = dict(self.rec, q=float(self.opt_bad[1]))
        self.last_opt = t

    def step(self, cmd, ext, eae):
        """Offline: the pumps and valves (plant.dev) run here too."""
        return self._advance(lambda: self.plant.step(cmd, ext), ext, eae)

    def step_flows(self, flow, ext, eae):
        """Live: EAE's device blocks have run the pumps and valves; `flow` is what they did."""
        return self._advance(lambda: self.plant.process(flow, ext), ext, eae)

    def _advance(self, move, ext, eae):
        own = self.wx.ext(self.plant.t)
        if abs(own["rain_mm_h"] - ext["rain_mm_h"]) > 1e-9 or abs(own["demand"] - ext["demand"]) > 1e-9:
            self.data_mismatch += 1                 # EAE is the source of truth; this is a diagnostic only
        move()
        self._optimize(eae)                         # the recommendation for the next scan
        self.s = self.plant.sensors()
        return dict(self.s), self.rec
