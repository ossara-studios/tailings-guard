"""OPC UA link between EAE and the Python model.

The Python model is the OPC UA server; EAE (or the Python EAE stand-in) is the client and drives time:

  each scan:  read Model.Out.* and Model.Rec.*        (instruments and the latest recommendation)
              run the EAE application on the next row of its data list
              write Model.In.*                        (data-list row, pump/valve commands, values for the IT layer)
              call  Model.Step                        (the model advances 5 minutes)

Namespace urn:ossara:tsf, string NodeIds such as "ns=2;s=Model.Out.L1" (index printed at start-up). Lost
sensors are published with an OPC UA Bad status, which EAE sees as the quality of a VTQ input.
Security: None and anonymous, because a Soft dPAC for Windows OPC UA client only connects unsecured.
"""
import asyncio
import logging
import math
import time

from asyncua import Client, Server, ua

from . import datalist, nodes
from .scenarios import make, metrics, Crew, FAULT_TYPES
from .application import DETECTS
from .eae_fbs import ALARM_BITS, ALARM2_BITS
from .plant import LOG_HEADER

NS = "urn:ossara:tsf"
DT, BT, ST = ua.VariantType.Double, ua.VariantType.Boolean, ua.VariantType.String
NO_REC = -1e18
N = nodes.N_PUMPS

_T = lambda spec: [(n, getattr(ua.VariantType, t)) for n, t in spec]
OUT, REC, IN, FAULT, INFO = _T(nodes.OUT), _T(nodes.REC), _T(nodes.IN), _T(nodes.FAULT), _T(nodes.INFO)
OUT2, IN2 = _T(nodes.OUT2), _T(nodes.IN2)
OUT_KEY, OUT2_KEY = nodes.OUT_KEY, nodes.OUT2_KEY
QUALITY = ("L1", "L2", "PP1", "PP2", "PP3")


_SC = "StatusCode" if "StatusCode" in getattr(ua.DataValue, "__dataclass_fields__", {}) else "StatusCode_"


def _dv(v, vt, bad=False):
    if bad:                                             # asyncua 2.x calls the field StatusCode, 1.x StatusCode_
        return ua.DataValue(ua.Variant(0.0, vt), **{_SC: ua.StatusCode(ua.StatusCodes.BadSensorFailure)})
    return ua.DataValue(ua.Variant(bool(v) if vt == BT else v if vt == ST else float(v), vt))


def _good(dv):
    sc = getattr(dv, _SC, None)
    return sc is None or sc.is_good()


class _Work:
    def log(self, *a):
        pass


class _Routine:
    reduce = False
    work = _Work()


class AlarmFindings:
    """The site crew's view of the plant, on the model side: what EAE has alarmed on (rising edges of the two
    alarm words EAE writes before each Step), mapped to the fault to go and fix (application.DETECTS). The same
    findings the Python application reports offline, so the crew repairs at the same scan."""
    manual, phase = False, 0
    routine = _Routine()

    def __init__(self):
        self.found, self.prev1, self.prev2, self.repaired_now = [], 0, 0, set()

    def update(self, t, w1, w2):
        for word, prev, bits in ((w1, self.prev1, ALARM_BITS), (w2, self.prev2, ALARM2_BITS)):
            new = word & ~prev
            self.found += [(t, DETECTS[n]) for i, n in enumerate(bits) if new >> i & 1 and n in DETECTS]
        self.prev1, self.prev2 = w1, w2

    def findings(self):
        return sorted(self.found)

    def repaired(self, what):
        self.repaired_now.add(what)


