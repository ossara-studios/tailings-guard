"""The EAE application network (BUILD_GUIDE Steps 1, 4 and 4b): OPC UA link, data list, TSF_Site and the scan loop.

`install(solution, label)` writes it into a solution made with EAE's "Full Solution" template, as application blocks
mapped to the Soft dPAC, so the loop does not have to be drawn by hand. The ready solution in EAE_Solution/ was made
this way (label "S2_DEMO"); it is for maintainers rebuilding that solution, not a step of the setup. `Network` is also
what --eae-check runs.
"""
import hashlib
import re
from pathlib import Path
from xml.sax.saxutils import quoteattr

from . import eae_project
from .nodes import OUT, REC, OUT2, IN, IN2

URL = "opc.tcp://127.0.0.1:48410/tailingsguard/model"
EAE_NS = 1                       # EAE's own index for urn:tailingsguard:tsf (first one added to CONNECT): nsdi=, not ns=, which is the server's
OLD = {"STEP_CALL", "OK_STEP_CALL", "RETRY_STEP_CALL", "PAUSE"}                                     # blocks of earlier installs
RETIRED = {"HighLevelInterlock"}                     # TailingsGuard block types an earlier install wrote; removed on install
LIB, STD, MAIN = "Standard.OPCUAClient", "IEC61499.Standard", eae_project.NAMESPACE
SITE = {"Z1": {"CATCH": "1500000.0"}, "B1": {"CATCH": "3000000.0"}, "C1": {"CATCH": "34000000.0"}}
T = {"Double": "LREAL", "Boolean": "BOOL"}
# EAE names a resized block <type>_<hash of its interface string>. These are the names the Studio (25.0) gave. If a node
# list in nodes.py changes, install() writes the plain name: open and save APP1 once and copy the new name from the .syslay.
HASH = {"CNTX:=1": "13434D741E95123C0", "CNTX:=0;CNTY:=0": "174AEF3D979959ADF",
        "LLLLLLLLLLLBBBBBBLLBBLL": "212D7971AB3CD1ABF",
        "LLLLLLLLLBBBBBBBBBBBB": "152D062476F06D17A",
        "LLLLLBBBLLLLLLLLLL": "151590FC88B307800",
        "LBBBBLLBBLLLLLLBLLL": "51AC3582FB7556EB"}


def _hash(generic):
    values = generic.partition("VALUE${CNTX}:")[2]
    return HASH.get("".join(t[0] for t in values.split(",")) if values else generic)


def _id(*names):
    # the salt is the product's first name: kept, so a reinstall keeps the IDs of earlier installs
    return hashlib.sha256("/".join(("ossara-app",) + names).encode()).hexdigest()[:16].upper().lstrip("0")


