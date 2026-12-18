"""Generates the EAE port kit files in eae/ from the verified sources:

  eae/params.csv              every parameter (CAT parameter values), unit/comment, who sets it
  eae/INTERFACES.md           events, inputs, parameters and outputs of every function block (from eae/fb/*.st)
  eae/opcua_nodes.csv         the OPC UA address space of the Python model and which EAE pin each node goes to
  eae/data/<scenario>.csv     the data list (one row per 5-min scan)
  eae/data/DataReplay_<scenario>.st   the data list as a DataReplay function block (array initialisation)
  eae/test_vectors/<FB>.csv   per-scan inputs and outputs of each block in the S2 reference run
  eae/test_vectors/T_PHASE/   the same for a life-stage run (operation -> closure, every new block active)
  eae/test_vectors/C1_chinchorro_2024/   the same for the Chinchorro replay (closure; real rain, forecast as issued)
  eae/test_vectors/Z1_.., B1_../        Sino-Metals (operation) and Brumadinho (care & maintenance), first 14 days

The .st files in eae/fb/ are written by hand and are the source of truth; the self-test runs them.
"""
import csv
import re
from pathlib import Path

from . import datalist, st_runtime
from .params import P
from .scenarios import make, SCENARIOS

ROOT = Path(__file__).resolve().parent.parent
EAE = ROOT / "eae"

# who sets each parameter on a real site
EOR_PREFIXES = ("min_free", "min_beach", "max_dd", "ru_", "h_hh", "h_alarm", "h_op", "insp_", "w_", "band_",
                "eq_pga", "beach_design", "dd_", "cp_high", "dry_margin", "mol_", "closure_", "beach_target",
                "beach_band", "turb_", "seep_ratio", "seep_warn", "trend_")
ROUTINE_PREFIXES = ("wk_", "manual_", "heavy_rain")
SITE_PREFIXES = ("A0", "A1", "crest", "catch", "runoff", "beach0", "beach_k", "n_pumps", "n_duty", "pump_", "static",
                 "friction", "shutoff", "p_trip", "tank_", "makeup_", "cp_cap", "cp_return", "h_min", "kp", "tau_",
                 "k_inf", "eq_kpa", "slurry", "seep", "evap", "pan_k", "demand", "spill_", "dec_", "sump_", "treat_",
                 "permit", "beach_rate", "beach_dep", "beach_survey", "decant_")


def _param_comments():
    text = (ROOT / "tsf" / "params.py").read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r"^\s{4}(\w+):\s*\w+\s*=\s*[^#\n]+#\s*(.+)$", text, flags=re.M):
        out[m.group(1)] = m.group(2).strip()
    return out


def write_params(path):
    p = P()
    notes = _param_comments()
    rows = []
    for name in p.__dataclass_fields__:
        v = getattr(p, name)
        who = ("routine assumption (offline comparison only; validate against an OMS manual)"
               if name.startswith(ROUTINE_PREFIXES) else
               "engineer of record" if name.startswith(EOR_PREFIXES) else
               "site design / equipment data" if name.startswith(SITE_PREFIXES) else "control design")
        rows.append([name.upper(), repr(v), notes.get(name, ""), who])
    for name, note in (("pp_ref", "kPa, wall piezometer reference pressure = 9.81 x KP x H_MAX"),
                       ("pp_ref_found", "kPa, foundation reference = 9.81 x KP_FOUND x H_MAX"),
                       ("h_max", "m, level limit = min(crest - min_free, (beach0 - min_beach) / beach_k)")):
        rows.append([name.upper(), repr(getattr(p, name)), note, "derived"])
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["parameter", "value", "unit / meaning", "set by"])
        w.writerows(rows)


