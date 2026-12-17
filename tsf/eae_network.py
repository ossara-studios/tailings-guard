"""Runs the generated .fbt files in Python and compares them with the reference, scan by scan.

The wiring check that EAE's compiler cannot do: it accepts any wire whose types match. This reads the XML that goes
into EAE (not the tables it was generated from), so it covers the interfaces, events, constants and connections.
Semantics: an event latches the inputs listed in its WITH, runs the algorithm, then fires the output event.
Temporaries start at zero on every call, as local VARs do in EAE.
"""
import math
import xml.etree.ElementTree as ET
from collections import deque

from . import datalist, nodes, st_runtime



QUALITY = ("L1", "L2", "PP1", "PP2", "PP3")


class Net:
    """An instance of a generated type. `v` holds its pins (and, for a Basic FB, its internals)."""

    def __init__(self, name, xml, _cache=None):
        cache = {} if _cache is None else _cache
        if name not in cache:
            cache[name] = ET.fromstring(xml[name].split("\n", 2)[2])
        root = cache[name]
        self.name = name
        self.with_ = {e.get("Name"): [w.get("Var") for w in e.findall("With")]
                      for k in ("EventInputs", "EventOutputs") for e in root.findall(f"InterfaceList/{k}/Event")}
        self.v = {}
        for d in root.iter("VarDeclaration"):
            size = d.get("ArraySize")
            one = lambda: st_runtime._value(d.get("Type"), None)
            self.v[d.get("Name")] = ([one() for _ in range(int(size.split("..")[1]) + 1)] if size else
                                     st_runtime._value(d.get("Type"), d.get("InitialValue")))
        self.basic = root.find("BasicFB") is not None
        if self.basic:
            key = name + "#algs"
            if key not in cache:
                cache[key] = self._algorithms(root)
            self.algs = cache[key]
            self.out = {a.get("Algorithm"): a.get("Output") for a in root.iter("ECAction")}
            self.alg = {t.get("Condition"): t.get("Destination") for t in root.iter("ECTransition")
                        if t.get("Source") == "START"}
            return
        self.sub, self.types = {}, {}
        net = root.find("FBNetwork")
        for fb in net.findall("FB"):
            s = Net(fb.get("Type"), xml, cache)
            for c in fb.findall("Parameter"):
                old = s.v[c.get("Name")[1:]]
                s.v[c.get("Name")[1:]] = c.get("Value") == "TRUE" if isinstance(old, bool) else type(old)(c.get("Value"))
            self.sub[fb.get("ID")] = s
            self.types[fb.get("Name")] = s
        split = lambda s: tuple(s[1:].split(".")) if "." in s else (None, s[1:])
        self.ev, self.data = {}, {}
        for c in net.findall("EventConnections/Connection"):
            self.ev.setdefault(split(c.get("Source")), []).append(split(c.get("Destination")))
        for c in net.findall("DataConnections/Connection"):
            self.data[split(c.get("Destination"))] = split(c.get("Source"))

    @staticmethod
    def _algorithms(root):
        out = {}
        pins = {d.get("Name") for d in root.iter("VarDeclaration")}
        for a in root.iter("Algorithm"):
            text, loc = a.find("ST").text, []
            if text.startswith("VAR\n"):
                head, text = text[4:].split("END_VAR\n", 1)
                loc = st_runtime.FBDef("x", f"FUNCTION_BLOCK x\nVAR\n{head}END_VAR\n").vars
            fn = st_runtime.FBDef._compile(a.get("Name"), st_runtime._strip_comments(text),
                                           pins | {x[0] for x in loc}, root.get("Name"))
            out[a.get("Name")] = (fn, loc)
        return out

    def _pull(self, inst, pins):
        tgt = self.sub[inst] if inst else self
        for pin in pins:
            src = self.data.get((inst, pin))
            if src:
                tgt.v[pin] = (self.sub[src[0]] if src[0] else self).v[src[1]]

    def fire(self, event):
        """Returns the output events fired, in order."""
        if self.basic:
            alg = self.alg[event]
            fn, loc = self.algs[alg]
            env = _Env(self.v)
            for name, _, typ, _, b in loc:
                zero = st_runtime._value(typ, None)
                env.__dict__[name] = [zero] * (b[1] + 1) if b else zero
            fn(env)
            for k in self.v:
                self.v[k] = env.__dict__[k]
            return [self.out[alg]]
        fired, q = [], deque(self.ev.get((None, event), []))
        while q:
            inst, e = q.popleft()
            if inst is None:
                self._pull(None, self.with_[e])
                fired.append(e)
                continue
            self._pull(inst, self.sub[inst].with_[e])
            for o in self.sub[inst].fire(e):
                q.extend(self.ev.get((inst, o), []))
        return fired


