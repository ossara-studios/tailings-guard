"""OPC UA address space of the Python model (no asyncua needed to read it).
Folders under the object Model: In (EAE writes), Out (instruments), Rec (optimizer), Fault (presenter buttons),
Info (diagnostics). Types are OPC UA built-in type names.

EAE's OPCUA_READ / OPCUA_WRITE take at most 32 nodes each, so the nodes come in groups:
  read 1  : OUT (22) + REC (6)           water control instruments and the optimizer recommendation
  read 2  : OUT2 (19)                    life-stage equipment instruments (spigots, decant, seepage, treatment)
  write 1 : IN (22)                      data list row, reclaim pump and valve commands, EAE status
  write 2 : IN2 (17)                     life stage, spigot / decant / sump / treatment commands, EAE status
"""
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
OUT2 = [("SeepFlow", "Double"), ("Turb", "Double"), ("SumpFrac", "Double"), ("DecFlow", "Double"),
        ("DecPos", "Double"), ("BeachSurvey", "Double"), ("TreatFlow", "Double"), ("TreatedToday", "Double"),
        ("SpillFlow", "Double"), ("SumpRun1", "Boolean"), ("SumpRun2", "Boolean"), ("SumpAvail1", "Boolean"),
        ("SumpAvail2", "Boolean"), ("SpigFB1", "Boolean"), ("SpigFB2", "Boolean"), ("SpigFB3", "Boolean"),
        ("SpigFB4", "Boolean"), ("Phase", "Double"), ("SlurryOn", "Boolean"),
        # the site crew (model side) has just repaired this fault: one-scan pulse to the block's RESET
        ("RepSpigot", "Boolean"), ("RepSump", "Boolean"), ("RepDecant", "Boolean"), ("RepPiping", "Boolean"),
        ("RepPressure", "Boolean"), ("RepSpillway", "Boolean")]
OUT2_KEY = dict(SeepFlow="SEEP_FLOW", Turb="TURB", SumpFrac="SUMP_FRAC", DecFlow="DEC_FLOW", DecPos="DEC_POS",
                BeachSurvey="BEACH_SURVEY", TreatFlow="TREAT_FLOW", TreatedToday="TREATED_TODAY",
                SpillFlow="SPILL_FLOW", SumpRun1="SUMP_RUN1", SumpRun2="SUMP_RUN2", SumpAvail1="SUMP_AVAIL1",
                SumpAvail2="SUMP_AVAIL2", SpigFB1="SPIG_FB1", SpigFB2="SPIG_FB2", SpigFB3="SPIG_FB3",
                SpigFB4="SPIG_FB4", Phase="PHASE_NOW", SlurryOn="SLURRY_ON", RepSpigot="REP_spigot_block",
                RepSump="REP_sump_pump_fail", RepDecant="REP_decant_block", RepPiping="REP_piping",
                RepPressure="REP_pp_creep", RepSpillway="REP_spillway_block")
IN2 = [("Phase", "Double"), ("Spig1", "Boolean"), ("Spig2", "Boolean"), ("Spig3", "Boolean"), ("Spig4", "Boolean"),
       ("DecPos", "Double"), ("SumpRun1", "Boolean"), ("SumpRun2", "Boolean"), ("TreatPos", "Double"),
       ("EAEPhase", "Double"), ("EAEHsp", "Double"), ("EAEMol", "Double"), ("EAEQff", "Double"),
       ("EAEOptOn", "Boolean"), ("AlarmWord2", "Double"), ("StatusWord", "Double"), ("EventCount", "Double")]
FAULT = [("PumpTrip", "Boolean"), ("L1Freeze", "Boolean"), ("LevelsLost", "Boolean"), ("ValveClosed", "Boolean"),
         ("Earthquake", "Boolean"), ("KillOptimizer", "Boolean"), ("SpigotBlock", "Boolean"),
         ("SumpPumpFail", "Boolean"), ("DecantBlock", "Boolean"), ("Piping", "Boolean"), ("PressureCreep", "Boolean"),
         ("SpillwayDebris", "Boolean"), ("CrewRepair", "Boolean")]
INFO = [("Scenario", "String"), ("Steps", "Double"), ("DataMismatch", "Double")]
