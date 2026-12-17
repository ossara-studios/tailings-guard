"""OPC UA address space of the Python model (no asyncua needed to read it).
Folders under the object Model: In (EAE writes), Out (instruments), Rec (optimizer), Fault (presenter buttons),
Info (diagnostics). Types are OPC UA built-in type names.

EAE runs the pumps, valves and spigots (device blocks in TSF_Site), so In carries what they did (flows and running
feedback), not commands. Out.Level is the true pond level at the pumps and the decant, for those blocks only: the
control logic uses the transmitters L1 and L2. Out.Flt... says what is broken on a device in the coming step.

EAE's OPCUA_READ / OPCUA_WRITE take at most 32 nodes each, so the nodes come in groups:
  read 1  : OUT (17) + REC (6)           water instruments and the optimizer recommendation
  read 2  : OUT2 (21)                    life-stage instruments, broken devices, crew repairs
  write 1 : IN (18)                      data list row, reclaim pumps and make-up water, EAE status
  write 2 : IN2 (19)                     life stage, spigots / decant / sump / treatment, EAE status
"""
N_PUMPS = 3
D, B = "Double", "Boolean"

# (node, type, key in Plant.sensors)
_OUT = [("SimTime", D, "t"), ("Level", D, "LEVEL_TRUE"), ("L1", D, "L1"), ("L2", D, "L2"), ("PP1", D, "PP1"),
        ("PP2", D, "PP2"), ("PP3", D, "PP3"), ("PGA", D, "PGA"), ("TankFrac", D, "tank_frac"), ("CPFrac", D, "cp_frac"),
        ("FltPumpTrip", D, "FLT_TRIP"), ("FltValveClosed", B, "FLT_VALVE"), ("L1_OK", B, "L1_OK"), ("L2_OK", B, "L2_OK"),
        ("PP1_OK", B, "PP1_OK"), ("PP2_OK", B, "PP2_OK"), ("PP3_OK", B, "PP3_OK")]
_OUT2 = [("SeepFlow", D, "SEEP_FLOW"), ("Turb", D, "TURB"), ("SumpFrac", D, "SUMP_FRAC"), ("DecFlow", D, "DEC_FLOW"),
         ("BeachSurvey", D, "BEACH_SURVEY"), ("TreatFlow", D, "TREAT_FLOW"), ("TreatedToday", D, "TREATED_TODAY"),
         ("SpillFlow", D, "SPILL_FLOW"), ("FltDecant", D, "FLT_DECANT")] + \
        [(f"FltSpig{i}", B, f"FLT_SPIG{i}") for i in (1, 2, 3, 4)] + [(f"FltSump{i}", B, f"FLT_SUMP{i}") for i in (1, 2)] + \
        [("RepSpigot", B, "REP_spigot_block"),         # the site crew (model side) has just repaired this fault:
         ("RepSump", B, "REP_sump_pump_fail"),         # one-scan pulse to the block's RESET
         ("RepDecant", B, "REP_decant_block"), ("RepPiping", B, "REP_piping"), ("RepPressure", B, "REP_pp_creep"),
         ("RepSpillway", B, "REP_spillway_block")]
OUT, OUT_KEY = [x[:2] for x in _OUT], {x[0]: x[2] for x in _OUT}
OUT2, OUT2_KEY = [x[:2] for x in _OUT2], {x[0]: x[2] for x in _OUT2}
REC = [("T", D), ("Q", D), ("Emergency", B), ("Infeasible", B), ("P90", D), ("FcRain72", D)]
IN = [("Step", D), ("Rain", D), ("Evap", D), ("Demand", D), ("Slurry", D), ("Run1", B), ("Run2", B), ("Run3", B),
      ("QPump", D), ("PDisch", D), ("QMakeup", D), ("QSet", D), ("EAELevel", D), ("EAECap", D), ("Mode", D),
      ("AlarmWord", D), ("InspScore", D), ("InspBand", D)]
IN2 = [("Phase", D), ("Spig1", B), ("Spig2", B), ("Spig3", B), ("Spig4", B), ("DecPos", D), ("QDec", D),
       ("SumpRun1", B), ("SumpRun2", B), ("QSump", D), ("QTreat", D), ("EAEPhase", D), ("EAEHsp", D), ("EAEMol", D),
       ("EAEQff", D), ("EAEOptOn", B), ("AlarmWord2", D), ("StatusWord", D), ("EventCount", D)]
# data list label -> scenario. The method Model.Start_<label> starts that run from its first step.
RUNS = {"S2": "S2_extreme_storm", "T_PHASE": "T_PHASE", "Z1": "Z1_sino_metals_2025", "B1": "B1_brumadinho_2018",
        "C1": "C1_chinchorro_2024"}
RUNS.update({f"{label}_DEMO": f"{label}_demo" for label in list(RUNS)})   # the short live demos, scenarios.DEMOS
FAULT = [("PumpTrip", "Boolean"), ("L1Freeze", "Boolean"), ("LevelsLost", "Boolean"), ("ValveClosed", "Boolean"),
         ("Earthquake", "Boolean"), ("KillOptimizer", "Boolean"), ("SpigotBlock", "Boolean"),
         ("SumpPumpFail", "Boolean"), ("DecantBlock", "Boolean"), ("Piping", "Boolean"), ("PressureCreep", "Boolean"),
         ("SpillwayDebris", "Boolean"), ("CrewRepair", "Boolean")]
INFO = [("Scenario", "String"), ("Steps", "Double"), ("DataMismatch", "Double")]