class _Env:
    def __init__(self, v):
        self.__dict__.update(v)


def generated_xml(types):
    return {n: t.xml() for n, t in types.items()}


def check_data(label, rows, xml):
    """DataReplay_<label> must give exactly the data list, with DONE on the last row only, and restart on INIT."""
    net = Net(f"DataReplay_{label}", xml)
    for _ in range(2):
        net.fire("INIT")
        for k, r in enumerate(rows):
            net.fire("REQ")
            v = net.v
            if (v["STEP_NO"], v["RAIN"], v["EVAP"], v["DEMAND"], v["SLURRY"], v["PHASE"], v["DONE"]) != \
                    (k, r["rain_mm_h"], r["evap_mm_d"], r["demand"], r["slurry"], r.get("phase", 0), k == len(rows) - 1):
                return False
    return True


LOST_IN_RAIN = 5.0                                       # day both level signals drop out, storm still coming


def check_scenario(scn, xml, days=None, levels_lost_day=None, reset_by_hmi=False):
    """Runs the reference closed loop and feeds TSF_Site the same readings and button presses.
    levels_lost_day: also lose both level signals then (S6 only loses them after the rain, so without this SAFE
    mode's rain and catchment wires are never exercised).
    reset_by_hmi: after a repair the operator presses the HMI reset, instead of the model server's Out.Rep... pulse.
    Returns (scans, first difference or None)."""
    from .params import P
    from .scenarios import make, Crew, DAYS, DAY, FAULT_TYPES
    cfg, p, wx, model, site = make(scn, "predictive")
    data = datalist.build(wx, int((days or getattr(wx, "days", DAYS)) * DAY / p.dt), p.dt)
    if levels_lost_day is not None:
        model.plant.f.levels_lost = levels_lost_day * DAY
    net = Net("TSF_Site", xml)
    _site_parameters(net, p, P())
    net.v["CREST"], net.v["CATCH"] = p.crest, p.catch
    if net.fire("INIT") != ["INITO"]:
        return 0, "INIT does not reach INITO"
    s, rec, held = model.sensors(), model.rec, {}
    crew = Crew(p, model.plant, site, cfg.get("slips"), cfg.get("repair_h"))
    for k, ext in enumerate(data):
        s["rain"], s["demand"], s["phase"] = ext["rain_mm_h"], ext["demand"], ext.get("phase", 0)
        s["slurry_on"] = ext["slurry"] > 0
        s["VIS_SPILL_DEBRIS"] = model.plant.spill_blocked > 0
        for what in FAULT_TYPES:
            s["REP_" + what] = what in site.resets and not reset_by_hmi
        site.status(s)
        cmd, info = site.scan(s, rec)
        net.v.update(_inputs(k, ext, s, rec, site, held, reset_by_hmi))
        if net.fire("REQ") != ["CNF"]:
            return k, f"scan {k}: REQ does not reach CNF exactly once"
        got, want = {n: net.v[n] for n in net.v}, _expected(k, ext, cmd, site)
        crew.step(s["t"])
        s, rec = model.step(cmd, ext, site.optimizer_inputs())
        want.update(_expected_devices(model.plant))
        assert not {"In_" + n for n, _ in nodes.IN + nodes.IN2} - set(want), "every Model.In node is compared"
        for name, w in want.items():
            if got[name] != w:
                return k, f"scan {k}: {name} = {got[name]!r}, reference {w!r}"
    return len(data), None


def _site_parameters(net, p, default):
    """Scenario parameters other than CREST and CATCH: set on the instances, as you would in EAE."""
    for sub in net.sub.values():
        if not sub.basic:
            _site_parameters(sub, p, default)
            continue
        for name in sub.v:
            a = st_runtime._PARAM_ALIAS.get(name.lower(), name.lower())
            if name.isupper() and hasattr(p, a) and a not in ("crest", "catch") and getattr(p, a) != getattr(default, a):
                sub.v[name] = getattr(p, a)