class Network:
    def __init__(self, label, auto_approve=False, url=URL, hmi=True):
        self.fb, self.ev, self.data = {}, [], []
        r1 = [("Out." + n, t) for n, t in OUT] + [("Rec." + n, t) for n, t in REC]
        r2 = [("Out." + n, t) for n, t in OUT2]
        w1, w2 = [("In." + n, t) for n, t in IN], [("In." + n, t) for n, t in IN2]
        site = eae_project.load_types()["TSF_Site"]
        add = self.add
        add("plcStart", "plcStart", "SE.App2Base")
        add("CONNECT", "OPCUA_CONNECT", LIB, {"QI": "TRUE", "ID": "'MODEL'", "URI": f"'{url}'"}, "CNTX:=1")
        for name, kind, vals in (("READ1", "READ", r1), ("READ2", "READ", r2), ("WRITE1", "WRITE", w1),
                                 ("WRITE2", "WRITE", w2)):
            add(name, "OPCUA_" + kind, LIB,
                {"QI": "TRUE", "CONNECTION_ID": "'MODEL'", "ATTRIB_ID": "13",
                 **{f"NODE_ID{i + 1}": f"'nsdi={EAE_NS};s=Model.{n}'" for i, (n, _) in enumerate(vals)}},
                f"CNTX:={len(vals)};VALUE${{CNTX}}:" + ",".join(T[t] for _, t in vals))
        # EAE's client needs about 46 ms per round trip, so a scan sends its two writes and the two reads of the next scan
        # together. One connection keeps their order: the model answers the reads after the step that the writes cause.
        add("BOTH_READ", "E_REND", STD)
        add("BOTH_WRITTEN", "E_REND", STD)
        add("BOTH_DONE", "E_REND", STD)
        add("START_RUN", "OPCUA_CALL", LIB, {"QI": "TRUE", "CONNECTION_ID": "'MODEL'",
            "OBJECT_ID": f"'nsdi={EAE_NS};s=Model'", "METHOD_ID": f"'nsdi={EAE_NS};s=Model.Start_{label}'"}, "CNTX:=0;CNTY:=0")
        add("DATA", f"DataReplay_{label}", MAIN)
        add("SITE", "TSF_Site", MAIN, {**SITE.get(label.removesuffix("_DEMO"), {}), **({"Hmi_APPROVE": "TRUE"} if auto_approve else {})})
        add("LIST_END", "E_SWITCH", STD)
        for s in ("START_RUN", "READ1", "READ2", "WRITE1", "WRITE2"):
            add(f"OK_{s}", "E_SWITCH", STD)                  # G = QO: a failed call is tried again, never skipped
            add(f"RETRY_{s}", "E_DELAY", STD, {"DT": "T#1s"})
            self.ev += [(f"{s}.CNF", f"OK_{s}.EI"), (f"OK_{s}.EO0", f"RETRY_{s}.START"), (f"RETRY_{s}.EO", f"{s}.REQ")]
            self.data.append((f"{s}.QO", f"OK_{s}.G"))
        start = ["plcStart.FIRST_INIT", "CONNECT.INIT", "CONNECT.INITO", "CONNECT.CONNECT", "CONNECT.CONNECTO"]
        for b in ("START_RUN", "READ1", "READ2", "WRITE1", "WRITE2", "DATA", "SITE") + (("HMI",) if hmi else ()):
            start += [f"{b}.INIT", f"{b}.INITO"]
        self.chain(start + ["START_RUN.REQ"])                     # the model goes back to step 0 of this run
        self.ev.append((f"{'HMI' if hmi else 'SITE'}.INITO", "plcStart.ACK_FIRST"))
        self.ev += [("OK_START_RUN.EO1", p) for p in ("READ1.REQ", "READ2.REQ", "BOTH_DONE.EI2")]
        self.ev += [("OK_READ1.EO1", "BOTH_READ.EI1"), ("OK_READ2.EO1", "BOTH_READ.EI2")]
        self.chain(["LIST_END.EO0", "DATA.REQ", "DATA.CNF", "SITE.REQ"] + (["SITE.CNF", "HMI.REQ"] if hmi else []))
        self.ev += [(f"{'HMI' if hmi else 'SITE'}.CNF", f"{b}.REQ") for b in ("WRITE1", "WRITE2", "READ1", "READ2")]
        self.ev += [("OK_WRITE1.EO1", "BOTH_WRITTEN.EI1"), ("OK_WRITE2.EO1", "BOTH_WRITTEN.EI2")]
        self.ev += [("BOTH_READ.EO", "BOTH_DONE.EI1"), ("BOTH_WRITTEN.EO", "BOTH_DONE.EI2"), ("BOTH_DONE.EO", "LIST_END.EI")]
        self.data.append(("DATA.DONE", "LIST_END.G"))
        pin = lambda n: n.replace(".", "_")
        for r, vals in (("READ1", r1), ("READ2", r2)):
            self.data += [(f"{r}.VALUE{i + 1}", f"SITE.{pin(n)}") for i, (n, _) in enumerate(vals) if pin(n) in site.inputs]
        for w, vals in (("WRITE1", w1), ("WRITE2", w2)):
            self.data += [(f"SITE.{pin(n)}", f"{w}.VALUE{i + 1}") for i, (n, _) in enumerate(vals)]
        self.data += [(f"DATA.{s}", f"SITE.Data_{d}") for s, d in (("STEP_NO", "Step"), ("RAIN", "Rain"),
                      ("EVAP", "Evap"), ("DEMAND", "Demand"), ("SLURRY", "Slurry"), ("PHASE", "Phase"))]
        if hmi:                                              # operator screens: shows this scan, buttons act on the next
            from . import eae_hmi
            add("HMI", "TSF_Hmi", MAIN)
            reads = {n: f"{r}.VALUE{i + 1}" for r, vals in (("READ1", r1), ("READ2", r2)) for i, (n, _) in enumerate(vals)}
            node = lambda src: reads.get(src.replace("OUT.", "Out.").replace("REC.", "Rec."), src)
            self.data += [(node(src), f"HMI.{pin}") for pin, _, src in eae_hmi.INPUTS]
            forced = {"Hmi_APPROVE", "Hmi_CONFIRM_STAGE"} if auto_approve else set()
            self.data += [(f"HMI.{out}", f"SITE.{pin}") for out, pin in eae_hmi.BUTTONS if pin not in forced]
        wired = {d.split(".")[1] for _, d in self.data if d.startswith("SITE.")}
        if auto_approve:                                     # exact check: a change of stage is confirmed a scan after its prompt
            self.data.append(("SITE.Hmi_STAGE_PENDING", "SITE.Hmi_CONFIRM_STAGE"))
        left = [i for i in site.inputs if i not in wired and not i.startswith("Hmi_") and i != "CATCH"]
        assert not left, f"TSF_Site inputs without a source: {left}"

    def add(self, name, typ, ns, params=None, generic=None):
        self.fb[name] = (typ, ns, params or {}, generic)

    def chain(self, pins):
        """[output, input, output, input, ...]: joins each output to the input after it."""
        self.ev += list(zip(pins[::2], pins[1::2]))

    def xml(self, mapped):
        """The network body. mapped=True: the copy on the Soft dPAC resource, which points at the application's."""
        ids = {n: _id("res" if mapped else "app", n) for n in self.fb}
        x = {"plcStart": 400, "CONNECT": 1400, "START_RUN": 2700, "READ1": 4100, "READ2": 5700, "DATA": 7400, "SITE": 8600,
             "HMI": 10600, "WRITE1": 12600, "WRITE2": 14400, "LIST_END": 17600,
             "BOTH_READ": 5000, "BOTH_WRITTEN": 15800, "BOTH_DONE": 16700}
        L = []
        for n, (typ, ns, params, gen) in self.fb.items():
            base = n.split("_", 1)[1] if n.startswith(("OK_", "RETRY_")) else n
            px = x[base] + (700 if n.startswith("RETRY_") else 0)
            py = 400 if base == n and not n.startswith("BOTH_") else 4200
            if gen is not None:
                full = f"{ns}#{gen}"
                typ, ns = typ + (f"_{_hash(gen)}" if _hash(gen) else ""), MAIN
            m = f' Mapping="{_id("app", n)}"' if mapped else ""
            cat = f' CatInstId="{_id("app", n, "cat")}"' if n == "HMI" and not mapped else ""      # the canvases use it
            L.append(f'    <FB ID="{ids[n]}"{cat} Name="{n}" Type="{typ}" Namespace="{ns}"{m} x="{px}" y="{py}">')
            if gen is not None:
                L.append(f'      <Attribute Name="Configuration.GenericFBType.InterfaceParams" Value={quoteattr(full)} />')
            L += [f'      <Parameter Name="${k}" Value={quoteattr(v)} />' for k, v in params.items()] + ["    </FB>"]
        ref = lambda p: "$" + ids[p.split(".")[0]] + "." + p.split(".")[1]
        conn = lambda a, b: f'      <Connection Source="{ref(a)}" Destination="{ref(b)}" />'
        ev = [conn(a, b) for a, b in self.ev]
        if mapped:
            i, e = _id("res", "INITIALIZE"), _id("res", "APP_START")
            L = [f'    <FB ID="{i}" Name="INITIALIZE" Type="DPAC_FULLINIT" Namespace="SE.DPAC" x="860" y="100" />',
                 f'    <FB ID="{e}" Name="ECH_SEQ" Type="EVENTCHAINHEAD" Namespace="Runtime.Standard" x="1780" y="160">',
                 '''      <Parameter Name="$NAME" Value="'SEQ_INIT'" />''', '      <Parameter Name="$INVERT" Value="FALSE" />',
                 "    </FB>"] + L
            ev = [f'      <Connection Source="${a}" Destination="${b}" />' for a, b in (
                ("START.COLD", f"{i}.INIT"), ("START.WARM", f"{i}.INIT"), ("START.ONLINECHANGE", f"{i}.OC_RETRIGGER"),
                (f"{i}.INITO", f"{e}.INIT"), (f"{e}.INITO", f"{e}.TRIGGER"))] + ev
        return "\n".join(L + ["    <EventConnections>"] + ev + ["    </EventConnections>", "    <DataConnections>"]
                         + [conn(a, b) for a, b in self.data] + ["    </DataConnections>"])


