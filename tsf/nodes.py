"""OPC UA address space of the Python model (no asyncua needed to read it).
Folders under the object Model: In (EAE writes), Out (instruments), Rec (optimizer), Fault (presenter buttons),
Info (diagnostics). Types are OPC UA built-in type names."""
N_PUMPS = 3

OUT = [("SimTime", "Double"), ("L1", "Double"), ("L2", "Double"), ("PP1", "Double"), ("PP2", "Double"),
       ("PP3", "Double"), ("Qpump", "Double"), ("P_disch", "Double"), ("PGA", "Double"), ("TankFrac", "Double"),
       ("CPFrac", "Double"), ("L1_OK", "Boolean"), ("L2_OK", "Boolean"), ("PP1_OK", "Boolean"),
       ("PP2_OK", "Boolean"), ("PP3_OK", "Boolean")] + \
      [(f"Run{i + 1}", "Boolean") for i in range(N_PUMPS)] + [(f"Avail{i + 1}", "Boolean") for i in range(N_PUMPS)]
OUT_KEY = dict(SimTime="t", L1="L1", L2="L2", PP1="PP1", PP2="PP2", PP3="PP3", Qpump="Qpump", P_disch="P_disch",
               PGA="PGA", TankFrac="tank_frac", CPFrac="cp_frac", L1_OK="L1_OK", L2_OK="L2_OK", PP1_OK="PP1_OK",
               PP2_OK="PP2_OK", PP3_OK="PP3_OK",
               **{f"Run{i + 1}": f"RUN{i + 1}" for i in range(N_PUMPS)},
               **{f"Avail{i + 1}": f"AVAIL{i + 1}" for i in range(N_PUMPS)})
REC = [("T", "Double"), ("Q", "Double"), ("Emergency", "Boolean"), ("Infeasible", "Boolean"), ("P90", "Double"),
       ("FcRain72", "Double")]
IN = [("Step", "Double"), ("Rain", "Double"), ("Evap", "Double"), ("Demand", "Double"), ("Slurry", "Double")] + \
     [(f"Run{i + 1}", "Boolean") for i in range(N_PUMPS)] + [(f"Speed{i + 1}", "Double") for i in range(N_PUMPS)] + \
     [("Makeup", "Double"), ("QSet", "Double"), ("EAELevel", "Double"), ("EAECap", "Double"),
      ("Mode", "Double"), ("AlarmWord", "Double"), ("InspScore", "Double"), ("InspBand", "Double")]
FAULT = [("PumpTrip", "Boolean"), ("L1Freeze", "Boolean"), ("LevelsLost", "Boolean"), ("ValveClosed", "Boolean"),
         ("Earthquake", "Boolean"), ("KillOptimizer", "Boolean")]
INFO = [("Scenario", "String"), ("Steps", "Double"), ("DataMismatch", "Double")]