def write_interfaces(path):
    lines = ["# EAE function block interfaces",
             "",
             "Generated from `eae/fb/*.st` by `python run_demo.py --port-kit`. In EAE, create each block as a "
             "**Basic Function Block**: add the events and variables below in the interface editor, then one "
             "algorithm per `ALGORITHM` section in the `.st` file, and an ECC that runs that algorithm on its event "
             "and fires the output event. `VAR_INPUT (* PARAMETERS *)` are inputs with constant values (CAT "
             "parameters, values in `eae/params.csv`). `VAR` are internal variables; `VAR_TEMP` are temporaries.",
             ""]
    for f in sorted((EAE / "fb").glob("*.st")):
        d = st_runtime.FBDef(f)
        head = re.search(r"\(\*(.*?)\*\)", f.read_text(encoding="utf-8"), flags=re.S).group(1)
        desc = " ".join(head.split())
        algs = list(d.algorithms)
        events = []
        for a in algs:
            events.append({"INIT": "INIT -> INITO", "REQ": "REQ -> CNF", "STATUS": "STATUS -> STATUSO"}.get(a, a))
        if "INIT" not in algs:
            events.insert(0, "INIT -> INITO (no algorithm)")
        lines += [f"## {d.name}", "", desc, "", f"Events: {', '.join(events)}", "",
                  "| kind | name | type | initial / parameter value |", "|---|---|---|---|"]
        for name, kind, typ, init, bounds in d.vars:
            t = f"ARRAY[{bounds[0]}..{bounds[1]}] OF {typ}" if bounds else typ
            label = {"PARAM": "parameter", "VAR_INPUT": "input", "VAR_OUTPUT": "output", "VAR": "internal",
                     "VAR_TEMP": "temp"}[kind]
            lines.append(f"| {label} | {name} | {t} | {init or ''} |")
        lines.append("")
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def write_nodes(path):
    from .nodes import IN, OUT, REC, FAULT, INFO, OUT2, IN2, RUNS
    from .eae_wiring import SITE
    # where TSF_Site uses each node, read from the wiring itself
    inst = dict(SITE["instances"])
    use = {}
    for name, wires in SITE["wires"].items():
        for pin, src in wires.items():
            use.setdefault(src, []).append(f"{inst[name]} {name}.{pin}")
    pins = {n.replace("_", ".", 1): ", ".join(u) for n, u in use.items() if n.startswith(("Out_", "Rec_"))}
    for out, src in SITE["outputs"].items():
        if out.startswith("In_"):
            pins[out.replace("_", ".", 1)] = f"{inst[src.split('.')[0]]} {src}" if "." in src else src
    pins["Out.Level"] += " (true pond level: device blocks only, the control logic uses L1 and L2)"
    pins.update({"Out.TreatFlow": "HMI display", "Rec.Emergency": "HMI display",
                 "Rec.P90": "HMI display (p90 peak level of the plan, m)"})
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["node id (ns = index of urn:tailingsguard:tsf)", "type", "EAE direction", "EAE pin / use"])
        for folder, spec, direction in (("Out", OUT, "OPCUA_READ #1"), ("Rec", REC, "OPCUA_READ #1"),
                                        ("Out", OUT2, "OPCUA_READ #2"), ("In", IN, "OPCUA_WRITE #1"),
                                        ("In", IN2, "OPCUA_WRITE #2"), ("Fault", FAULT, "OPCUA_WRITE (HMI buttons)"),
                                        ("Info", INFO, "OPCUA_READ (diagnostics)")):
            for name, vt in spec:
                key = f"{folder}.{name}"
                w.writerow([f"ns=2;s=Model.{key}", vt, direction, pins.get(key, "presenter / diagnostics")])
        for label, scn in RUNS.items():
            w.writerow([f"ns=2;s=Model.Start_{label}", "Method", "OPCUA_CALL (object ns=2;s=Model)",
                        f"call once when EAE starts: the model goes to the first step of {scn}"])


def write_datalist(scn, out_dir, record=None):
    cfg, p, wx, model, site = make(scn, "predictive", weather_csv=record)
    days = getattr(wx, "days", 14)
    rows = datalist.build(wx, int(days * 86400 / p.dt), p.dt)
    name = scn if not record else Path(record).stem
    out_dir.mkdir(parents=True, exist_ok=True)
    datalist.write_csv(rows, out_dir / f"{name}.csv", p.dt)
    n = len(rows)
    lines = [f"FUNCTION_BLOCK DataReplay",
             f"(* Data list for {name}: {n} scans of {p.dt:g} s. Generated by run_demo.py --port-kit.",
             "   REQ outputs the next row (exogenous inputs for one scan) and advances; DONE at the end.",
             "   Send RAIN, EVAP, DEMAND, SLURRY, PHASE, STEP_NO to the other blocks with SYMLINKMULTIVARSRC (names TSF.Rain,",
             "   TSF.Evap, TSF.Demand, TSF.Slurry, TSF.Phase, TSF.Step) and receive them with SYMLINKMULTIVARDST.",
             "   This single block is over EAE's 64 KB instance limit: in EAE use the split DataReplay_x of --eae-project.",
             "   PHASE: 0 operation, 1 care & maintenance, 2 closure, 3 post-closure (LifecycleManager.PHASE_REQ).",
             "   Events: INIT -> ALGORITHM INIT -> INITO;  REQ -> ALGORITHM REQ -> CNF;  RESET -> ALGORITHM RESET -> RESETO *)",
             "VAR_OUTPUT", "    STEP_NO : DINT;", "    RAIN : LREAL;", "    EVAP : LREAL;", "    DEMAND : LREAL;",
             "    SLURRY : LREAL;", "    PHASE : INT;", "    DONE : BOOL;", "END_VAR",
             "VAR", f"    rain_l : ARRAY[0..{n - 1}] OF LREAL;", f"    evap_l : ARRAY[0..{n - 1}] OF LREAL;",
             f"    demand_l : ARRAY[0..{n - 1}] OF LREAL;", f"    slurry_l : ARRAY[0..{n - 1}] OF LREAL;",
             f"    phase_l : ARRAY[0..{n - 1}] OF INT;",
             "    k : DINT := 0;", "END_VAR", "", "ALGORITHM INIT"]
    for i, r in enumerate(rows):
        if r["rain_mm_h"] != 0.0:
            lines.append(f"rain_l[{i}] := {r['rain_mm_h']!r};")
        lines.append(f"evap_l[{i}] := {r['evap_mm_d']!r};")
        lines.append(f"demand_l[{i}] := {r['demand']!r};")
        lines.append(f"slurry_l[{i}] := {r['slurry']!r};")
        if r.get("phase", 0) != 0:
            lines.append(f"phase_l[{i}] := {int(r['phase'])};")
    lines += ["k := 0;", "END_ALGORITHM", "", "ALGORITHM REQ",
              f"IF k < {n} THEN", "    STEP_NO := k;", "    RAIN := rain_l[k];", "    EVAP := evap_l[k];",
              "    DEMAND := demand_l[k];", "    SLURRY := slurry_l[k];", "    PHASE := phase_l[k];", "    k := k + 1;",
              "END_IF;",
              f"DONE := k >= {n};", "END_ALGORITHM", "", "ALGORITHM RESET", "k := 0;", "DONE := FALSE;",
              "END_ALGORITHM", "", "END_FUNCTION_BLOCK", ""]
    st_path = out_dir / f"DataReplay_{name}.st"
    st_path.write_text("\n".join(lines), encoding="utf-8")
    return rows, st_path


