"""OPC UA link between EAE and the Python model.

The Python model is the OPC UA server; EAE (or the Python EAE stand-in) is the client and drives time:

  once:       call  Model.Start_<data list>           (the model goes back to the first step of that run)
  each scan:  read Model.Out.* and Model.Rec.*        (instruments and the latest recommendation; two reads at once)
              run the EAE application on the next row of its data list, then its pumps, valves and spigots
              write Model.In.*                        (data-list row, flows, values for the IT layer; two writes at once)
When both writes are in, the pond advances 5 minutes and the planner plans again. The last write is only answered
after that, and a connection's requests are taken in order, so reads sent right behind the writes return the new values.
EAE does so: one round trip per scan (about 46 ms in its client) instead of five. `unread` counts steps whose readings
EAE did not fetch before the next one, which would mean the order was not kept.

The server (--model-install) runs in the background and waits: EAE starts, drives and restarts every run.

Namespace urn:tailingsguard:tsf, string NodeIds such as "ns=2;s=Model.Out.L1" (index printed at start-up). Lost
sensors are published with an OPC UA Bad status, which EAE sees as the quality of a VTQ input.
Security: None and anonymous, because a Soft dPAC for Windows OPC UA client only connects unsecured.
"""
import asyncio
import copy
import logging
import math
import time

from asyncua import Client, Server, ua
from asyncua.common.callback import CallbackType

from . import datalist, nodes
from .scenarios import make, metrics, Crew, DEMOS, FAULT_TYPES
from .application import DETECTS
from .devices import Devices
from .eae_fbs import ALARM_BITS, ALARM2_BITS
from .plant import LOG_HEADER