class ModelServer:
    """Wraps a Model in an OPC UA server. Model.Step advances it with whatever EAE has written to Model.In.
    With `cfg` (the scenario), a site crew on the model side repairs a fault REPAIR_H hours after EAE alarms on it,
    as offline, and pulses Out.Rep<fault> so EAE resets the block that latched it."""

    def __init__(self, model, scenario_name, url, cfg=None):
        self.model, self.name, self.url = model, scenario_name, url
        self.view = AlarmFindings()
        cfg = cfg or {}
        self.crew = Crew(model.p, model.plant, self.view, cfg.get("slips"), cfg.get("repair_h"))
        self.nodes = {}
        self.steps = 0
        self.record = []                                # every step: what EAE sent and what the plant did
        self.held = {}                                  # last good value of each quality-checked sensor

    async def start(self):
        srv = Server()
        await srv.init()
        srv.set_endpoint(self.url)
        srv.set_server_name("Ossara TSF model")
        srv.set_security_policy([ua.SecurityPolicyType.NoSecurity])
        idx = await srv.register_namespace(NS)
        root = await srv.nodes.objects.add_object(ua.NodeId("Model", idx), ua.QualifiedName("Model", idx))
        for folder, spec in (("In", IN + IN2), ("Out", OUT + OUT2), ("Rec", REC), ("Fault", FAULT), ("Info", INFO)):
            obj = await root.add_object(ua.NodeId(f"Model.{folder}", idx), ua.QualifiedName(folder, idx))
            for name, vt in spec:
                init = "" if vt == ST else False if vt == BT else (NO_REC if (folder, name) == ("Rec", "T") else 0.0)
                v = await obj.add_variable(ua.NodeId(f"Model.{folder}.{name}", idx), ua.QualifiedName(name, idx),
                                           ua.Variant(init, vt))
                if folder in ("In", "Fault"):
                    await v.set_writable()
                self.nodes[f"{folder}.{name}"] = v
        await root.add_method(ua.NodeId("Model.Step", idx), ua.QualifiedName("Step", idx), self._step, [], [])
        self.srv, self.idx = srv, idx
        await self.nodes["Info.Scenario"].write_value(_dv(self.name, ST))
        await self._publish()
        await srv.start()
        return idx

    async def stop(self):
        await self.srv.stop()

    async def _publish(self):
        """Lost sensors: the value is held at the last good reading and <name>_OK goes FALSE (like a gateway's
        quality bit), so one bad signal never fails EAE's whole OPCUA_READ."""
        s, rec = self.model.sensors(), self.model.rec
        for what in FAULT_TYPES:
            s["REP_" + what] = what in self.view.repaired_now
        for base in QUALITY:
            s[base + "_OK"] = not math.isnan(s[base])
            if math.isnan(s[base]):
                s[base] = self.held.get(base, 0.0)
            else:
                self.held[base] = s[base]
        for name, vt in OUT:
            await self.nodes[f"Out.{name}"].write_value(_dv(s[OUT_KEY[name]], vt))
        for name, vt in OUT2:
            await self.nodes[f"Out.{name}"].write_value(_dv(s[OUT2_KEY[name]], vt))
        if rec is not None:
            for name, key in (("T", "t"), ("Q", "q"), ("Emergency", "emergency"), ("Infeasible", "infeasible"),
                              ("P90", "p90"), ("FcRain72", "fc_rain72")):
                await self.nodes[f"Rec.{name}"].write_value(_dv(rec[key], dict(REC)[name]))
        await self.nodes["Info.Steps"].write_value(_dv(self.steps, DT))
        await self.nodes["Info.DataMismatch"].write_value(_dv(self.model.data_mismatch, DT))

    async def _faults(self):
        """Presenter buttons: a fault written True takes effect now and the button resets."""
        m, t = self.model, self.model.plant.t
        f, pl = m.plant.f, m.plant

        def repair_all():
            for name in ("spigot_block", "sump_pump_fail", "decant_block", "piping", "pp_creep", "spillway_block"):
                if getattr(f, name) is not None:
                    pl.repair(name)

        def start(name):                                # a fault started from the presenter panel
            setattr(f, name, t)
            pl.repaired.discard(name)
        actions = dict(PumpTrip=lambda: setattr(f, "pump_trip", t) or setattr(m.plant, "_trip_done", False),
                       L1Freeze=lambda: setattr(f, "l1_stuck", t),
                       LevelsLost=lambda: setattr(f, "levels_lost", t),
                       ValveClosed=lambda: setattr(f, "valve_closed", t),
                       Earthquake=lambda: setattr(f, "earthquake", t) or setattr(m.plant, "_eq_done", False),
                       KillOptimizer=lambda: setattr(m, "optimizer_killed", True),
                       SpigotBlock=lambda: start("spigot_block"), SumpPumpFail=lambda: start("sump_pump_fail"),
                       DecantBlock=lambda: start("decant_block"), Piping=lambda: start("piping"),
                       PressureCreep=lambda: start("pp_creep"), SpillwayDebris=lambda: start("spillway_block"),
                       CrewRepair=repair_all)
        for name, _ in FAULT:
            if await self.nodes[f"Fault.{name}"].read_value():
                actions[name]()
                await self.nodes[f"Fault.{name}"].write_value(_dv(False, BT))

    async def _step(self, parent):
        n = self.nodes
        v = {name: await n[f"In.{name}"].read_value() for name, _ in IN + IN2}
        cmd = dict(run=[v[f"Run{i + 1}"] for i in range(N)], speed=[v[f"Speed{i + 1}"] for i in range(N)],
                   makeup=v["Makeup"], q_set=v["QSet"], spig=[v[f"Spig{i + 1}"] for i in range(4)],
                   dec_pos=v["DecPos"], sump_run=[v["SumpRun1"], v["SumpRun2"]], treat_pos=v["TreatPos"])
        ext = dict(rain_mm_h=v["Rain"], evap_mm_d=v["Evap"], demand=v["Demand"], slurry=v["Slurry"],
                   phase=int(v["Phase"]))
        await self._faults()
        t = self.model.plant.t
        self.view.repaired_now = set()
        self.view.update(t, int(v["AlarmWord"]), int(v["AlarmWord2"]))
        self.crew.step(t)                               # the crew, as offline: after EAE's scan, before the plant step
        self.model.step(cmd, ext, dict(level=v["EAELevel"], cap=v["EAECap"], phase=int(v["EAEPhase"]),
                                       h_sp=v["EAEHsp"], mol=v["EAEMol"], q_ff=v["EAEQff"], opt_on=v["EAEOptOn"]))
        self.steps += 1
        l = self.model.plant.log[-1]
        self.record.append(dict(step=int(v["Step"]), day=l[0], level_m=l[1], q_pump=l[5], q_set=v["QSet"],
                                pumps_running=l[14], makeup=v["Makeup"], tank_frac=l[11], eae_level=v["EAELevel"],
                                mode=int(v["Mode"]), alarm_word=int(v["AlarmWord"]), insp_score=v["InspScore"],
                                insp_band=int(v["InspBand"]), phase=int(v["EAEPhase"]),
                                alarm_word2=int(v["AlarmWord2"]), status_word=int(v["StatusWord"])))
        await self._publish()
        return []