def _fill(path, tag, body):
    text = path.read_text(encoding="utf-8-sig")
    new, n = re.subn(rf"<{tag}\s*/>|<{tag}>.*</{tag}>", lambda m: f"<{tag}>\n{body}\n  </{tag}>", text, flags=re.S)
    if n != 1:
        raise ValueError(f"{path}: expected one <{tag}>")
    path.write_text(new, encoding="utf-8", newline="\r\n")


def _client(path, uid, connect):
    """OPC UA client settings of CONNECT: the namespace, and no security (the demo runs on one PC; see the guide)."""
    a = lambda n, v, i: f'{i}<OpcUaAttribute Name="{n}" Value="{v}" Locked="false" MaxOccurs="0" SubItems="" />'
    path.write_text("\n".join([
        '<?xml version="1.0" encoding="utf-8"?>',
        '<OpcUaClientComplexObject xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">', f'  <OpcUaClientComplexObject UID="{uid}">',
        f'    <OpcUaAttribute Name="Namespaces" Value="" Locked="false" MaxOccurs="10" Context="{connect}" SubItems="ns0;ns1">',
        a("ns1", "'urn:tailingsguard:tsf'", " " * 6), "    </OpcUaAttribute>",
        f'    <OpcUaAttribute Name="SecurityConfiguration" Locked="false" MaxOccurs="0" Context="{connect}" SubItems="">',
        a("SecurityPolicy", "None", " " * 6), a("SecurityMode", "None", " " * 6),
        a("AuthenticationMode", "Anonymous", " " * 6), "    </OpcUaAttribute>", "  </OpcUaClientComplexObject>",
        "</OpcUaClientComplexObject>"]), encoding="utf-8")


