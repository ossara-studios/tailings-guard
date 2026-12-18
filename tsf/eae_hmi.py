"""The operator screens as a native EAE HMI: the CAT TSF_Hmi (block, symbols) and the canvases that show it.

  Overview  pond level, wall pressure, flows, planner advice, subsystem status, active alarms
  Approval  approve or reject extra pumping, confirm a stage change, inspection done
  Pumps     reclaim pumps, plant water, spigots, decant, sump, reset of the pressure trip

`install_hmi(solution, app_instance_id)` writes the files and lists them in the projects of a closed solution. Run it
again after a change: it replaces its own files only. The application must hold a block named HMI of type TSF_Hmi
(namespace Main) with CatInstId="<app_instance_id>" in the .syslay, run INIT once and REQ once per scan after TSF_Site.
The screens hold no control logic: what they show is listed in INPUTS, and what they send in BUTTONS.
The layout is in this file, the code behind the screens in eae/hmi_src/*.cs, the button block in HmiButtons.st.
"""
import hashlib
import re
from pathlib import Path

from . import eae_project
from .eae_fbs import ALARM_BITS, ALARM2_BITS
from .params import P

SRC = eae_project.EAE / "hmi_src"
CAT, INSTANCE, NS = "TSF_Hmi", "HMI", eae_project.NAMESPACE
eae_project.DONE.setdefault("CMD", "CMDO")

# (input of the CAT, type, where it comes from: SITE = block TSF_Site, DATA = data list, OUT / REC = node of the model)
L, B = "LREAL", "BOOL"
INPUTS = [
    ("SimTime", L, "OUT.SimTime"), ("Done", B, "DATA.DONE"), ("Phase", L, "SITE.In_EAEPhase"),
    ("PhaseAsked", L, "SITE.In_Phase"), ("DisplayMode", L, "SITE.In_Mode"), ("StatusWord", L, "SITE.In_StatusWord"),
    ("Alarms1", L, "SITE.In_AlarmWord"), ("Alarms2", L, "SITE.In_AlarmWord2"),
    ("Level", L, "SITE.In_EAELevel"), ("Mol", L, "SITE.In_EAEMol"), ("Margin", L, "SITE.Hmi_MARGIN"),
    ("HighHigh", B, "SITE.Hmi_HH"), ("LevelLost", B, "SITE.Hmi_LEVEL_LOST"),
    ("Ru", L, "SITE.Hmi_RU"), ("Amber", B, "SITE.Hmi_AMBER"), ("Red", B, "SITE.Hmi_RED"),
    ("Rain", L, "SITE.In_Rain"), ("Demand", L, "SITE.In_Demand"), ("QPump", L, "SITE.In_QPump"),
    ("QSet", L, "SITE.In_QSet"), ("Beach", L, "SITE.Hmi_BEACH"),
    ("RecQ", L, "REC.Q"), ("RecP90", L, "REC.P90"), ("RecRain72", L, "REC.FcRain72"),
    ("Pending", B, "SITE.Hmi_PENDING"), ("PromptActive", B, "SITE.Hmi_PROMPT_ACTIVE"), ("PromptT", L, "SITE.Hmi_PROMPT_T"),
    ("Approvals", "INT", "SITE.Hmi_APPROVALS"),             # for the button block only: it makes Approved of it
    ("StagePending", B, "SITE.Hmi_STAGE_PENDING"),
    ("InspScore", L, "SITE.In_InspScore"), ("InspBand", L, "SITE.In_InspBand"), ("InspDue", B, "SITE.Hmi_INSP_DUE"),
    ("InspDueT", L, "SITE.Hmi_INSP_DUE_T"), ("InspOverdue", B, "SITE.Hmi_INSP_OVERDUE"),
    ("Run1", B, "SITE.In_Run1"), ("Run2", B, "SITE.In_Run2"), ("Run3", B, "SITE.In_Run3"),
    ("Avail1", B, "SITE.Hmi_AVAIL1"), ("Avail2", B, "SITE.Hmi_AVAIL2"), ("Avail3", B, "SITE.Hmi_AVAIL3"),
    ("PumpFault", B, "SITE.Hmi_PUMP_FAULT"), ("Overpressure", B, "SITE.Hmi_OVERPRESSURE"),
    ("PDisch", L, "SITE.In_PDisch"), ("TankFrac", L, "OUT.TankFrac"), ("CPFrac", L, "OUT.CPFrac"),
    ("QMakeup", L, "SITE.In_QMakeup"), ("MakeupPos", L, "SITE.Hmi_MAKEUP_POS"),
    ("Spig1", B, "SITE.In_Spig1"), ("Spig2", B, "SITE.In_Spig2"), ("Spig3", B, "SITE.In_Spig3"), ("Spig4", B, "SITE.In_Spig4"),
    ("DecPos", L, "SITE.In_DecPos"), ("QDec", L, "SITE.In_QDec"), ("QTreat", L, "SITE.In_QTreat"),
    ("SumpRun1", B, "SITE.In_SumpRun1"), ("SumpRun2", B, "SITE.In_SumpRun2"), ("QSump", L, "SITE.In_QSump")]

# (output of the CAT, input of TSF_Site). Each is TRUE for exactly one scan per press.
BUTTONS = [(n, "Hmi_" + n) for n in ("APPROVE", "REJECT", "CONFIRM_STAGE", "INSPECTION_DONE", "RESET_PUMPS")]
PRESS = ["B_APPROVE", "B_REJECT", "B_STAGE", "B_INSPECTED", "B_RESET"]        # service outputs, the order of FireEvent_CMD

# What goes to the screens: every number as REAL, and the yes/no values packed into two words, 13 bits each, to keep
# an update small: there is one per scan, about 20 a second.
SHOWN = [(n, t) for n, t, _ in INPUTS if t in (L, B)] + [("Approved", B)]
NUMBERS = [n for n, t, _ in INPUTS if t == L]
FLAGS = {n: (f"Flags{i // 13 + 1}", i % 13) for i, n in enumerate(n for n, t in SHOWN if t == B)}
WORDS_OUT = sorted({w for w, _ in FLAGS.values()})

MODES = ["LEVEL CONTROL", "PREDICTIVE", "FALLBACK", "SAFE"]
# plain words for every alarm bit: (severity 1 watch / 2 act / 3 urgent, text)
WORDS = dict(
    LEVEL_DISAGREE=(1, "Level transmitters disagree"), L1_FAULT=(1, "Level transmitter 1 failed"),
    L2_FAULT=(1, "Level transmitter 2 failed"), LEVEL_LOST=(3, "Pond level signal lost"),
    PP_LOST=(1, "Wall pressure sensors lost"), FORECAST_CAPACITY=(2, "Forecast storm is more than the pond can take"),
    OPTIMIZER_STALE=(1, "Planner is not answering"), LEVEL_HH=(3, "Pond level very high"),
    APPROVAL_PENDING=(2, "Extra pumping waits for your approval"), APPROVAL_REJECTED=(1, "Extra pumping was rejected"),
    CP_HIGH=(2, "Contingency pond is filling up"), DRAWDOWN_LIMIT=(1, "Pond is falling at its safe limit"),
    PP_AMBER=(2, "Dam wall pressure amber"), PP_RED=(3, "Dam wall pressure red"), DRY_RUN=(2, "Reclaim pump running dry"),
    REC_INVALID=(1, "Planner advice not valid, not used"), REC_LOW=(1, "Planner advice below plant need"),
    PHASE_PENDING=(2, "Stage change waits for your confirmation"), ABOVE_MOL=(1, "Pond above its maximum operating level"),
    SPIGOT_BLOCKED=(2, "Tailings spigot blocked"), BEACH_LOW=(2, "Beach too short"), DECANT_BLOCKED=(2, "Decant blocked"),
    SUMP_PUMP_FAULT=(2, "Toe sump pump failed"), SUMP_HIGH=(1, "Toe sump high"), SUMP_OVERFLOW=(3, "Toe sump overflowing"),
    SEEPAGE_ANOMALY=(2, "Seepage above expected"), TURBIDITY_HIGH=(2, "Seepage water cloudy"),
    PIPING_WARNING=(3, "Piping warning: erosion in the dam"), TREND_WARNING=(1, "Wall pressure slowly rising"),
    PERMIT_REACHED=(1, "Daily discharge permit reached"), SPILLWAY_BLOCKED=(2, "Spillway blocked"),
    OVERPRESSURE_TRIP=(2, "Reclaim pumps tripped on high pressure"), PUMP_FAULT=(2, "Reclaim pump failed"),
    INSPECTION_OVERDUE=(2, "Inspection overdue"), EARTHQUAKE=(3, "Earthquake felt: inspect the dam"),
    INSPECT_ORANGE=(2, "Inspection needed soon (orange)"), INSPECT_RED=(3, "Inspection needed now (red)"))