class EAEStandIn:
    """The EAE side in Python: data list + Site (the same function blocks) + the same OPC UA calls EAE makes."""

    def __init__(self, p, data, site, url):
        self.p, self.data, self.site, self.url = p, data, site, url

    async def run(self, speed=None, on_scan=None):
        p, site = self.p, self.site
        async with Client(self.url) as c:
            idx = await c.get_namespace_index(NS)
            node = lambda name: c.get_node(ua.NodeId(f"Model.{name}", idx))
            out_nodes = [node(f"Out.{n}") for n, _ in OUT]
            rec_nodes = [node(f"Rec.{n}") for n, _ in REC]
            in_nodes = [node(f"In.{n}") for n, _ in IN]
            out2_nodes = [node(f"Out.{n}") for n, _ in OUT2]
            in2_nodes = [node(f"In.{n}") for n, _ in IN2]
            model_obj, step_id = c.get_node(ua.NodeId("Model", idx)), ua.NodeId("Model.Step", idx)
            for k, ext in enumerate(self.data):
                t0 = time.perf_counter()
                dvs = await c.read_attributes(out_nodes + rec_nodes)
                s = {}
                for (name, vt), dv in zip(OUT, dvs[:len(OUT)]):
                    s[OUT_KEY[name]] = dv.Value.Value if _good(dv) else math.nan
                for base in QUALITY:                    # EAE: LevelSensorCheck.QUALITY_OK := Model.Out.L1_OK, ...
                    if not s[base + "_OK"]:
                        s[base] = math.nan
                for (name, vt), dv in zip(OUT2, await c.read_attributes(out2_nodes)):    # second OPCUA_READ
                    s[OUT2_KEY[name]] = dv.Value.Value
                for what in FAULT_TYPES:                # crew repaired it on the last step: reset the block
                    if s.pop("REP_" + what):
                        site.repaired(what)
                rv = {name: dv.Value.Value for (name, _), dv in zip(REC, dvs[len(OUT):])}
                rec = None if rv["T"] <= NO_REC / 10 else dict(t=rv["T"], q=rv["Q"], emergency=rv["Emergency"],
                                                               infeasible=rv["Infeasible"], p90=rv["P90"],
                                                               fc_rain72=rv["FcRain72"])
                s["rain"], s["demand"], s["phase"] = ext["rain_mm_h"], ext["demand"], ext.get("phase", 0)
                s["slurry_on"] = ext["slurry"] > 0
                site.status(s)
                cmd, info = site.scan(s, rec)
                fb = getattr(site.ctl, "fb", None)
                vals = [k, ext["rain_mm_h"], ext["evap_mm_d"], ext["demand"], ext["slurry"]] + \
                       cmd["run"] + cmd["speed"] + [cmd["makeup"], cmd["q_set"], site.h_last, site.cap,
                                                    fb.MODE if fb else 0, fb.ALARMS if fb else 0,
                                                    max(info["score"], 0.0), max(info["band"], 0)]
                await c.write_values(in_nodes, [_dv(x, vt) for x, (_, vt) in zip(vals, IN)])
                oi = site.optimizer_inputs()
                vals2 = [ext.get("phase", 0)] + list(cmd["spig"]) + [cmd["dec_pos"]] + list(cmd["sump_run"]) + \
                        [cmd["treat_pos"], oi["phase"], oi.get("h_sp", p.h_op), oi.get("mol", p.mol_op),
                         oi.get("q_ff", 0.0), oi.get("opt_on", True), site.word2,
                         site.surv.STATUS_WORD if not site.manual else 0,
                         site.elog.COUNT if not site.manual else 0]
                await c.write_values(in2_nodes, [_dv(x, vt) for x, (_, vt) in zip(vals2, IN2)])   # second OPCUA_WRITE
                await model_obj.call_method(step_id)
                if on_scan:
                    on_scan(k, s, cmd, info)
                if speed:
                    await asyncio.sleep(max(0.0, p.dt / speed - (time.perf_counter() - t0)))