def _inputs(k, ext, s, rec, site, held, reset_by_hmi):
    """The pins as OPC UA delivers them: a lost sensor keeps its last good value and its _OK goes FALSE."""
    s = dict(s)
    for q in QUALITY:
        s[q + "_OK"] = not math.isnan(s[q])
        if s[q + "_OK"]:
            held[q] = s[q]
        s[q] = held.get(q, 0.0)
    pins = {}
    for spec, key in ((nodes.OUT, nodes.OUT_KEY), (nodes.OUT2, nodes.OUT2_KEY)):
        for name, t in spec:
            v = s[key[name]]
            pins["Out_" + name] = bool(v) if t == "Boolean" else float(v)
    pins.pop("Out_TreatFlow")                              # HMI display only
    r = rec or dict(t=-1e18, q=0.0, infeasible=False, fc_rain72=0.0)
    f = site.ctl.fb
    pins.update(Rec_T=r["t"], Rec_Q=r["q"], Rec_Infeasible=bool(r.get("infeasible")), Rec_FcRain72=r["fc_rain72"],
                Data_Step=k, Data_Rain=ext["rain_mm_h"], Data_Evap=ext["evap_mm_d"], Data_Demand=ext["demand"],
                Data_Slurry=ext["slurry"], Data_Phase=int(ext.get("phase", 0)),
                Hmi_APPROVE=f.APPROVE, Hmi_REJECT=f.REJECT, Hmi_CONFIRM_STAGE=site.lcm.CONFIRM,
                Hmi_CLEAR_REDUCTION=site.lcm.CLEAR, Hmi_INSPECTION_DONE=site.insp.DONE,
                Hmi_RESET_PUMPS=site.station.RESET)
    for name, blk in (("DECANT", site.dec), ("SPIGOT", site.dep), ("SUMP", site.sump), ("SEEPAGE", site.seep),
                      ("SPILLWAY", site.spw), ("TREND", site.trend)):
        pins["Hmi_RESET_" + name] = blk.RESET and reset_by_hmi
    return pins


def _expected_devices(plant):
    """What the pumps, valves and spigots did on this scan (tsf/devices.py)."""
    w, d = plant.flow, plant.dev
    e = dict(QPump=w["q_pump"], PDisch=w["p_disch"], QMakeup=w["q_makeup"], DecPos=w["dec_pos"], QDec=w["q_dec"],
             QSump=w["q_sump"], QTreat=w["q_treat"], SumpRun1=w["sump_run"][0], SumpRun2=w["sump_run"][1],
             **{f"Run{i + 1}": w["run"][i] for i in range(3)}, **{f"Spig{i + 1}": w["spig"][i] for i in range(4)})
    return {**{"In_" + n: v for n, v in e.items()}, **{f"Hmi_AVAIL{i + 1}": not d.tripped[i] for i in range(3)}}


def _expected(k, ext, cmd, site):
    f, m, i, d = site.ctl.fb, site.lcm, site.insp, site.dep
    e = dict(Step=k, Rain=ext["rain_mm_h"], Evap=ext["evap_mm_d"], Demand=ext["demand"], Slurry=ext["slurry"],
             QSet=cmd["q_set"], EAELevel=site.h_last, EAECap=site.cap, Mode=f.MODE,
             AlarmWord=f.ALARMS, InspScore=i.SCORE, InspBand=i.BAND, Phase=ext.get("phase", 0), EAEPhase=m.PHASE,
             EAEHsp=m.H_SP, EAEMol=m.MOL, EAEQff=m.Q_FF, EAEOptOn=m.OPT_ON, AlarmWord2=site.word2,
             StatusWord=site.surv.STATUS_WORD, EventCount=site.elog.COUNT)
    h = dict(PROMPT_ACTIVE=f.PROMPT_ACTIVE, PENDING=f.PENDING, PROMPT_T=f.PROMPT_T, APPROVALS=f.gate.APPROVALS, STAGE_PENDING=m.PHASE_PENDING,
             STAGE_PROMPT_T=m.PROMPT_T, OVERPRESSURE=site.station.OVERPRESSURE, OVERPRESSURE_T=site.station.OVP_T,
             INSP_DUE=i.DUE, INSP_DUE_T=i.DUE_T, INSP_DUE_SET_T=i.DUE_SET_T, INSP_OVERDUE=i.OVERDUE,
             STATUS=site.surv.ST_OVERALL, MARGIN=site.dbg.MARGIN, RU=f.RU, BEACH=d.BEACH_EST,
             RED=f.piezo.RED, AMBER=f.piezo.AMBER, HH=f.hhi.HH, LEVEL_LOST=f.safe.LEVEL_LOST, PUMP_FAULT=site.station.PUMP_FAULT)
    return {**{"In_" + n: v for n, v in e.items()}, **{"Hmi_" + n: v for n, v in h.items()}}
