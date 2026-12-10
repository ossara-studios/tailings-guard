"""The data list EAE steps through: one row of exogenous inputs per 5-minute scan.

The same list feeds the offline runs, the Python EAE stand-in and the EAE application (exported as CSV and as
Structured Text array initialisers by the port kit), so every run sees identical inputs.
"""
import csv

FIELDS = ["rain_mm_h", "evap_mm_d", "demand", "slurry"]


def build(wx, n_steps, dt):
    return [wx.ext(k * dt) for k in range(n_steps)]


def write_csv(rows, path, dt):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["step", "t_s"] + FIELDS)
        for k, r in enumerate(rows):
            w.writerow([k, k * dt] + [repr(r[x]) for x in FIELDS])


def read_csv(path):
    with open(path, newline="") as f:
        return [{x: float(r[x]) for x in FIELDS} for r in csv.DictReader(f)]