def _quiet():
    for name in ("asyncua", "asyncua.server", "asyncua.client", "asyncua.uaprotocol"):
        logging.getLogger(name).setLevel(logging.ERROR)


def build(scn, strategy="predictive", record=None, days=None):
    """Model, Site and data list for a scenario (or a weather record), exactly as scenarios.run_full builds them."""
    cfg, p, wx, model, site = make(scn, strategy, weather_csv=record)
    days = days or getattr(wx, "days", 14)
    data = datalist.build(wx, int(days * 86400 / p.dt), p.dt)
    return cfg, p, model, site, data


async def _check(scn, strategy, days, port):
    _quiet()
    url = f"opc.tcp://127.0.0.1:{port}/ossara/model"
    cfg, p, model, site, data = build(scn, strategy, days=days)
    server = ModelServer(model, scn, url, cfg)
    await server.start()
    rows = []
    try:
        standin = EAEStandIn(p, data, site, url)

        def on_scan(k, s, cmd, info):
            rows.append(model.plant.log[-1] + (info["mode"], int(info["pending"]), ";".join(info["alarms"]),
                                               round(info["score"], 2), info["band"]))
        await standin.run(on_scan=on_scan)
    finally:
        await server.stop()
    return metrics(scn, strategy, p, model.plant, site, rows), rows


def check(scn="S2_extreme_storm", strategy="predictive", days=14, port=48410):
    return asyncio.run(_check(scn, strategy, days, port))


async def _serve(scn, record, port, days, out_csv):
    _quiet()
    url = f"opc.tcp://0.0.0.0:{port}/ossara/model"
    cfg, p, model, site, data = build(scn, "predictive", record=record, days=days)
    server = ModelServer(model, scn if not record else record, url, cfg)
    idx = await server.start()
    print(f"Python model OPC UA server: opc.tcp://<this-pc>:{port}/ossara/model   (security None, anonymous)")
    print(f"namespace {NS} = index {idx}; nodes like ns={idx};s=Model.Out.L1, method ns={idx};s=Model.Step")
    print(f"scenario {scn if not record else record}: {len(data)} steps in the data list. Waiting for EAE... "
          "Ctrl+C to stop.")
    last = -1
    try:
        while True:
            await asyncio.sleep(2)
            if server.steps != last:
                last = server.steps
                l = model.plant.log[-1] if model.plant.log else None
                if l:
                    print(f"step {server.steps:5d}  day {l[0]:6.2f}  level {l[1]:.2f} m  pumps {l[14]}  "
                          f"flow {l[5]:.2f} m3/s  tank {100 * l[11]:.0f} %  data mismatches {model.data_mismatch}",
                          flush=True)
            if server.steps >= len(data):
                print("End of the data list reached.")
                break
    finally:
        save_record(server.record, out_csv)
        print(f"{server.steps} steps recorded in {out_csv}. Compare with: python run_demo.py --compare-eae "
              f"{out_csv} --live-scenario {scn}")
        await server.stop()