NS = "urn:tailingsguard:tsf"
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
    alarm words EAE writes before each step), mapped to the fault to go and fix (application.DETECTS). The same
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
    """Wraps a Model in an OPC UA server. It advances a step each time EAE has written both halves of Model.In.
    With `cfg` (the scenario), a site crew on the model side repairs a fault REPAIR_H hours after EAE alarms on it,
    as offline, and pulses Out.Rep<fault> so EAE resets the block that latched it."""

    def __init__(self, url, run, out_dir=None, out_csv=None):
        """run: the opening run, from build(). out_dir: where each finished run is recorded (None: nowhere)."""
        self.url, self.out_dir, self.out_csv = url, out_dir, out_csv
        self.nodes = {}
        self.ready = {}                                 # scenario -> run built beforehand, see _serve
        self.record = []                                # every step: what EAE sent and what the plant did
        self._open(run)

    def _open(self, run):
        self._save()                                    # an interrupted run is worth keeping too
        self.name, cfg, model, self.n_steps = run["scn"], run["cfg"] or {}, run["model"], len(run["data"])
        self.model, self.view = model, AlarmFindings()
        self.crew = Crew(model.p, model.plant, self.view, cfg.get("slips"), cfg.get("repair_h"))
        self.written = set()                            # halves of Model.In written since the last step
        self.read, self.unread = True, 0
        self.steps, self.record, self.held = 0, [], {}  # held: last good value of each quality-checked sensor

    def _save(self):
        if self.record and (self.out_dir or self.out_csv):
            path = self.out_csv or f"{self.out_dir}/eae_run_{self.name}.csv"
            save_record(self.record, path)
            print(f"{self.steps} steps recorded in {path}", flush=True)
        self.record = []

    async def start(self):
        srv = Server()
        await srv.init()
        srv.set_endpoint(self.url)
        srv.set_server_name("TailingsGuard model")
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
        for label, scn in nodes.RUNS.items():
            await root.add_method(ua.NodeId(f"Model.Start_{label}", idx), ua.QualifiedName(f"Start_{label}", idx),
                                  self._starter(scn), [], [])
        self.srv, self.idx = srv, idx
        self.first_out = ua.NodeId("Model.Out.SimTime", idx)
        self.last_in = {ua.NodeId(f"Model.In.{spec[-1][0]}", idx): half for half, spec in ((1, IN), (2, IN2))}
        srv.iserver.callback_service.addListener(CallbackType.PostWrite, self._wrote)
        srv.iserver.callback_service.addListener(CallbackType.PostRead, self._was_read)
        await self._publish()
        await srv.start()
        return idx

    async def stop(self):
        self._save()
        await self.srv.stop()

    def _starter(self, scn):
        async def start(parent):
            print(f"EAE starts {scn}", flush=True)
            self._open(copy.deepcopy(self.ready[scn]) if scn in self.ready else build(scn))
            await self._publish()
            return []
        return start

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
        if rec is None:
            await self.nodes["Rec.T"].write_value(_dv(NO_REC, DT))
        else:
            for name, key in (("T", "t"), ("Q", "q"), ("Emergency", "emergency"), ("Infeasible", "infeasible"),
                              ("P90", "p90"), ("FcRain72", "fc_rain72")):
                await self.nodes[f"Rec.{name}"].write_value(_dv(rec[key], dict(REC)[name]))
        await self.nodes["Info.Scenario"].write_value(_dv(self.name, ST))
        await self.nodes["Info.Steps"].write_value(_dv(self.steps, DT))
        await self.nodes["Info.DataMismatch"].write_value(_dv(self.model.data_mismatch, DT))

    async def _faults(self):
        """Presenter buttons: a fault written True takes effect on the next step, when EAE's device blocks have
        read it, and the button resets."""
        m, t = self.model, self.model.plant.t + self.model.p.dt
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

    def _was_read(self, event, service):
        if event.is_external and any(r.NodeId == self.first_out for r in event.request_params.NodesToRead):
            self.read = True

    async def _wrote(self, event, service):
        """After every write: once both halves of Model.In are in (either order), one step, before the write is answered."""
        if not event.is_external:                       # the model's own writes
            return
        for w in event.request_params.NodesToWrite:
            if w.NodeId in self.last_in:
                self.written.add(self.last_in[w.NodeId])
        if len(self.written) == 2:
            self.written.clear()
            self.unread += not self.read
            self.read = False
            await self._step()

    async def _step(self):
        n = self.nodes
        v = {name: await n[f"In.{name}"].read_value() for name, _ in IN + IN2}
        flow = dict(run=[v[f"Run{i + 1}"] for i in range(N)], q_pump=v["QPump"], p_disch=v["PDisch"],
                    q_makeup=v["QMakeup"], q_set=v["QSet"], spig=[v[f"Spig{i + 1}"] for i in range(4)],
                    dec_pos=v["DecPos"], q_dec=v["QDec"], sump_run=[v["SumpRun1"], v["SumpRun2"]],
                    q_sump=v["QSump"], q_treat=v["QTreat"])
        ext = dict(rain_mm_h=v["Rain"], evap_mm_d=v["Evap"], demand=v["Demand"], slurry=v["Slurry"],
                   phase=int(v["Phase"]))
        await self._faults()
        t = self.model.plant.t
        self.view.repaired_now = set()
        self.view.update(t, int(v["AlarmWord"]), int(v["AlarmWord2"]))
        self.crew.step(t)                               # the crew, as offline: after EAE's scan, before the plant step
        self.model.step_flows(flow, ext, dict(level=v["EAELevel"], cap=v["EAECap"], phase=int(v["EAEPhase"]),
                                       h_sp=v["EAEHsp"], mol=v["EAEMol"], q_ff=v["EAEQff"], opt_on=v["EAEOptOn"]))
        self.steps += 1
        l = self.model.plant.log[-1]
        self.record.append(dict(step=int(v["Step"]), day=l[0], level_m=l[1], q_pump=l[5], q_set=v["QSet"],
                                pumps_running=l[14], makeup=round(v["QMakeup"] / self.model.p.makeup_max, 9), tank_frac=l[11], eae_level=v["EAELevel"],
                                mode=int(v["Mode"]), alarm_word=int(v["AlarmWord"]), insp_score=v["InspScore"],
                                insp_band=int(v["InspBand"]), phase=int(v["EAEPhase"]),
                                alarm_word2=int(v["AlarmWord2"]), status_word=int(v["StatusWord"])))
        await self._publish()
        if self.steps == self.n_steps:
            self._save()


