"""Runs the Structured Text in eae/fb/*.st in Python, so the self-test can prove that the ST your team types
into EAE is exactly the validated logic (every scan of every scenario must match the Python reference).

It reads a deliberately small ST subset, the one the port kit uses:
  FUNCTION_BLOCK name ... END_FUNCTION_BLOCK
  VAR_INPUT / VAR_INPUT (* PARAMETERS *) / VAR_OUTPUT / VAR / VAR_TEMP ... END_VAR,  "name : TYPE [:= value];"
  types LREAL, BOOL, INT, DINT, DWORD and ARRAY[a..b] OF <type>
  ALGORITHM name ... END_ALGORITHM, one statement per line:
     x := expr;   IF c THEN / ELSIF c THEN / ELSE / END_IF;   FOR i := a TO b DO / END_FOR;   WHILE c DO / END_WHILE;
  operators + - * / MOD = <> < <= > >= AND OR NOT, functions MIN MAX ABS SQRT LIMIT and the
  conversions in _FUNCS
Parameters (the VAR_INPUT block marked PARAMETERS) are set from params.P by name (case-insensitive), like CAT
parameters set from eae/params.csv.
"""
import math
import struct
import re
from pathlib import Path

FB_DIR = Path(__file__).resolve().parent.parent / "eae" / "fb"
_TOKEN = re.compile(r"\s*(?:(\d+\.\d*(?:[eE][+-]?\d+)?|\d+[eE][+-]?\d+|\d+)|([A-Za-z_][A-Za-z0-9_]*)|"
                    r"(<>|<=|>=|:=|[-+*/()\[\],<>=]))")
_WORDS = {"AND": "and", "OR": "or", "NOT": "not", "MOD": "%", "TRUE": "True", "FALSE": "False"}
_FUNCS = {"MIN": "min", "MAX": "max", "ABS": "abs", "SQRT": "_sqrt", "LIMIT": "_limit",
          "INT_TO_LREAL": "float", "DINT_TO_LREAL": "float", "UDINT_TO_LREAL": "float", "INT_TO_UDINT": "int",
          "DWORD_TO_UDINT": "int", "UDINT_TO_DWORD": "int", "LREAL_TO_REAL": "_real"}
# ST parameter -> params.P name, where the P name is a reserved word in EAE (DT = DATE_AND_TIME)
_PARAM_ALIAS = {"dt_s": "dt"}
_ENV = {"_sqrt": math.sqrt, "_real": lambda x: struct.unpack("f", struct.pack("f", x))[0], "_limit": lambda mn, x, mx: min(max(x, mn), mx)}


def _expr(src, names):
    out, pos = [], 0
    while pos < len(src):
        m = _TOKEN.match(src, pos)
        if not m or m.end() == pos:
            if src[pos:].strip() == "":
                break
            raise SyntaxError(f"cannot read ST expression at: {src[pos:]!r}")
        num, ident, op = m.groups()
        pos = m.end()
        if num:
            out.append(num)
        elif ident:
            u = ident.upper()
            if u in _WORDS:
                out.append(_WORDS[u])
            elif u in _FUNCS:
                out.append(_FUNCS[u])
            elif ident in names:
                out.append("v." + ident)
            else:
                raise NameError(f"undeclared ST variable {ident!r}")
        else:
            out.append({"=": "==", "<>": "!="}.get(op, op))
    return " ".join(out)


def _strip_comments(text):
    return re.sub(r"\(\*.*?\*\)", " ", text, flags=re.S)


def _value(typ, init):
    t = typ.upper()
    if init is None:
        return False if t == "BOOL" else 0 if t in ("INT", "DINT", "DWORD", "UDINT") else 0.0
    init = init.strip()
    if t == "BOOL":
        return init.upper() == "TRUE"
    if t in ("INT", "DINT", "DWORD", "UDINT"):
        return int(init)
    return float(init)