def serve(scn="S2_extreme_storm", record=None, port=48410, days=None, out_csv="results/eae_run.csv"):
    try:
        asyncio.run(_serve(scn, record, port, days, out_csv))
    except KeyboardInterrupt:
        print("stopped")


async def _standin(scn, record, url, speed, days, rehearse_port, out_csv=None):
    _quiet()
    cfg, p, model, site, data = build(scn, "predictive", record=record, days=days)
    server = None
    if rehearse_port:                                   # model server in the same process (rehearsal)
        url = f"opc.tcp://127.0.0.1:{rehearse_port}/ossara/model"
        server = ModelServer(model, scn, url, cfg)
        await server.start()

    def on_scan(k, s, cmd, info):
        if k % 12 == 0:
            d = s["t"] / 86400
            print(f"day {d:6.2f}  level {site.h_last:.2f} m  Q_SP {cmd['q_set']:.2f}  pumps "
                  f"{''.join('1' if r else '0' for r in cmd['run'])}  valve {100 * cmd['makeup']:.0f} %  "
                  f"{info['mode']:<13s} inspect {['GREEN', 'YELLOW', 'ORANGE', 'RED'][max(info['band'], 0)]:<6s} "
                  f"{','.join(a for a in info['alarms'] if a not in ('PP_AMBER',))}", flush=True)
    try:
        await EAEStandIn(p, data, site, url).run(speed=speed, on_scan=on_scan)
    finally:
        if server:
            if out_csv:
                save_record(server.record, out_csv)
                print(f"{server.steps} steps recorded in {out_csv}")
            await server.stop()


def standin(scn="S2_extreme_storm", record=None, url="opc.tcp://127.0.0.1:48410/ossara/model", speed=None,
            days=None, rehearse_port=None, out_csv=None):
    try:
        asyncio.run(_standin(scn, record, url, speed, days, rehearse_port, out_csv))
    except KeyboardInterrupt:
        print("stopped")


def save_record(record, path):
    import csv
    import os
    if not record:
        return
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(record[0]))
        w.writeheader()
        w.writerows(record)


def compare(record_csv, scn, record=None, operator_delay_h=None):
    """Compare an EAE run recorded by the model server with the Python reference (same scenario, same steps)."""
    import csv
    from .eae_fbs import MODE_NAME
    from .scenarios import run_full
    with open(record_csv, newline="") as f:
        got = list(csv.DictReader(f))
    n = len(got)
    over = None if operator_delay_h is None else dict(operator_delay_h=operator_delay_h)
    r, rows, plant, site = run_full(scn, "predictive", days=n * 300 / 86400, overrides=over, weather_csv=record)
    d_level = max(abs(float(g["level_m"]) - row[1]) for g, row in zip(got, rows))
    d_qset = max(abs(float(g["q_set"]) - row[6]) for g, row in zip(got, rows))
    got_modes = [MODE_NAME[int(g["mode"])] for g in got]
    ref_modes = [row[len(LOG_HEADER)] for row in rows]
    seq = lambda m: [x for i, x in enumerate(m) if i == 0 or m[i - 1] != x]
    peak_got, peak_ref = max(float(g["level_m"]) for g in got), max(row[1] for row in rows)
    same_modes = seq(got_modes) == seq(ref_modes)
    ok = abs(peak_got - peak_ref) <= 0.02 and same_modes
    print(f"{n} steps compared with the Python reference ({scn})")
    print(f"  peak level      EAE {peak_got:.3f} m   reference {peak_ref:.3f} m   (difference {peak_got - peak_ref:+.3f} m)")
    print(f"  largest level difference on any step    {d_level:.4f} m")
    print(f"  largest setpoint difference on any step {d_qset:.4f} m3/s")
    print(f"  mode sequence   {'same' if same_modes else 'DIFFERENT'}: EAE {seq(got_modes)}")
    if not same_modes:
        print(f"                  reference {seq(ref_modes)}")
    print("PASS" if ok else "FAIL (needs peak level within 0.02 m and the same mode sequence)")
    return ok