class EAEStandIn:
    """The EAE side in Python: data list + Site (the same function blocks) + the same OPC UA calls EAE makes."""

    def __init__(self, p, data, site, url, start=None):
        self.p, self.data, self.site, self.url, self.start = p, data, site, url, start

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
            model_obj = c.get_node(ua.NodeId("Model", idx))
            if self.start:
                await model_obj.call_method(ua.NodeId(f"Model.Start_{self.start}", idx))
            dev = Devices(p)
            dev.start(self.data[0].get("phase", 0))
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
                s.update(Qpump=dev.q_pump, P_disch=dev.p_disch, DEC_POS=dev.dec_pos)
                s.update({f"RUN{i + 1}": dev.running[i] for i in range(N)})
                s.update({f"AVAIL{i + 1}": not dev.tripped[i] for i in range(N)})
                s.update({f"SUMP_RUN{i + 1}": dev.sump_running[i] for i in range(2)})
                s.update({f"SUMP_AVAIL{i + 1}": not dev.sump_failed[i] for i in range(2)})
                s.update({f"SPIG_FB{i + 1}": dev.spig_fb[i] for i in range(4)})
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
                w = dev.step(cmd, ext["slurry"] > 0, s["LEVEL_TRUE"], dict(
                    pump_trip=s["FLT_TRIP"], valve_closed=s["FLT_VALVE"], decant=s["FLT_DECANT"],
                    spigots=[s[f"FLT_SPIG{i + 1}"] for i in range(4)], sumps=[s[f"FLT_SUMP{i + 1}"] for i in range(2)]))
                fb = getattr(site.ctl, "fb", None)
                vals = [k, ext["rain_mm_h"], ext["evap_mm_d"], ext["demand"], ext["slurry"]] + \
                       w["run"] + [w["q_pump"], w["p_disch"], w["q_makeup"], cmd["q_set"], site.h_last, site.cap,
                                   fb.MODE if fb else 0, fb.ALARMS if fb else 0,
                                   max(info["score"], 0.0), max(info["band"], 0)]
                await c.write_values(in_nodes, [_dv(x, vt) for x, (_, vt) in zip(vals, IN)])
                oi = site.optimizer_inputs()
                vals2 = [ext.get("phase", 0)] + w["spig"] + [w["dec_pos"], w["q_dec"]] + w["sump_run"] + \
                        [w["q_sump"], w["q_treat"], oi["phase"], oi.get("h_sp", p.h_op), oi.get("mol", p.mol_op),
                         oi.get("q_ff", 0.0), oi.get("opt_on", True), site.word2,
                         site.surv.STATUS_WORD if not site.manual else 0,
                         site.elog.COUNT if not site.manual else 0]
                await c.write_values(in2_nodes, [_dv(x, vt) for x, (_, vt) in zip(vals2, IN2)])   # second OPCUA_WRITE: the model steps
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
    return dict(scn=scn, cfg=cfg, p=p, model=model, site=site, data=data)


async def _check(scn, strategy, days, port):
    _quiet()
    url = f"opc.tcp://127.0.0.1:{port}/tailingsguard/model"
    # the server opens on another run, as after a finished one: EAE's Start call has to bring up the right one
    start = next((k for k, v in nodes.RUNS.items() if v == scn), None) if strategy == "predictive" else None
    run = build(scn, strategy, days=days)
    server = ModelServer(url, build("S1_design_storm", days=1) if start else run)
    if scn in DEMOS:
        server.ready = {scn: build(scn)}                # as _serve does
    await server.start()
    rows = []
    try:
        standin = EAEStandIn(run["p"], run["data"], run["site"], url, start)

        def on_scan(k, s, cmd, info):
            rows.append(server.model.plant.log[-1] + (info["mode"], int(info["pending"]), ";".join(info["alarms"]),
                                                      round(info["score"], 2), info["band"]))
        await standin.run(on_scan=on_scan)
    finally:
        await server.stop()
    return None if scn in DEMOS else metrics(scn, strategy, run["p"], server.model.plant, run["site"], rows), rows