# ---------------------------------------------------------------------------------------------- the block (IEC 61499)
def _h(*names):
    """A stable id, as the Studio gives the pins of a service interface: hex without leading zeros."""
    # the salt is the product's first name: kept, so a reinstall keeps the IDs of earlier installs
    return hashlib.sha256("/".join(("ossara-hmi",) + names).encode()).hexdigest()[:16].upper().lstrip("0")


def _version():
    return ['  <Identification Standard="61499-2" />', '  <VersionInfo Organization="TailingsGuard" Version="1.0" Author="generated" '
            'Date="01/01/2026" Remarks="Generated by tsf/eae_hmi.py" />', "  <InterfaceList>"]


class Service:
    """TSF_Hmi_HMI: the service interface block that connects the controller with the symbols."""
    name = CAT + "_HMI"
    data = [(n, "REAL") for n in NUMBERS + WORDS_OUT]

    def xml(self):
        ev = lambda n, w: [f'      <Event ID="{_h(n)}" Name="{n}">'] + [f'        <With Var="{v}" />' for v in w] + ["      </Event>"]
        var = lambda n, t, c="": f'      <VarDeclaration ID="{_h(n)}" Name="{n}" Type="{t}"{c} />'
        out = [eae_project.HEAD + f'<FBType GUID="{eae_project.guid(self.name)}" Name="{self.name}" '
               f'Comment="Service Interface Function Block Type" Namespace="{NS}">',
               '  <Attribute Name="Configuration.FB.IDCounter" Value="0" />'] + _version() + ["    <EventInputs>"]
        out += ev("INIT", ["QI"]) + ev("UPD", [n for n, _ in self.data]) + ["    </EventInputs>", "    <EventOutputs>"]
        out += ev("INITO", ["QO", "STATUS"]) + ev("CMD", PRESS) + ["    </EventOutputs>", "    <InputVars>", var("QI", "BOOL")]
        out += [var(n, t) for n, t in self.data] + ["    </InputVars>", "    <OutputVars>"]
        out += [var("QO", "BOOL", ' Comment="Event Output Qualifier"'), var("STATUS", "STRING", ' Comment="Service Status"')]
        out += [var(n, "BOOL") for n in PRESS] + ["    </OutputVars>", "  </InterfaceList>"]
        return "\n".join(out + ['  <Service RightInterface="" LeftInterface="">', '    <ServiceSequence Name="" />',
                                "  </Service>", "</FBType>", ""])


def _values():
    """HmiValues: LREAL -> REAL, and BOOLs -> words (both exact for the alarm words and flags, which stay below 2^24)."""
    algo = [f"{n}_R := LREAL_TO_REAL({n});" for n in NUMBERS]
    for w in WORDS_OUT:
        algo.append("sum := 0.0;")
        algo += [f"IF {n} THEN\n    sum := sum + {2 ** bit}.0;\nEND_IF;" for n, (word, bit) in FLAGS.items() if word == w]
        algo.append(f"{w}_R := LREAL_TO_REAL(sum);")
    return eae_project.BasicType("HmiValues", "\n".join(
        ["FUNCTION_BLOCK HmiValues", "(* The values for the HMI as REAL, the yes/no ones packed as bits. Events: REQ -> CNF *)", "VAR_INPUT"]
        + [f"    {n} : {t};" for n, t in SHOWN] + ["END_VAR", "VAR_OUTPUT"] + [f"    {n}_R : REAL;" for n in NUMBERS + WORDS_OUT]
        + ["END_VAR", "VAR", "    sum : LREAL;", "END_VAR", "", "ALGORITHM REQ"] + algo
        + ["END_ALGORITHM", "END_FUNCTION_BLOCK", ""]))


class Cat:
    """TSF_Hmi: the service interface and the button block. INITO and CNF come from the button block, so a closed HMI
    never holds up the controller."""
    name = CAT
    inputs, outputs = [n for n, _, _ in INPUTS], [n for n, _ in BUTTONS]

    def type_of(self, pin):
        return next((t for n, t, _ in INPUTS if n == pin), "BOOL")

    def xml(self):
        out = [eae_project.HEAD + f'<FBType GUID="{eae_project.guid(CAT)}" Name="{CAT}" Format="2.0" '
               f'Comment="Operator screens of the tailings pond" Namespace="{NS}">',
               '  <Attribute Name="HMI.Alias" Value="" />', '  <Attribute Name="Configuration.FB.IDCounter" Value="3" />']
        out += _version() + eae_project._events(["INIT", "REQ"], {"INIT": [], "REQ": self.inputs}, {"INIT": [], "REQ": self.outputs})
        out += ["    <InputVars>"] + [f'      <VarDeclaration Name="{n}" Type="{t}" />' for n, t, _ in INPUTS]
        out += ["    </InputVars>", "    <OutputVars>"] + [f'      <VarDeclaration Name="{n}" Type="BOOL" />' for n in self.outputs]
        out += ["    </OutputVars>", "  </InterfaceList>", "  <FBNetwork>",
                f'    <FB ID="1" Name="IThis" Type="{CAT}_HMI" x="4200" y="400" Namespace="{NS}">',
                f'      <Parameter Name="${_h("QI")}" Value="TRUE" />', "    </FB>",
                f'    <FB ID="2" Name="BUTTONS" Type="HmiButtons" x="1900" y="400" Namespace="{NS}" />',
                f'    <FB ID="3" Name="VALUES" Type="HmiValues" x="1900" y="1400" Namespace="{NS}" />']
        pins = lambda kind, x, evs, names: [
            f'    <{kind} Name="{n}" x="{x}" y="{200 + 60 * i}" Type="{"Event" if n in evs else "Data"}" />' for i, n in enumerate(evs + names)]
        out += pins("Input", 200, ["INIT", "REQ"], self.inputs) + pins("Output", 7200, ["INITO", "CNF"], self.outputs)
        conn = lambda a, b: f'      <Connection Source="${a}" Destination="${b}" />'
        hmi = lambda n: "1." + _h(n)
        out += ["    <EventConnections>", conn("INIT", hmi("INIT")), conn("INIT", "INITO"), conn("REQ", "2.REQ"),
                conn("2.CNF", "3.REQ"), conn("3.CNF", hmi("UPD")), conn("2.CNF", "CNF"), conn(hmi("CMD"), "2.CMD"), "    </EventConnections>",
                "    <DataConnections>"]
        out += [conn("2.APPROVED" if n == "Approved" else n, "3." + n) for n, _ in SHOWN]
        out += [conn("3." + n + "_R", hmi(n)) for n, _ in Service.data] + [conn(hmi(n), "2." + n) for n in PRESS]
        out += [conn("Pending", "2.PENDING"), conn("StagePending", "2.STAGE_PENDING"), conn("PromptActive", "2.PROMPT_ACTIVE"),
                conn("Approvals", "2.APPROVALS")]
        out += [conn("2." + n, n) for n in self.outputs]
        return "\n".join(out + ["    </DataConnections>", "  </FBNetwork>", "</FBType>", ""])