def _enable_client(device):
    """Runtime setting 'Enable Client' of the device. It is off in a new solution: every client block then gives -100."""
    f = next(p for p in device.glob("*.Properties.xml") if "<SystemDeviceProperties" in p.read_text(encoding="utf-8-sig"))
    t = f.read_text(encoding="utf-8-sig")
    if re.search(r'Name="EnableClient" Value="True"', t):
        return
    if "<GroupProperty" in t:
        raise ValueError("set Runtime Configuration > Communication > OPCUA Client > Enable Client to True in the Studio")
    f.write_text(re.sub(r"\s*/>\s*$", """>
  <GroupProperty Name="Configuration" Expanded="true" Enabled="true">
    <GroupProperty Name="Communication" Expanded="true" Enabled="true">
      <GroupProperty Name="OPCUA.Client" Expanded="true" Enabled="true">
        <Property Name="EnableClient" Value="True" IsPassword="false" />
      </GroupProperty>
    </GroupProperty>
  </GroupProperty>
</SystemDeviceProperties>""", t), encoding="utf-8")


OFFLINE = ('<?xml version="1.0" encoding="utf-8"?>\n<OfflineParameterModel xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
           'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" IsDefaultEventSelectionDialogsHidden="0" />')


SIM_PORT, SIM_PORT_FREE = 51499, 51599            # Runtime Simulation's port, and the one used if a Soft dPAC service has it


def _sim_port(device_folder):
    """Moves Runtime Simulation to 51599 when 51499 is taken (an installed Soft dPAC service listens there). Returns the port."""
    import socket
    with socket.socket() as s:
        s.settimeout(0.5)
        taken = s.connect_ex(("127.0.0.1", SIM_PORT)) == 0
    for f in device_folder.glob("*.Simulation.Binding.xml"):
        t = f.read_text(encoding="utf-8-sig")
        m = re.search(r'(<LogicalDeviceService ServiceId="F7C90C9D-BD8B-4D0B-B8DE-C659AF6EABCC" LogicalPort=")(\d+)"', t)
        if m and taken and int(m.group(2)) == SIM_PORT:
            f.write_text(t.replace(m.group(0), f'{m.group(1)}{SIM_PORT_FREE}"'), encoding="utf-8-sig")
            return SIM_PORT_FREE
        if m:
            return int(m.group(2))
    return None