def check(scn="S2_extreme_storm", strategy="predictive", days=14, port=48410):
    return asyncio.run(_check(scn, strategy, days, port))


async def _serve(port, out_dir, scn, record, days, host):
    _quiet()
    out_csv = f"{out_dir}/eae_run_{scn}.csv" if record else None
    server = ModelServer(f"opc.tcp://{host}:{port}/tailingsguard/model", build(scn, record=record, days=days), out_dir, out_csv)
    server.ready = {scn: build(scn) for scn in DEMOS}   # a demo needs the days before its start: done once, here
    idx = await server.start()
    print(f"pond model and planner ready: opc.tcp://{host}:{port}/tailingsguard/model   (security None, anonymous)")
    print(f"namespace {NS} = index {idx}. Waiting for EAE, which starts the run (Model.Start_...).", flush=True)
    last = 0
    try:
        while True:
            await asyncio.sleep(2)
            if server.steps // 12 != last and server.model.plant.log:
                last, l = server.steps // 12, server.model.plant.log[-1]
                print(f"{server.name}  step {server.steps:5d}/{server.n_steps}  day {l[0]:6.2f}  level {l[1]:.2f} m  "
                      f"pumps {l[14]}  flow {l[5]:.2f} m3/s  data mismatches {server.model.data_mismatch}  unread {server.unread}", flush=True)
    finally:
        await server.stop()


def serve_forever(port=48410, out_dir="results", scn="S2_extreme_storm", record=None, days=None, host="127.0.0.1"):
    """The model server: one process that waits for EAE. Nothing has to be started or stopped between runs."""
    try:
        asyncio.run(_serve(port, out_dir, scn, record, days, host))
    except KeyboardInterrupt:
        print("stopped")


async def _standin(scn, record, url, speed, days, rehearse_port, out_csv=None):
    _quiet()
    run = build(scn, "predictive", record=record, days=days)
    p, site, server = run["p"], run["site"], None
    start = next((k for k, v in nodes.RUNS.items() if v == scn), None) if not (rehearse_port or record or days) else None
    if rehearse_port:                                   # model server in the same process (rehearsal)
        url = f"opc.tcp://127.0.0.1:{rehearse_port}/tailingsguard/model"
        server = ModelServer(url, run, out_csv=out_csv)
        await server.start()

    def on_scan(k, s, cmd, info):
        if k % 12 == 0:
            d = s["t"] / 86400
            print(f"day {d:6.2f}  level {site.h_last:.2f} m  Q_SP {cmd['q_set']:.2f}  pumps "
                  f"{''.join('1' if r else '0' for r in cmd['run'])}  valve {100 * cmd['makeup']:.0f} %  "
                  f"{info['mode']:<13s} inspect {['GREEN', 'YELLOW', 'ORANGE', 'RED'][max(info['band'], 0)]:<6s} "
                  f"{','.join(a for a in info['alarms'] if a not in ('PP_AMBER',))}", flush=True)
    try:
        await EAEStandIn(p, run["data"], site, url, start).run(speed=speed, on_scan=on_scan)
    finally:
        if server:
            await server.stop()


def standin(scn="S2_extreme_storm", record=None, url="opc.tcp://127.0.0.1:48410/tailingsguard/model", speed=None,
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
    r, rows, plant, site = run_full(scn, "predictive", days=(DEMOS[scn][1] if scn in DEMOS else 0) + n * 300 / 86400, overrides=over, weather_csv=record)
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