def block_types():
    """{name: block}, dependencies first. Each has .xml(), as the types of eae_project have."""
    return {"HmiButtons": eae_project.BasicType(SRC / "HmiButtons.st"), "HmiValues": _values(), CAT + "_HMI": Service(), CAT: Cat()}


# ---------------------------------------------------------------------------------------------- the screens (layout)
W, H = 1280, 860                                          # size of a screen; the start canvas leaves 1280 x 900
INK, DIM, CARD, EDGE = (38, 38, 38), (95, 95, 90), (252, 252, 250), (185, 185, 178)
BACK, HEADER, GREY, EMPTY, WATER = (229, 230, 225), (212, 213, 208), (220, 220, 216), (238, 238, 234), (167, 182, 198)

TRANSPARENT = 'new NxtControl.Drawing.Color("Transparent")'
_rgb = lambda c: "new NxtControl.Drawing.Color(" + ", ".join(f"((byte)({v}))" for v in c) + ")"
_rect = lambda x, y, w, h: "new NxtControl.Drawing.RectF(" + ", ".join(f"((float)({v}D))" for v in (x, y, w, h)) + ")"
_point = lambda x, y: f"new NxtControl.Drawing.PointF({x}D, {y}D)"
_pen = lambda c, w=1, dash="Solid": f"new NxtControl.Drawing.Pen({_rgb(c)}, {w}F, NxtControl.Drawing.DashStyle.{dash})"
_str = lambda s: '"' + "".join(c if 31 < ord(c) < 127 and c not in '"\\' else f"\\u{ord(c):04X}" for c in s) + '"'
_font = lambda size, bold: f'new NxtControl.Drawing.Font("Arial", {size}F, System.Drawing.FontStyle.{"Bold" if bold else "Regular"})'


class Screen:
    def __init__(self, name, title):
        self.name, self.items, self.buttons, self.n = name, [], [], 0
        self.rect(0, 0, W, H, BACK, BACK)
        self.rect(0, 0, W, 44, HEADER, HEADER)
        self.text(16, 6, 190, 32, "TailingsGuard", 13, bold=True)
        self.text(210, 6, 400, 32, title, 13)
        self.text(640, 6, 380, 32, "Stage: ---", 11, bold=True, name="stage")
        self.text(1040, 6, 224, 32, "Day ---", 12, align="Right", name="clock")

    def _add(self, kind, name, props):
        self.n += 1
        self.items.append((name or f"{kind[0].lower()}{kind[1:]}{self.n}", kind, props))

    def rect(self, x, y, w, h, fill, edge, name=None, kind="Rectangle", radius=None):
        self._add(kind, name, [("Bounds", _rect(x, y, w, h)), ("Brush", f"new NxtControl.Drawing.Brush({_rgb(fill)})"),
                               ("Pen", _pen(edge))] + ([("Radius", f"{radius}D")] if radius else []))

    def card(self, x, y, w, h, title, name=None):
        self.rect(x, y, w, h, CARD, EDGE, kind="RoundedRectangle", radius=5)
        self.text(x + 14, y + 8, w - 28, 24, title, 11, bold=True, name=name)

    def text(self, x, y, w, h, text, size=10, bold=False, align="Left", color=INK, name=None, fill=None):
        self._add("Label", name, [
            ("BorderStyle", "System.Windows.Forms.BorderStyle.None"), ("Bounds", _rect(x, y, w, h)),
            ("Brush", f"new NxtControl.Drawing.Brush({_rgb(fill) if fill else TRANSPARENT})"), ("Font", _font(size, bold)),
            ("Pen", f"new NxtControl.Drawing.Pen({TRANSPARENT}, 1F, NxtControl.Drawing.DashStyle.Solid)"),
            ("Text", _str(text)), ("TextAlignment", f"NxtControl.Drawing.ContentAlignment.Middle{align}"),
            ("TextColor", _rgb(color))])

    def chip(self, x, y, w, name, h=28, size=10, align="Center"):
        self.text(x, y, w, h, "---", size, bold=True, align=align, name=name, fill=GREY)

    def value(self, x, y, label, name, w=190, size=16):
        self.text(x, y, w, 20, label, 9, color=DIM)
        self.text(x, y + 20, w, 30 + (size > 18) * 10, "---", size, bold=True, name=name)

    def limit(self, x1, y1, x2, y2):
        self._add("Line", None, [("EndPoint", _point(x2, y2)), ("Pen", _pen(INK, 2, "Dash")), ("StartPoint", _point(x1, y1))])

    def button(self, x, y, w, name, text):
        self.buttons.append((name, name[0].upper() + name[1:] + "Click"))
        self._add("DrawnButton", name, [
            ("Bounds", _rect(x, y, w, 44)), ("Brush", f"new NxtControl.Drawing.Brush({_rgb((205, 206, 200))})"),
            ("Font", _font(12, True)), ("Pen", _pen(INK)), ("Radius", "4D"), ("Text", _str(text)), ("TextColor", _rgb(INK)),
            ("Use3DEffect", "false"), ("Visible", "false")])

    def banner(self):
        """Last, so that it lies over the title when the values are old. Stage and time stay readable."""
        self.text(8, 3, 1030, 38, "■ NO DATA: waiting for the controller and the model", 12, bold=True, align="Center",
                  name="banner", fill=GREY)
        return self


M3S = "m³/s"
BARX, BARW, BARB, PXM = 44, 90, 520, 40                   # level bar: left, width, bottom, pixels per m
RUX, RUY, RUW, RUH, RUMAX = 440, 190, 360, 24, 1.2        # wall pressure bar
SCX, SCY, SCW, SCH = 32, 712, 500, 24                     # inspection score bar
TKX, TKW, TKB, TKH = 874, 90, 360, 220                    # process water tank
N_ROWS = 12