class FBDef:
    """A parsed function block: variable declarations and compiled algorithms."""

    def __init__(self, path, text=None):
        raw = Path(path).read_text(encoding="utf-8") if text is None else text
        self.name = re.search(r"FUNCTION_BLOCK\s+(\w+)", _strip_comments(raw)).group(1)
        self.vars = []            # (name, kind, type, init, array_bounds)
        for m in re.finditer(r"(VAR_INPUT|VAR_OUTPUT|VAR_TEMP|VAR)\b(.*?)END_VAR", raw, flags=re.S):
            kind, body = m.group(1), m.group(2)
            if kind == "VAR_INPUT" and re.match(r"\s*\(\*\s*PARAMETERS", body):
                kind = "PARAM"
            for line in _strip_comments(body).split(";"):
                line = line.strip()
                if not line:
                    continue
                d = re.match(r"(\w+)\s*:\s*(ARRAY\s*\[\s*(\d+)\s*\.\.\s*(\d+)\s*\]\s*OF\s+(\w+)|\w+)\s*(?::=\s*(.+))?$",
                             line, flags=re.S)
                if not d:
                    raise SyntaxError(f"{path}: cannot read declaration {line!r}")
                if d.group(3) is not None:
                    self.vars.append((d.group(1), kind, d.group(5), d.group(6), (int(d.group(3)), int(d.group(4)))))
                else:
                    self.vars.append((d.group(1), kind, d.group(2), d.group(6), None))
        names = {v[0] for v in self.vars}
        self.algorithms = {}
        code = _strip_comments(raw)
        for m in re.finditer(r"\bALGORITHM\s+(\w+)(.*?)END_ALGORITHM", code, flags=re.S):
            self.algorithms[m.group(1)] = self._compile(m.group(1), m.group(2), names, path)

    @staticmethod
    def _compile(alg, body, names, path):
        py, ind = ["def _alg(v):", "    pass"], 1
        for raw_line in body.split("\n"):
            line = raw_line.strip()
            if not line:
                continue
            u = line.upper()
            pad = "    " * ind
            if u.startswith("IF ") and u.endswith(" THEN"):
                py += [pad + f"if {_expr(line[3:-5], names)}:", pad + "    pass"]
                ind += 1
            elif u.startswith("ELSIF ") and u.endswith(" THEN"):
                ind -= 1
                pad = "    " * ind
                py += [pad + f"elif {_expr(line[6:-5], names)}:", pad + "    pass"]
                ind += 1
            elif u == "ELSE":
                ind -= 1
                pad = "    " * ind
                py += [pad + "else:", pad + "    pass"]
                ind += 1
            elif u in ("END_IF;", "END_FOR;", "END_WHILE;"):
                ind -= 1
            elif u.startswith("FOR ") and u.endswith(" DO"):
                m = re.match(r"FOR\s+(\w+)\s*:=\s*(.+?)\s+TO\s+(.+?)\s+DO$", line, flags=re.I)
                var = m.group(1)
                py += [pad + f"for _k in range(int({_expr(m.group(2), names)}), int({_expr(m.group(3), names)}) + 1):",
                       pad + f"    v.{var} = _k"]
                ind += 1
            elif u.startswith("WHILE ") and u.endswith(" DO"):
                py += [pad + f"while {_expr(line[6:-3], names)}:", pad + "    pass"]
                ind += 1
            elif ":=" in line and line.endswith(";"):
                lhs, rhs = line[:-1].split(":=", 1)
                if ";" in rhs:
                    raise SyntaxError(f"{path}: one statement per line please: {line!r}")
                py.append(pad + f"{_expr(lhs, names)} = {_expr(rhs, names)}")
            else:
                raise SyntaxError(f"{path} ALGORITHM {alg}: cannot read line {line!r}")
        if ind != 1:
            raise SyntaxError(f"{path} ALGORITHM {alg}: unbalanced IF/FOR/WHILE")
        env = dict(_ENV)
        exec(compile("\n".join(py), f"{path}:{alg}", "exec"), env)
        return env["_alg"]


_CACHE = {}


def fbdef(name):
    if name not in _CACHE:
        _CACHE[name] = FBDef(FB_DIR / f"{name}.st")
    return _CACHE[name]


class STBlock:
    """An instance of an ST function block with the same interface as the Python blocks (run(), status())."""

    def __init__(self, d: FBDef, p, **kw):
        self.__dict__["_d"] = d
        extra = {k.upper(): v for k, v in kw.items()}
        extra.setdefault("USE_OPT", kw.get("use_optimizer", True))
        for name, kind, typ, init, bounds in d.vars:
            attr = _PARAM_ALIAS.get(name.lower(), name.lower())
            if bounds:
                val = [_value(typ, None) for _ in range(bounds[0], bounds[1] + 1)]
            elif kind == "PARAM" and hasattr(p, attr):
                val = getattr(p, attr)
            elif kind == "PARAM" and name in extra:
                val = extra[name]
            else:
                val = _value(typ, init)
            self.__dict__[name] = val
        if "INIT" in d.algorithms:
            d.algorithms["INIT"](self)

    def __setattr__(self, name, value):
        if name not in self.__dict__:
            raise AttributeError(f"{self._d.name} has no variable {name!r}")
        self.__dict__[name] = value

    def run(self):
        self._d.algorithms["REQ"](self)

    def status(self):
        self._d.algorithms["STATUS"](self)


def factory(name, p, **kw):
    """Drop-in for the Python blocks: Site(..., make=st_runtime.factory) runs the whole EAE side from the ST."""
    return STBlock(fbdef(name), p, **kw)
