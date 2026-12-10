"""Storm capacity: the largest storm each strategy can absorb without the pond crossing its level limit.

Uses the real March 2015 Atacama storm (A1) and scales its rain up or down, keeping the real timing and shape,
until the peak pond level just reaches the limit (bisection). The answer is the storm's wettest-48-hour depth in
mm. A strategy that survives a bigger version of the same real storm has more safety margin.
"""
from .scenarios import run_full, STRATEGIES, make

SCN = "A1_atacama_2015"


def _peak(strategy, scale):
    r, rows, plant, site = run_full(SCN, strategy, rain_scale=scale)
    return r["peak_level_m"], max(l[1] for l in plant.log)


def storm_capacity(strategy, lo=0.5, hi=4.0, iters=9):
    cfg, p, wx, model, site = make(SCN, strategy, rain_scale=1.0)
    base_mm, limit = wx.storm48_mm, p.h_max
    if _peak(strategy, hi)[1] <= limit:
        return dict(strategy=strategy, scale=hi, storm_mm=round(base_mm * hi), capped=True)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if _peak(strategy, mid)[1] > limit:
            hi = mid
        else:
            lo = mid
    return dict(strategy=strategy, scale=round(lo, 3), storm_mm=round(base_mm * lo), capped=False,
                real_storm_mm=round(base_mm, 1))


def all_capacities():
    return [storm_capacity(s) for s in STRATEGIES]