def overview():
    p, s = P(), Screen("sOverview", "Overview")
    y = lambda h: BARB - PXM * h
    s.card(12, 56, 396, 496, "Pond level")
    s.rect(BARX, y(p.crest), BARW, PXM * p.crest, EMPTY, EDGE)
    s.rect(BARX, BARB - 1, BARW, 1, WATER, WATER, name="levelFill")
    for h in range(0, int(p.crest) + 1, 2):
        s.text(BARX - 28, y(h) - 9, 24, 18, f"{h}", 8, align="Right", color=DIM)
    for v in (p.h_max, p.h_hh):
        s.limit(BARX - 2, y(v), BARX + BARW + 14, y(v))
    s.text(BARX + BARW + 18, y(p.h_max) - 18, 220, 18, f"{p.h_max:.1f} m  highest safe level", 9)
    s.text(BARX + BARW + 18, y(p.h_hh) - 2, 220, 18, f"{p.h_hh:.1f} m  alarm: very high level", 9)
    s.text(BARX + BARW + 18, y(p.crest) - 9, 220, 18, f"{p.crest:.0f} m  top of the dam", 9, color=DIM)
    s.text(170, 262, 180, 20, "Level now (m)", 9, color=DIM)
    s.text(170, 282, 200, 50, "---", 28, bold=True, name="levelValue")
    s.chip(170, 344, 224, "levelState")
    s.value(170, 394, "Max operating level (m)", "levelMol", 200, 14)
    s.value(170, 456, "Room left below it (m)", "levelMargin", 200, 14)
    s.card(420, 56, 416, 222, "Dam wall water pressure (ratio to reference)")
    s.text(440, 92, 160, 46, "---", 26, bold=True, name="ruValue")
    s.chip(610, 102, 206, "ruState")
    s.rect(RUX, RUY, RUW, RUH, EMPTY, EDGE)
    s.rect(RUX, RUY, 1, RUH, WATER, WATER, name="ruFill")
    for v, word, left in ((p.ru_amber, "amber", True), (p.ru_red, "red", False)):
        x = round(RUX + RUW * v / RUMAX, 1)
        s.limit(x, RUY - 8, x, RUY + RUH + 8)
        s.text(x - 90 if left else x, RUY + RUH + 8, 94 if left else 80, 20, f"{word} {v:.2f}", 9, align="Right" if left else "Left")
    s.card(420, 290, 416, 262, "Water now")
    for k, (label, name) in enumerate([("Rain (mm/h)", "rain"), (f"Pumping now ({M3S})", "pumping"),
                                       (f"Plant needs ({M3S})", "demand"), (f"Pumping target ({M3S})", "setpoint"),
                                       (f"Decant ({M3S})", "decant"), ("Beach length (m)", "beach")]):
        s.value(440 + 200 * (k % 2), 330 + 70 * (k // 2), label, name)
    s.card(848, 56, 420, 496, "Planner and control")
    s.text(868, 92, 180, 20, "All systems", 9, color=DIM)
    s.chip(868, 114, 180, "overall", 32, 12)
    s.text(1068, 92, 180, 20, "Control mode", 9, color=DIM)
    s.chip(1068, 114, 180, "modeWord", 32)
    s.value(868, 170, f"Planner advises pumping ({M3S})", "recFlow", 380, 24)
    s.value(868, 246, "Highest level it expects, 9 chances in 10 (m)", "recLevel", 380, 20)
    s.value(868, 318, "Rain it expects in the next 3 days (mm)", "recRain", 380, 20)
    s.chip(868, 400, 380, "planState", 36, 11)
    s.text(868, 450, 380, 22, "The controller checks every advice before it uses it.", 9, color=DIM)
    s.text(868, 472, 380, 22, "Without advice it keeps the level by itself.", 9, color=DIM)
    for k, t in enumerate(["Design basis", "Dam wall", "Seepage", "Beach", "Equipment", "Instruments"]):
        s.card(12 + 211 * k, 564, 201, 82, t)
        s.chip(26 + 211 * k, 602, 173, f"tile{k}")
    s.card(12, 658, 1256, 192, "Active alarms", name="alarmTitle")
    for i in range(N_ROWS):
        s.chip(26 + 412 * (i // 4), 692 + 38 * (i % 4), 404, f"alarm{i}", 30, 10, "Left")
    return s.banner()


def approval():
    p, s = P(), Screen("sApproval", "Approvals and inspections")
    s.card(12, 56, 1256, 320, "Pump more than the plant needs?")
    s.chip(32, 96, 330, "flowState", 34, 12)
    s.text(380, 96, 860, 34, "---", 11, name="flowText")
    for k, (label, name) in enumerate([(f"Planner asks for ({M3S})", "recFlow"), (f"Plant needs ({M3S})", "demand"),
                                       (f"Pumping now ({M3S})", "pumping"), ("Pond level now (m)", "level"),
                                       ("Highest level it expects (m)", "recLevel"), ("Rain, next 3 days (mm)", "recRain")]):
        s.value(32 + 205 * k, 150, label, name, 200, 20)
    s.text(32, 218, 600, 24, "", 10, color=DIM, name="asked")
    s.text(32, 244, 1200, 24, "Approve: the pumps follow the planner. Reject: the extra flow stays off, and the planner "
           f"asks again after {p.approve_hold_s / 3600:.0f} hours if it is still needed.", 10)
    s.button(32, 296, 220, "approveButton", "Approve")
    s.button(272, 296, 220, "rejectButton", "Reject")
    s.card(12, 388, 1256, 190, "Change of life stage")
    s.chip(32, 428, 330, "stageState", 34, 12)
    s.value(32, 484, "Stage now", "stageNow", 330)
    s.value(400, 484, "Asked for", "stageNext", 330)
    s.button(820, 490, 260, "confirmButton", "Confirm stage")
    s.card(12, 590, 1256, 220, "Inspection of the dam")
    s.value(SCX, 626, "Inspection score (0 to 100)", "scoreValue", 190, 20)
    s.chip(240, 648, 150, "bandChip")
    s.rect(SCX, SCY, SCW, SCH, EMPTY, EDGE)
    s.rect(SCX, SCY, 1, SCH, WATER, WATER, name="scoreFill")
    for v, word in ((p.band_yellow, "yellow"), (p.band_orange, "orange"), (p.band_red, "red")):
        x = SCX + SCW * v / 100
        s.limit(x, SCY - 6, x, SCY + SCH + 6)
        s.text(x - 50, SCY + SCH + 8, 100, 20, f"{word} {v:.0f}", 9, align="Center")
    s.value(580, 626, "Next inspection due in", "dueIn", 220, 18)
    s.chip(580, 700, 200, "dueState", 32)
    s.button(820, 656, 260, "inspectedButton", "Inspection done")
    s.text(16, 818, 1240, 30, "", 11, bold=True, name="note")
    return s.banner()


def pumps():
    p, s = P(), Screen("sPumps", "Pumps and valves")
    s.card(12, 56, 820, 380, "Reclaim pumps")
    s.chip(540, 66, 276, "stationState", 30)
    for i in (1, 2, 3):
        x = 150 + 250 * (i - 1)
        s.chip(x - 95, 120, 190, f"pumpWord{i}")
        s.rect(x - 32, 160, 64, 64, EMPTY, INK, name=f"pump{i}", kind="Ellipse")
        s.text(x - 60, 230, 120, 22, f"Pump {i}", 10, align="Center")
    s.value(40, 290, f"Pumping now ({M3S})", "flow", 180, 20)
    s.value(230, 290, f"Target ({M3S})", "setpoint", 160, 20)
    s.value(400, 290, "Pipe pressure (kPa)", "pressure", 170, 20)
    s.text(400, 350, 200, 20, f"trip at {p.p_trip_kpa:.0f} kPa", 9, color=DIM)
    s.button(590, 300, 220, "resetButton", "Reset trip")
    s.text(40, 388, 770, 36, "", 11, bold=True, name="note")
    s.card(844, 56, 424, 380, "Plant water")
    s.text(TKX - 10, 104, TKW + 20, 28, "---", 14, bold=True, align="Center", name="tankValue")
    s.rect(TKX, TKB - TKH, TKW, TKH, EMPTY, EDGE)
    s.rect(TKX, TKB - 1, TKW, 1, WATER, WATER, name="tankFill")
    s.text(TKX - 20, TKB + 8, TKW + 40, 24, "Process tank", 9, align="Center", color=DIM)
    s.value(1010, 100, f"Plant needs ({M3S})", "demand", 240)
    s.value(1010, 164, f"Make-up water ({M3S})", "makeupFlow", 240)
    s.value(1010, 228, "Make-up valve open (%)", "makeupPos", 240)
    s.value(1010, 292, "Contingency pond full (%)", "contingency", 240)
    s.chip(1010, 352, 190, "contingencyState")
    s.card(12, 448, 412, 380, "Tailings spigots")
    s.chip(230, 458, 180, "spigotState", 30)
    for i in (1, 2, 3, 4):
        s.text(40, 450 + 60 * i, 140, 30, f"Spigot {i}", 11)
        s.chip(200, 450 + 60 * i, 160, f"spigot{i}", 30)
    s.card(436, 448, 396, 380, "Decant and treatment")
    s.chip(638, 458, 180, "decantState", 30)
    s.value(460, 520, "Decant valve open (%)", "decantPos", 300, 20)
    s.value(460, 600, f"Decant flow ({M3S})", "decantFlow", 300, 20)
    s.value(460, 680, f"Treatment flow ({M3S})", "treatFlow", 300, 20)
    s.card(844, 448, 424, 380, "Toe sump")
    s.chip(1074, 458, 180, "sumpState", 30)
    for i in (1, 2):
        s.text(870, 460 + 60 * i, 160, 30, f"Sump pump {i}", 11)
        s.chip(1040, 460 + 60 * i, 160, f"sump{i}", 30)
    s.value(870, 660, "Pumped back (l/s)", "sumpFlow", 300, 20)
    return s.banner()


CANVASES = [("Overview", overview, "Overview.cs"), ("Approval", approval, "Approval.cs"), ("Pumps", pumps, "Pumps.cs")]


# ---------------------------------------------------------------------------------------------- the screens (files)
def _code(name):
    """The hand-written C# of a screen, with the numbers of params.py and of the layout put in."""
    p = P()
    bit1, bit2 = {n: i for i, n in enumerate(ALARM_BITS)}, {n: i for i, n in enumerate(ALARM2_BITS)}
    words = lambda bits: ",\n".join("\t\t" + _str(WORDS[n][1]) for n in bits)
    sev = lambda bits: ", ".join(str(WORDS[n][0]) for n in bits)
    sub = dict(MODES=", ".join(map(_str, MODES)), ALARMS1=words(ALARM_BITS), ALARMS2=words(ALARM2_BITS), SEV1=sev(ALARM_BITS),
               SEV2=sev(ALARM2_BITS), CREST=f"{p.crest:.1f}", PXM=f"{PXM}.0", BARX=BARX, BARW=BARW, BARB=f"{BARB}.0", RUX=RUX,
               RUY=RUY, RUW=f"{RUW}.0", RUH=RUH, RUMAX=RUMAX, SCX=SCX, SCY=SCY, SCW=f"{SCW}.0", SCH=SCH, TKX=TKX, TKW=TKW,
               TKB=f"{TKB}.0", TKH=f"{TKH}.0", ALARMROWS=", ".join(f"alarm{i}" for i in range(N_ROWS)),
               BIT_STALE=bit1["OPTIMIZER_STALE"], BIT_PENDING=bit1["APPROVAL_PENDING"], BIT_REJECTED=bit1["APPROVAL_REJECTED"],
               BIT_CP=bit1["CP_HIGH"], BIT_MOL=bit2["ABOVE_MOL"], BIT_SPIGOT=bit2["SPIGOT_BLOCKED"],
               BIT_DECANT=bit2["DECANT_BLOCKED"], BIT_SUMP=bit2["SUMP_PUMP_FAULT"])
    return re.sub(r"@(\w+)@", lambda m: str(sub[m.group(1)]), (SRC / name).read_text(encoding="utf-8").strip("\n"))


_tabs = lambda text, n: "\n".join("\t" * n + x if x else x for x in text.split("\n"))
CS_HEAD = "/*\n * Generated by tsf/eae_hmi.py: edit that file or eae/hmi_src, not this one.\n */\n"


def _symbol_cs(s, code):
    """The symbol: one update event, and a timer that notices when the updates stop."""
    clicks = "".join(f"\t\t\tthis.{n}.Click += new EventHandler({c});\n" for n, c in s.buttons)
    body = f"""{CS_HEAD}using System;
using NxtControl.GuiFramework;

namespace HMI.Main.Symbols.{CAT}
{{
	/// <summary>Screen {s.name[1:]}.</summary>
	public partial class {s.name} : NxtControl.GuiFramework.HMISymbol
	{{
		readonly TsfFresh fresh = new TsfFresh();
		readonly System.Windows.Forms.Timer ticker = new System.Windows.Forms.Timer();

		public {s.name}()
		{{
			//
			// The InitializeComponent() call is required for Windows Forms designer support.
			//
			InitializeComponent();
			this.UPD_Fired += new EventHandler<UPDEventArgs>(UpdFired);
{clicks}			ticker.Interval = 1000;
			ticker.Tick += new EventHandler(TickerTick);
			ticker.Start();
		}}

		static double N(double? v) {{ return v.HasValue ? v.Value : double.NaN; }}

		static bool B(bool? v) {{ return v.HasValue && v.Value; }}

		void UpdFired(object sender, UPDEventArgs e)
		{{
			fresh.Update(N(e.SimTime), B(e.Done));
			Show(e);
			ShowLive(fresh.Show(banner));
		}}

		void TickerTick(object sender, EventArgs e) {{ ShowLive(fresh.Show(banner)); }}

		protected override void Dispose(bool disposing)
		{{
			if (disposing) ticker.Dispose();
			base.Dispose(disposing);
		}}

{_tabs(code, 2)}
	}}
"""
    return body + ("\n" + _tabs(_code("TsfUi.cs"), 1) + "\n" if s.name == "sOverview" else "") + "}\n"


def _designer_cs(ns, cls, lines, fields):
    out = [CS_HEAD + "using System;", "using System.ComponentModel;", "using System.Collections;", "using NxtControl.GuiFramework;", "",
           f"namespace {ns}", "{", "\t/// <summary>", f"\t/// Summary description for {cls}.", "\t/// </summary>",
           f"\tpartial class {cls}", "\t{", "\t\t#region Component Designer generated code", "\t\t/// <summary>",
           "\t\t/// Required method for Designer support - do not modify", "\t\t/// the contents of this method with the code editor.",
           "\t\t/// </summary>", "\t\tprivate void InitializeComponent()", "\t\t{"]
    out += [f"\t\t\tthis.{n} = new {t}();" for n, t in fields] + ["\t\t\t" + x for x in lines] + ["\t\t}"]
    return "\n".join(out + [f"\t\tprivate {t} {n};" for n, t in fields] + ["\t\t#endregion", "\t}", "}", ""])


def _symbol_designer(s):
    lines, names = [], [n for n, _, _ in s.items]
    assert len(set(names)) == len(names), f"{s.name}: names used twice"
    for n, _, props in s.items:
        lines += ["// ", f"// {n}", "// "] + [f"this.{n}.{k} = {v};" for k, v in sorted(props + [("Name", f'"{n}"')])]
    lines += ["// ", f"// {s.name}", "// ", f'this.Name = "{s.name}";', "this.Shapes.AddRange(new System.ComponentModel.IComponent[] {"]
    lines += [f"this.{n}" + ("," if i < len(names) - 1 else "});") for i, n in enumerate(names)]
    lines.append(f"this.SymbolSize = new System.Drawing.Size({W}, {H});")
    return _designer_cs(f"HMI.Main.Symbols.{CAT}", s.name, lines, [(n, f"NxtControl.GuiFramework.{k}") for n, k, _ in s.items])


def _canvas_files(name, symbol, tag):
    var, typ = f"tsf{name}", f"HMI.Main.Symbols.{CAT}.{symbol}"
    lines = ["// ", f"// {var}", "// ", f"this.{var}.BeginInit();",
             f"this.{var}.DesignMatrix = new NxtControl.Drawing.Matrix2D(1D, 0D, 0D, 1D, 0D, 0D);", f'this.{var}.Name = "{var}";',
             f"this.{var}.SecurityToken = ((uint)(4294967295u));", f'this.{var}.TagName = "{tag}";', f"this.{var}.EndInit();",
             "// ", f"// {name}", "// ",
             f"this.Bounds = {_rect(0, 0, W, H)};", f"this.Brush = new NxtControl.Drawing.Brush({_rgb(BACK)});", f'this.Name = "{name}";',
             "this.Shapes.AddRange(new System.ComponentModel.IComponent[] {", f"this.{var}}});",
             f"this.Size = new System.Drawing.Size({W}, {H});"]
    return {f"{name}.cnv.cs": _canvas_cs(name), f"{name}.cnv.Designer.cs": _designer_cs("HMI.Main.Canvases", name, lines, [(var, typ)]),
            f"{name}.cnv.resx": _resx([(f"{var}.Name", None, var)] + _canvas_meta(name))}


def _canvas_cs(name, base="HMICanvas"):
    return f"""{CS_HEAD}using System;
using System.Drawing;

using NxtControl.GuiFramework;

namespace HMI.Main.Canvases
{{
	/// <summary>Canvas {name}.</summary>
	public partial class {name} : NxtControl.GuiFramework.{base}
	{{
		public {name}()
		{{
			//
			// The InitializeComponent() call is required for Windows Forms designer support.
			//
			InitializeComponent();
		}}
	}}
}}
"""


def _canvas_meta(name):
    core, ones = "mscorlib, Version=4.0.0.0, Culture=neutral, PublicKeyToken=b77a5c561934e089", ",".join("1" * 16)
    return [("$this.Name", None, name), ("$this.ShowGrid", f"System.Boolean, {core}", "True"),
            ("$this.SnapToGrid", f"System.Boolean, {core}", "True"), ("$this.GridSize", SIZE_TYPE, "8, 8"),
            ("$this.LayerActive", f"System.Int32, {core}", "0"), ("$this.LayerVisible", None, ones), ("$this.LayerSelectable", None, ones)]


SIZE_TYPE = "System.Drawing.Size, System.Drawing, Version=4.0.0.0, Culture=neutral, PublicKeyToken=b03f5f7f11d50a3a"


def _resx(meta):
    win = "System.Windows.Forms, Version=4.0.0.0, Culture=neutral, PublicKeyToken=b77a5c561934e089"
    out = ['<?xml version="1.0" encoding="utf-8"?>', "<root>"]
    for n, v in (("resmimetype", "text/microsoft-resx"), ("version", "2.0"), ("reader", f"System.Resources.ResXResourceReader, {win}"),
                 ("writer", f"System.Resources.ResXResourceWriter, {win}")):
        out += [f'  <resheader name="{n}">', f"    <value>{v}</value>", "  </resheader>"]
    for n, t, v in meta:
        out += [f'  <metadata name="{n}" ' + (f'type="{t}">' if t else 'xml:space="preserve">'), f"    <value>{v}</value>", "  </metadata>"]
    return "\n".join(out + ["</root>", ""])


def _event_cs(symbols):
    """Access to the service interface, as the Studio generates it. UPD and CMD are event 0 of their direction."""
    at = [n for n, _ in Service.data]
    get = []
    for n in at:
        get.append(f"""    public double? {n}
    {{ get {{
      if (accessorService == null)
        return null;
      float var = 0;
      bool ret = accessorService.GetFloatValue(channelId, cookie, eventIndex, true, {at.index(n)}, ref var);
      if (!ret) return null;
      return var;
    }}  }}

""")
    for n, (word, bit) in FLAGS.items():
        get.append(f"""    public bool? {n}
    {{ get {{
      double? word = {word};
      if (!word.HasValue) return null;
      return (((long)word.Value >> {bit}) & 1L) == 1L;
    }}  }}

""")
    args = ", ".join(f"bool {n}" for n in PRESS)
    out = [f"""{CS_HEAD}using System;
using NxtControl.GuiFramework;
using NxtControl.Services;

#region Definitions;
#region {CAT}_HMI;

namespace HMI.Main.Symbols.{CAT}
{{

  public class UPDEventArgs : System.EventArgs
  {{
    IHMIAccessorService accessorService;
    int channelId;
    int cookie;
    int eventIndex;

    public UPDEventArgs(int channelId, int cookie, int eventIndex)
    {{
      this.accessorService = (IHMIAccessorService)ServiceProvider.GetService(typeof(IHMIAccessorService));
      this.channelId = channelId;
      this.cookie = cookie;
      this.eventIndex = eventIndex;
    }}

{"".join(get)}  }}

}}
"""]
    for s in symbols:
        out.append(f"""
namespace HMI.Main.Symbols.{CAT}
{{
  partial class {s.name}
  {{

    private event EventHandler<HMI.Main.Symbols.{CAT}.UPDEventArgs> UPD_Fired;

    protected override void OnEndInit()
    {{
      if (UPD_Fired != null)
        AttachEventInput(0);

    }}

    protected override void FireEventCallback(int channelId, int cookie, int eventIndex)
    {{
      switch(eventIndex)
      {{
        default:
          break;
        case 0:
          if (UPD_Fired != null)
          {{
            try
            {{
              UPD_Fired(this, new HMI.Main.Symbols.{CAT}.UPDEventArgs(channelId, cookie, eventIndex));
            }}
            catch (System.Exception e)
            {{
              NxtControl.Services.LoggingService.ErrorFormatted(@"In Event Callback for event:'{{0}}' Type:'{{1}}' CAT:'{{2}}' came exception:{{3}}
stack Trace:
{{4}}","UPD_Fired", this.GetType().Name, this.CATName, e.Message, e.StackTrace);
            }}
          }}
        break;

      }}
    }}
    public bool FireEvent_CMD({args})
    {{
      return ((IHMIAccessorOutput)this).FireEvent(0, new object[] {{{", ".join(PRESS)}}});
    }}

  }}
}}
""")
    return "".join(out) + "\n#endregion;\n\n#endregion Definitions;\n"


DEF_CS = "using System;\nusing NxtControl.GuiFramework;\nusing NxtControl.Services;\n\n\n#region Definitions;\n\n#endregion Definitions;\n"
XSI = 'xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'
XML = '<?xml version="1.0" encoding="utf-8"?>\n'
PLUGINS = [  # plugin, type, file, content
    ("OfflineParametrizationEditor", "CAT_OFFLINE", f"{CAT}_CAT.offline.xml",
     f'<OfflineParameterModel {XSI} IsDefaultEventSelectionDialogsHidden="0" />'),
    ("OPCUAConfigurator", "CAT_OPCUA", f"{CAT}_CAT.opcua.xml", f"<OPCUAComplexObject {XSI} />"),
    ("OPCUAConfigurator", "CAT_OPCUA", f"{CAT}_HMI.opcua.xml", f"<OPCUAObject {XSI} />")]


def _mapping(code):
    """The data of the service interface that a symbol takes (the Studio's list beside the symbol editor)."""
    used, sends = Service.data, "FireEvent_CMD" in code      # always the whole event: with only the values the
    # symbol uses, the HMI runtime stops with an IndexOutOfRangeException at the first update
    out = [XML + "<Mapping>", "  <EventInputs>", f'    <Event Name="UPD">{";".join(n for n, _ in used)}</Event>', "  </EventInputs>"]
    out += ["  <EventOutputs>", f'    <Event Name="CMD">{";".join(PRESS)}</Event>', "  </EventOutputs>"] if sends else ["  <EventOutputs />"]
    out += ["  <Inputs>"] + [f'    <Input Name="{n}" Type="{t}" />' for n, t in used] + ["  </Inputs>"]
    out += ["  <Outputs>"] + [f'    <Output Name="{n}" Type="BOOL" />' for n in PRESS] + ["  </Outputs>"] if sends else ["  <Outputs />"]
    return "\n".join(out + ["</Mapping>"])


def _cfg(symbols):
    out = [XML + f'<CAT {XSI} Name="{CAT}" CATFile="{CAT}\\{CAT}.fbt" SymbolDefFile="..\\HMI\\{CAT}\\{CAT}.def.cs" '
           f'SymbolEventFile="..\\HMI\\{CAT}\\{CAT}.event.cs" DesignFile="..\\HMI\\{CAT}\\{CAT}.Design.resx" '
           'xmlns="http://www.nxtcontrol.com/IEC61499.xsd">',
           f'  <HMIInterface Name="IThis" FileName="{CAT}\\{CAT}_HMI.fbt" UsedInCAT="true" Usage="Private">']
    for s in symbols:
        f = f"..\\HMI\\{CAT}\\{CAT}_{s.name}.cnv"
        out += [f'    <Symbol Name="{s.name}" FileName="{f}.cs">'] + [
            f"      <DependentFiles>{f}.{x}</DependentFiles>" for x in ("Designer.cs", "resx", "xml")] + ["    </Symbol>"]
    out.append("  </HMIInterface>")
    out += [f'  <Plugin Name="Plugin={plug};IEC61499Type={kind};$ItemType$=Content" Project="IEC61499" Value="{CAT}\\{f}" />'
            for plug, kind, f, _ in PLUGINS]
    return "\n".join(out + ['  <HWConfiguration xsi:nil="true" />', "</CAT>"])


def files(app_instance_id):
    """{path in the solution: text} of everything this module owns."""
    iec, hmi, out, symbols = "IEC61499", "HMI", {}, []
    for n, t in block_types().items():
        out[f"{iec}/{n}.fbt" if n in ("HmiButtons", "HmiValues") else f"{iec}/{CAT}/{n}.fbt"] = t.xml()
    out.update({f"{iec}/{CAT}/{f}": XML + text for _, _, f, text in PLUGINS})
    for name, make, code_file in CANVASES:
        s, code, size = make(), _code(code_file), [("$this.Size", SIZE_TYPE, f"{W}, {H}")]
        symbols.append(s)
        base = f"{hmi}/{CAT}/{CAT}_{s.name}.cnv"
        out.update({base + ".cs": _symbol_cs(s, code), base + ".Designer.cs": _symbol_designer(s), base + ".xml": _mapping(code),
                    base + ".resx": _resx(size)})
        out.update({f"{hmi}/{f}": t for f, t in _canvas_files(name, s.name, app_instance_id).items()})
    out.update({f"{iec}/{CAT}/{CAT}.cfg": _cfg(symbols), f"{hmi}/{CAT}/{CAT}.def.cs": DEF_CS,
                f"{hmi}/{CAT}/{CAT}.event.cs": _event_cs(symbols), f"{hmi}/{CAT}/{CAT}.Design.resx": _resx([])})
    return out


# ---------------------------------------------------------------------------------------------- into the solution
def _start_canvas():
    """The frame around the screens: one tab per canvas, sign-in, connection lamp. 80 px, then a work area of 1280 x 900."""
    side = lambda kind, *names: "((%s)(%s))" % (kind, " | ".join(f"{kind}.{n}" for n in names))
    anchor = lambda *names: side("NxtControl.Drawing.AnchorStyles", *names)
    clear = f"new NxtControl.Drawing.Pen({TRANSPARENT}, 1F, NxtControl.Drawing.DashStyle.Solid)"
    theme, plain = ("LookAndFeel", '"Theme"'), ("Font", 'new NxtControl.Drawing.Font("Microsoft Sans Serif", 8.25F, System.Drawing.FontStyle.Regular)')
    shape = [  # name, control, anchor, bounds, more; the panel of tabs finds the work area by reference
        ("header", "Rectangle", ("Left", "Right"), (0, 0, 1280, 80), [("Brush", 'new NxtControl.Drawing.Brush("CanvasTopologyHeaderBrush")'), ("Pen", clear)]),
        ("title", "Label", ("Left",), (14, 10, 250, 60),
         [("BorderStyle", "System.Windows.Forms.BorderStyle.None"), ("Brush", f"new NxtControl.Drawing.Brush({TRANSPARENT})"),
          ("Font", _font(14, True)), ("Pen", clear), ("Text", '"TailingsGuard"'),
          ("TextAlignment", "NxtControl.Drawing.ContentAlignment.MiddleLeft"), ("TextColor", 'new NxtControl.Drawing.Color("CanvasTopologyButtonColor")')]),
        ("tabs", "CanvasTopologyPanel", ("Left", "Right"), (280, 20, 760, 40),
         [("BtnHeight", "30"), ("BtnWidth", "140"), theme, ("Orientation", "System.Windows.Forms.Orientation.Horizontal"),
          ("TopologyType", "NxtControl.GuiFramework.CanvasTopologyType.Sibling"), ("WorkArea", "this.workArea")]),
        ("user", "CurrentUser", ("Right",), (1040, 20, 140, 40),
         [("BorderStyle", "System.Windows.Forms.BorderStyle.None"), ("Brush", "new NxtControl.Drawing.Brush(true)"), plain, theme, ("Pen", clear),
          ("TextAlignment", "NxtControl.Drawing.ContentAlignment.MiddleRight"), ("TextColor", 'new NxtControl.Drawing.Color("LabelTextColor")')]),
        ("connection", "RuntimeConnection", ("Right",), (1185, 20, 40, 40),
         [("ConnectedColor", 'new NxtControl.Drawing.Color("RuntimeConnectionConnected")'), plain, ("Pen", clear)]),
        ("login", "Login", ("Right",), (1230, 20, 40, 40),
         [("Brush", 'new NxtControl.Drawing.Brush("CanvasTopologyButtonBrush")'), plain, theme,
          ("Pen", 'new NxtControl.Drawing.Pen("CanvasTopologyButtonPen")'), ("SizeMode", "System.Windows.Forms.PictureBoxSizeMode.CenterImage"),
          ("TextColor", 'new NxtControl.Drawing.Color("CanvasTopologyButtonColor")'), ("Use3DEffect", "false")])]
    lines = ["// ", "// workArea", "// "] + [f"this.workArea.{k} = {v};" for k, v in (
        ("Anchor", side("System.Windows.Forms.AnchorStyles", "Top", "Bottom", "Left", "Right")), ("AutoScroll", "true"),
        ("AutoSizeMode", "System.Windows.Forms.AutoSizeMode.GrowAndShrink"), ("BackColor", "System.Drawing.Color.FromArgb(%d, %d, %d)" % BACK),
        ("Dock", "System.Windows.Forms.DockStyle.None"), ("Location", "new System.Drawing.Point(0, 80)"), ("Name", '"workArea"'),
        ("Size", "new System.Drawing.Size(1280, 900)"))]
    for n, kind, sides, bounds, more in shape:
        one = [f"this.{n}.{k} = {v};" for k, v in [("Anchor", anchor(*sides)), ("Bounds", _rect(*bounds))] + more + [("Name", f'"{n}"')]]
        init = kind == "CanvasTopologyPanel"
        lines += ["// ", f"// {n}", "// "] + [f"this.{n}.BeginInit();"] * init + one + [f"this.{n}.EndInit();"] * init
    names = [x[0] for x in shape] + ["workArea"]
    lines += ["// ", "// StartCanvas", "// ", f"this.Bounds = {_rect(0, 0, 1280, 980)};", 'this.Name = "StartCanvas";',
              "this.Shapes.AddRange(new System.ComponentModel.IComponent[] {"]
    lines += [f"this.{n}" + ("," if n != names[-1] else "});") for n in names] + ["this.Size = new System.Drawing.Size(1280, 980);"]
    fields = [("workArea", "NxtControl.GuiFramework.WorkAreaControl")] + [(n, f"NxtControl.GuiFramework.{k}") for n, k, *_ in shape]
    cs = _canvas_cs("StartCanvas", "StartCanvas")
    return {"StartCanvas.cnv.cs": cs, "StartCanvas.cnv.Designer.cs": _designer_cs("HMI.Main.Canvases", "StartCanvas", lines, fields),
            "StartCanvas.cnv.resx": _resx([(f"{n}.Name", None, n) for n in names] + _canvas_meta("StartCanvas"))}


def _items(paths):
    """Project items of our files: (project, tag, file, child elements)."""
    iec, hmi = [], []
    cat = lambda kind, *more: [("IEC61499Type", kind), *more]
    iec += [("Compile", f"{n}.fbt", cat("Basic")) for n in ("HmiButtons", "HmiValues")]
    iec.append(("None", f"{CAT}\\{CAT}.cfg", [("DependentUpon", f"{CAT}.fbt"), ("IEC61499Type", "CAT")]))
    iec.append(("Compile", f"{CAT}\\{CAT}.fbt", cat("CAT")))
    iec.append(("Compile", f"{CAT}\\{CAT}_HMI.fbt", cat("CAT", ("DependentUpon", f"{CAT}\\{CAT}.fbt"), ("Usage", "Private"))))
    iec += [("Content", f"{CAT}\\{f}", [("DependentUpon", f"{CAT}.fbt"), ("Plugin", plug), ("IEC61499Type", kind)]) for plug, kind, f, _ in PLUGINS]
    for path in paths:
        if not path.startswith("HMI/"):
            continue
        f = path[4:].replace("/", "\\")
        main = [("DependentUpon", re.sub(r"\.cnv\..*", ".cnv.cs", f.split("\\")[-1]))]
        if f.endswith(".Design.resx"):
            hmi.append(("None", f, []))
        elif f.endswith(".cnv.Designer.cs"):
            hmi.append(("Compile", f, main))
        elif f.endswith(".cs"):
            canvas = "\\" not in f and not f.startswith("StartCanvas")
            hmi.append(("Compile", f, [("Canvas", "true")] if canvas else []))
        else:
            hmi.append(("EmbeddedResource", f, main))
    return {"IEC61499/IEC61499.dfbproj": iec, "HMI/HMI.csproj": hmi}


def _read(path):
    return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")


def _write(path, text):
    """As the Studio saves it: Windows line ends, and a byte order mark on the project files only."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\xef\xbb\xbf" * path.suffix.endswith("proj") + text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))


def _project(text, items):
    """Our items replaced: every earlier entry of the same files goes, one new group comes."""
    for _, f, _ in items:
        text = re.sub(rf'[ \t]*<(\w+) Include="{re.escape(f)}"\s*(?:/>|>(?:(?!</\1>).)*</\1>)\n?', "", text, flags=re.S)
    text = re.sub(r"[ \t]*<ItemGroup>\s*</ItemGroup>\n?", "", text)
    out = ["  <ItemGroup>"]
    for tag, f, kids in items:
        out += [f'    <{tag} Include="{f}">'] + [f"      <{k}>{v}</{k}>" for k, v in kids] + [f"    </{tag}>"] if kids else [f'    <{tag} Include="{f}" />']
    group, at = "\n".join(out + ["  </ItemGroup>\n"]), text.find("  <Import ")
    at = at if at >= 0 else text.rindex("</Project>")
    return text[:at] + group + text[at:]


def _resolutions(text):
    """The canvas resolution 1280x980 with our canvases first; other canvases already in it stay after them."""
    ours = "".join(f'\n        <Canvas Name="{n}" Title="" Tooltip="" Instance="HMI.Main.Canvases.{n}">\n          <Children />\n        </Canvas>'
                   for n, _, _ in CANVASES)
    m = re.search(r'(<CanvasResolution Name="1280x980".*?)(<Canvases\s*/>|<Canvases>(.*?)</Canvases>)(.*?</CanvasResolution>)', text, flags=re.S)
    if m:
        rest = m.group(3) or ""
        for n, _, _ in CANVASES:
            rest = re.sub(rf'\s*<Canvas Name="{n}"[^>]*>\s*<Children />\s*</Canvas>', "", rest)
        return text[:m.start(2)] + f"<Canvases>{ours}{rest.rstrip()}\n      </Canvases>" + text[m.end(2):]
    block = ('  <CanvasResolution Name="1280x980" StartCanvasClass="HMI.Main.Canvases.StartCanvas" Width="1280" Height="980" '
             'WorkAreaWidth="1280" WorkAreaHeight="900" Template="Default" Logger="true" Login="true" NavigationControl="2" '
             'CurrentUser="true" LanguageButton="true" RuntimeConnection="true" NavigationBar="true" NewVersionDeployed="true" '
             'WarningText="" SiblingButtonCount="5" ChildButtonCount="5" IsCanvasTopologyPanel="true" ResizeBehaviour="None" '
             f'CanvasButtonHeight="30">\n    <Topology Name="Default">\n      <Canvases>{ours}\n      </Canvases>\n    </Topology>\n'
             '  </CanvasResolution>\n')
    at = text.find("  <CanvasResolution ")
    at = at if at >= 0 else text.rindex("</CanvasesResolutionList>")
    return text[:at] + block + text[at:]


def install_hmi(solution, app_instance_id):
    """Writes the HMI into a closed solution; returns the files written. Safe to run again.

    app_instance_id is the CatInstId (16 hex digits) of the block HMI in the application's .syslay: the canvases find
    their data by it."""
    root = Path(solution)
    if not (root / "HMI" / "HMI.csproj").exists() or not (root / "IEC61499" / "IEC61499.dfbproj").exists():
        raise ValueError(f"{solution} is not an EAE solution folder with an HMI project")
    if not re.fullmatch(r"[0-9A-F]{1,16}", app_instance_id):
        raise ValueError("app_instance_id must be the CatInstId of the block: up to 16 upper-case hex digits")
    out = files(app_instance_id)
    start, have = _start_canvas(), root / "HMI" / "StartCanvas.cnv.cs"
    if not have.exists() or CS_HEAD.splitlines()[1] in _read(have):        # a start canvas made in the Studio stays
        out.update({f"HMI/{f}": t for f, t in start.items()})
    for f, text in out.items():
        _write(root / f, text)
    owned = list(out) + [f"HMI/{f}" for f in start if f"HMI/{f}" not in out]
    for proj, items in _items(owned).items():
        text = _project(_read(root / proj), items)
        if proj.endswith("csproj") and "<CanvasSize>" not in text:
            text = re.sub(r"([ \t]*)(<CanvasLookAndFeel>.*?</CanvasLookAndFeel>)",
                          r"\1\2\n\1<CanvasSize>1280,900,1280,980,Default,True,140,30</CanvasSize>", text, count=1)
        _write(root / proj, text)
    f = root / "HMI" / "CanvasesResolutionList.xml"
    _write(f, _resolutions(_read(f)))
    return [root / f for f in out] + [root / p for p in _items([])] + [f]