def check_datareplay(rows, st_path):
    """Runs the generated DataReplay through the ST runtime and checks it reproduces the data list exactly."""
    blk = st_runtime.STBlock(st_runtime.FBDef(st_path), P())
    for r in rows:
        blk.run()
        if (blk.RAIN, blk.EVAP, blk.DEMAND, blk.SLURRY, blk.PHASE) != (r["rain_mm_h"], r["evap_mm_d"], r["demand"],
                                                                      r["slurry"], r.get("phase", 0)):
            return False
    blk.run()
    return blk.DONE


class _Recorder:
    """Wraps the ST factory and records every block's inputs and outputs on every call."""

    def __init__(self):
        self.calls = {}

    def factory(self, name, p, **kw):
        blk = st_runtime.factory(name, p, **kw)
        d = blk._d
        ins = [v[0] for v in d.vars if v[1] == "VAR_INPUT"]
        outs = [v[0] for v in d.vars if v[1] == "VAR_OUTPUT"]
        log = self.calls.setdefault(name, [])
        orig_run, orig_status = blk.run, getattr(blk, "status", None)

        def run():
            before = [blk.__dict__[x] for x in ins]
            orig_run()
            log.append(["REQ", id(blk)] + before + [blk.__dict__[x] for x in outs])

        def status():
            before = [blk.__dict__[x] for x in ins]
            orig_status()
            log.append(["STATUS", id(blk)] + before + [blk.__dict__[x] for x in outs])
        blk.__dict__["run"] = run
        blk.__dict__["status"] = status
        self.calls.setdefault(name + "#cols", [ins, outs])
        return blk


def write_test_vectors(out_dir, scn="S2_extreme_storm", days=None):
    from .scenarios import run_full
    rec = _Recorder()
    run_full(scn, "predictive", fb_factory=rec.factory, days=days)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, log in rec.calls.items():
        if name.endswith("#cols"):
            continue
        ins, outs = rec.calls[name + "#cols"]
        ids = {}
        with open(out_dir / f"{name}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["call", "event", "instance"] + [f"in.{x}" for x in ins] + [f"out.{x}" for x in outs])
            for i, row in enumerate(log):
                inst = ids.setdefault(row[1], len(ids) + 1)
                w.writerow([i, row[0], inst] + [repr(v) if isinstance(v, float) else v for v in row[2:]])


def build(scenarios=("S2_extreme_storm", "A1_atacama_2015", "A2_atacama_2015_design", "T_PHASE", "R_CL",
                     "Z1_sino_metals_2025", "B1_brumadinho_2018", "C1_chinchorro_2024"), records=()):
    EAE.mkdir(exist_ok=True)
    write_params(EAE / "params.csv")
    write_interfaces(EAE / "INTERFACES.md")
    write_nodes(EAE / "opcua_nodes.csv")
    ok = True
    for scn in scenarios:
        rows, st_path = write_datalist(scn, EAE / "data")
        ok &= check_datareplay(rows, st_path)
    for rec in records:
        rows, st_path = write_datalist("S2_extreme_storm", EAE / "data", record=rec)
        ok &= check_datareplay(rows, st_path)
    write_test_vectors(EAE / "test_vectors")
    write_test_vectors(EAE / "test_vectors" / "T_PHASE", "T_PHASE")
    write_test_vectors(EAE / "test_vectors" / "C1_chinchorro_2024", "C1_chinchorro_2024")
    # the two long replays: first 14 days only (each FB in that stage; the full run is checked with --compare-eae)
    write_test_vectors(EAE / "test_vectors" / "Z1_sino_metals_2025", "Z1_sino_metals_2025", days=14)
    write_test_vectors(EAE / "test_vectors" / "B1_brumadinho_2018", "B1_brumadinho_2018", days=14)
    return ok
