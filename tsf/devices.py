"""The pumps, valves and spigots: what each does with its command. Python reference of the EAE blocks
eae/fb/PumpsDevice.st, DecantDevice.st, SumpPumpsDevice.st, SpigotsDevice.st and ValveDevice.st.

In EAE these blocks stand where the I/O to the real equipment goes. They take a command, what is broken (from the
scenario) and, where a pump or a decant needs it, the true pond level; they give the feedback and the flow.
"""
import math


class Devices:
    def __init__(self, p):
        self.p = p
        self.tripped = [False] * p.n_pumps
        self.running = [False] * p.n_pumps
        self.q_pump = self.p_disch = self.dec_pos = 0.0
        self.sump_running, self.sump_failed = [False, False], [False, False]
        self.spig_fb = [False] * 4

    def start(self, phase):
        """State before the first step: in operation the lead reclaim pump is already supplying the plant."""
        p = self.p
        if phase == 0:
            self.running[0] = True
            self.q_pump = p.demand_mean
            self.p_disch = p.static_kpa + p.friction_k * p.demand_mean * p.demand_mean

    def step(self, cmd, slurry_on, h, flt):
        p, clamp = self.p, lambda x: min(max(x, 0.0), 1.0)
        # reclaim pumps on a common discharge valve
        n = flt["pump_trip"]
        for want in (True, False):                           # running pumps trip first
            for i in range(p.n_pumps):
                if n > 0 and self.running[i] == want:
                    self.tripped[i] = True
                    n -= 1
        q = 0.0
        for i in range(p.n_pumps):
            self.running[i] = bool(cmd["run"][i]) and not self.tripped[i]
            if self.running[i]:
                q += min(max(cmd["speed"][i], p.pump_min_speed), 1.0) * p.pump_cap
        any_run = any(self.running)
        if h <= p.h_min or flt["valve_closed"]:              # no suction, or nowhere to go
            q = 0.0
        if not any_run:
            self.p_disch = 0.0
        elif flt["valve_closed"]:
            self.p_disch = p.shutoff_kpa
        else:
            self.p_disch = p.static_kpa + p.friction_k * q * q
        self.q_pump = q
        # decant (gravity)
        self.dec_pos = clamp(cmd.get("dec_pos", 0.0))
        q_dec = self.dec_pos * p.dec_k * math.sqrt(max(h - p.dec_inlet, 0.0)) * (1.0 - flt["decant"])
        # toe sump pumps
        q_sump, sr = 0.0, cmd.get("sump_run", [False, False])
        for i in range(2):
            self.sump_failed[i] = flt["sumps"][i]
            self.sump_running[i] = bool(sr[i]) and not flt["sumps"][i]
            if self.sump_running[i]:
                q_sump += p.sump_pump_cap
        # discharge spigots
        sp = cmd.get("spig", [True, False, True, False])
        open_ = [bool(sp[i]) and not flt["spigots"][i] for i in range(4)]
        self.spig_fb = [x and slurry_on for x in open_]
        return dict(run=list(self.running), q_pump=q, p_disch=self.p_disch, dec_pos=self.dec_pos, q_dec=q_dec,
                    sump_run=list(self.sump_running), q_sump=q_sump, spig=open_,
                    q_treat=clamp(cmd.get("treat_pos", 0.0)) * p.treat_cap,
                    q_makeup=clamp(cmd["makeup"]) * p.makeup_max, q_set=cmd.get("q_set", 0.0))