def _client_library(text):
    """References Standard.OPCUAClient and switches on its client editor (Step 1, items 2 and 3), as the Studio would."""
    if f'<Reference Include="{LIB}">' not in text:
        found = sorted(Path(r"C:\ProgramData\CATLibraries\Shared").glob(LIB + "-*"))
        version = found[-1].name.rpartition("-")[2] if found else "25.0.0.10"
        ref = f'    <Reference Include="{LIB}">\n      <Version>{version}</Version>\n    </Reference>\n'
        i = text.rfind("</Reference>\n")
        if i < 0:
            raise ValueError(f"add the library {LIB} in the Studio (Step 1, item 2)")
        i += len("</Reference>\n")
        text = text[:i] + ref + text[i:]
    if "<ShowOpcUaClientEditor>True</ShowOpcUaClientEditor>" not in text:
        if "<ShowOpcUaClientEditor>" in text:
            text = re.sub(r"<ShowOpcUaClientEditor>\w*</ShowOpcUaClientEditor>",
                          "<ShowOpcUaClientEditor>True</ShowOpcUaClientEditor>", text)
        else:
            text = text.replace("  </PropertyGroup>\n", "    <ShowOpcUaClientEditor>True</ShowOpcUaClientEditor>\n  </PropertyGroup>\n", 1)
    return text


def _register(folder, types):
    """Writes the block types and lists new ones in the project file, as importing their packages would."""
    proj = folder / "IEC61499.dfbproj"
    raw = proj.read_bytes().decode("utf-8-sig")
    text, items = raw.replace("\r\n", "\n"), []
    for n in RETIRED - set(types):
        entry = f'    <Compile Include="{n}.fbt">\n      <IEC61499Type>Basic</IEC61499Type>\n    </Compile>\n'
        text = text.replace(entry, "")
        (folder / f"{n}.fbt").unlink(missing_ok=True)
    for n, t in types.items():
        kind = "Composite" if isinstance(t, eae_project.CompositeType) else "Basic"
        (folder / f"{n}.fbt").write_text(t.xml(), encoding="utf-8")
        if f'<Compile Include="{n}.fbt">' not in text:
            items.append(f'    <Compile Include="{n}.fbt">\n      <IEC61499Type>{kind}</IEC61499Type>\n    </Compile>')
        if kind == "Composite" and f'"{n}.composite.offline.xml"' not in text:
            (folder / f"{n}.composite.offline.xml").write_text(OFFLINE, encoding="utf-8-sig")
            items.append(f'    <None Include="{n}.composite.offline.xml">\n      <DependentUpon>{n}.fbt</DependentUpon>\n    </None>')
    text = _client_library(text)
    if items:
        end = text.rindex("</Project>")
        text = text[:end] + "  <ItemGroup>\n" + "\n".join(items) + "\n  </ItemGroup>\n" + text[end:]
    if text != raw.replace("\r\n", "\n"):
        proj.write_bytes(b"\xef\xbb\xbf" + text.replace("\n", "\r\n").encode())


def install(solution, label, **kw):
    """Writes the network into a closed solution and refreshes the imported TailingsGuard blocks; returns the files written.
    The application must be new or an earlier install: anything else in it is refused, not overwritten."""
    types = eae_project.load_types()
    types.update(eae_project.data_types(label, eae_project.data_rows(eae_project.DATA[label]), types))
    if not (Path(solution) / "IEC61499" / "IEC61499.dfbproj").exists():
        raise ValueError(f"{solution} is not an EAE solution folder")
    root = Path(solution) / "IEC61499" / "System"
    lay, res = list(root.glob("*/*/*.syslay")), list(root.glob("*/*/*.sysres"))
    if len(lay) != 1 or len(res) != 1:
        raise ValueError(f"expected one application layer and one resource in {root}, found {len(lay)} and {len(res)}")
    net = Network(label, **kw)
    ours = set(net.fb) | {"HMI"} | OLD | {f"DataReplay_{x}" for x in eae_project.DATA} | {"INITIALIZE", "ECH_SEQ"}
    other = {n for f in lay + res for n in re.findall(r'<(?:FB|SubApp) [^>]*?\bName="([^"]*)"', f.read_text(encoding="utf-8-sig"))}
    if other - ours:
        raise ValueError(f"the application already has other blocks, use a new solution: {', '.join(sorted(other - ours))}")
    _register(Path(solution) / "IEC61499", types)
    _fill(lay[0], "SubAppNetwork", net.xml(False))
    _fill(res[0], "FBNetwork", net.xml(True))
    _client(lay[0].with_suffix("") / "opcuaclient.xml", lay[0].parent.name, _id("app", "CONNECT"))
    _client(res[0].with_suffix("") / "opcuaclient.xml", res[0].parent.name, _id("res", "CONNECT"))
    _enable_client(res[0].parent)
    _sim_port(res[0].parent)
    if "HMI" in net.fb:
        from . import eae_hmi
        eae_hmi.install_hmi(solution, _id("app", "HMI", "cat"))
    return lay + res
