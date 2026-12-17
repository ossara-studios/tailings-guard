"""The data list EAE steps through: one row of exogenous inputs per 5-minute scan.

The same list feeds the offline runs, the Python EAE stand-in and the EAE application (exported as CSV and as
Structured Text array initialisers by the port kit), so every run sees identical inputs.
"""
import csv

FIELDS = ["rain_mm_h", "evap_mm_d", "demand", "slurry", "phase"]   # phase: 0 operation, 1 care & maintenance,
                                                                # 2 closure, 3 post-closure


def build(wx, n_steps, dt):
    """The rows up to step n_steps, from the first step (a demo run starts later: wx.first)."""
    return [wx.ext(k * dt) for k in range(getattr(wx, "first", 0), n_steps)]


def write_csv(rows, path, dt):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["step", "t_s"] + FIELDS)
        for k, r in enumerate(rows):
            w.writerow([k, k * dt] + [repr(r.get(x, 0)) for x in FIELDS])


def read_csv(path):
    with open(path, newline="") as f:
        out = []
        for r in csv.DictReader(f):
            row = {x: float(r[x]) for x in FIELDS if x in r}
            row["phase"] = int(float(r.get("phase") or 0))
            out.append(row)
        return out
