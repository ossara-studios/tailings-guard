"""Weather, plant water demand and forecasts.

`Weather` is a synthetic design storm on an arid-climate background (design storms are synthetic by
engineering convention). `RecordWeather` replays an hourly record from a CSV file (for example a real
station record) through the same interface, see README "Using a real weather record".
"""
import csv
import math
import random


class Weather:
    def __init__(self, p, storm_mm=150.0, storm_day=6.0, dur_h=18.0, seed=1, forecast_shift_h=0.0):
        self.p = p
        self.storm_mm, self.storm_t0, self.dur = storm_mm, storm_day * 86400, dur_h * 3600
        self.seed = seed
        self.fc_shift = forecast_shift_h * 3600   # forecast timing error (+ = forecast shows the storm late)

    def _rain(self, t, t0):
        x = (t - t0) / self.dur
        if x < 0 or x > 1 or self.storm_mm <= 0:
            return 0.0
        peak = 2 * self.storm_mm / (self.dur / 3600)        # triangular hyetograph, peak at 1/3
        return peak * (x / (1 / 3) if x < 1 / 3 else (1 - x) / (2 / 3))

    def rain_mm_h(self, t):
        return self._rain(t, self.storm_t0)

    def evap_mm_d(self, t):
        return self.p.evap_mm_d * (1 + 0.5 * math.sin(2 * math.pi * (t / 86400 - 0.25)))

    def demand(self, t):
        rnd = random.Random(int(t // 3600) + 7919 * self.seed)
        return self.p.demand_mean * (1 + 0.08 * math.sin(2 * math.pi * t / 86400)) + rnd.uniform(-0.03, 0.03)

    def ext(self, t):
        """Exogenous inputs for one step: what EAE's data list supplies to the model in the live demo."""
        return dict(rain_mm_h=self.rain_mm_h(t), evap_mm_d=self.evap_mm_d(t), demand=self.demand(t),
                    slurry=self.p.slurry_q, phase=0)

    def forecast(self, t, hours=72, mode="normal"):
        """Hourly rain forecast (mm/h).
        normal  : right timing, amount error grows with lead time
        missed  : forecast shows no storm at all
        perfect : exact
        shift   : like normal but the storm is shown `forecast_shift_h` late (or early if negative)"""
        if mode == "missed":
            return [0.0] * hours
        rnd = random.Random(int(t // 3600) * 31 + self.seed)
        t0 = self.storm_t0 + (self.fc_shift if mode == "shift" else 0.0)
        out = []
        for k in range(hours):
            true = self._rain(t + (k + 0.5) * 3600, t0)
            if mode == "perfect":
                out.append(true)
                continue
            sig = 0.3 + 0.4 * k / hours
            out.append(true * math.exp(rnd.gauss(0, sig) - sig * sig / 2))
        return out


class RecordWeather(Weather):
    """Replays an hourly record. CSV columns: hour (0, 1, 2, ...), rain_mm_h, evap_mm_d (optional).
    The forecast is the record itself plus the same lead-time-dependent error as `Weather`."""

    def __init__(self, p, path, seed=1, rain_scale=1.0, rain_target_mm=None):
        """rain_target_mm: scale the record so its wettest 48 h total equals this (a design storm with the
        record's real timing and shape). Otherwise rain is multiplied by rain_scale."""
        super().__init__(p, storm_mm=0.0, seed=seed)
        self.rain, self.evap = [], []
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                self.rain.append(float(row["rain_mm_h"]))
                self.evap.append(float(row["evap_mm_d"]) if row.get("evap_mm_d") not in (None, "") else None)
        self.days = len(self.rain) / 24
        self.storm48_mm = max(sum(self.rain[i:i + 48]) for i in range(max(1, len(self.rain) - 47)))
        if rain_target_mm is not None and self.storm48_mm > 0:
            rain_scale = rain_target_mm / self.storm48_mm
        self.rain_scale = rain_scale
        self.rain = [r * rain_scale for r in self.rain]

    def rain_mm_h(self, t):
        i = int(t // 3600)
        return self.rain[i] if 0 <= i < len(self.rain) else 0.0

    def evap_mm_d(self, t):
        i = int(t // 3600)
        if 0 <= i < len(self.evap) and self.evap[i] is not None:
            return self.evap[i]
        return super().evap_mm_d(t)

    def forecast(self, t, hours=72, mode="normal"):
        if mode == "missed":
            return [0.0] * hours
        rnd = random.Random(int(t // 3600) * 31 + self.seed)
        out = []
        for k in range(hours):
            true = self.rain_mm_h(t + (k + 0.5) * 3600)
            sig = 0.3 + 0.4 * k / hours
            out.append(true if mode == "perfect" else true * math.exp(rnd.gauss(0, sig) - sig * sig / 2))
        return out


class SeasonWeather(Weather):
    """A longer season for the life-stage scenarios: several rain events (day, mm, duration h) on the arid
    background, and the life stage from a plan [(start_day, phase), ...]. Outside operation (phase > 0) there is
    no plant: no tailings water to the pond and no plant water demand."""

    def __init__(self, p, days, events=(), phases=((0, 0),), seed=1, forecast_shift_h=0.0):
        super().__init__(p, storm_mm=0.0, seed=seed, forecast_shift_h=forecast_shift_h)
        self.days = days
        self.events = [(d * 86400, mm, h * 3600) for d, mm, h in events]
        self.phases = sorted(phases)

    def _rain_ev(self, t, shift=0.0):
        r = 0.0
        for t0, mm, dur in self.events:
            x = (t - t0 - shift) / dur
            if 0 <= x <= 1 and mm > 0:
                peak = 2 * mm / (dur / 3600)
                r += peak * (x / (1 / 3) if x < 1 / 3 else (1 - x) / (2 / 3))
        return r

    def rain_mm_h(self, t):
        return self._rain_ev(t)

    def phase(self, t):
        ph = self.phases[0][1]
        for d, k in self.phases:
            if t >= d * 86400:
                ph = k
        return ph

    def demand(self, t):
        return super().demand(t) if self.phase(t) == 0 else 0.0

    def ext(self, t):
        ph = self.phase(t)
        return dict(rain_mm_h=self.rain_mm_h(t), evap_mm_d=self.evap_mm_d(t), demand=self.demand(t),
                    slurry=self.p.slurry_q if ph == 0 else 0.0, phase=ph)

    def forecast(self, t, hours=72, mode="normal"):
        if mode == "missed":
            return [0.0] * hours
        rnd = random.Random(int(t // 3600) * 31 + self.seed)
        shift = self.fc_shift if mode == "shift" else 0.0
        out = []
        for k in range(hours):
            true = self._rain_ev(t + (k + 0.5) * 3600, shift)
            sig = 0.3 + 0.4 * k / hours
            out.append(true if mode == "perfect" else true * math.exp(rnd.gauss(0, sig) - sig * sig / 2))
        return out


class IncidentWeather(RecordWeather):
    """A real record before a real failure, at one life stage (`phase`), for the incident setups
    (tsf/incidents.py). Same plant water as `SeasonWeather` (no tailings or plant demand outside operation).

    Forecast modes: "normal" as `RecordWeather` (the coming rain with amount error and exact timing);
    "issued" uses the forecast as it was actually issued, where the record has it (CSV columns fc_d1, fc_d2,
    fc_d3: the rain for that hour as forecast 1, 2 and 3 days earlier; lead 0-24 h uses fc_d1, 24-48 h fc_d2,
    48-72 h fc_d3, so the forecast used is never newer than it would have been)."""

    def __init__(self, p, path, phase=0, seed=1, rain_scale=1.0):
        super().__init__(p, path, seed=seed, rain_scale=rain_scale)
        self.ph = phase
        self.issued = None
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
        if rows and "fc_d1" in rows[0]:
            self.issued = [[float(r[f"fc_d{k}"]) * rain_scale for r in rows] for k in (1, 2, 3)]

    def phase(self, t):
        return self.ph

    def demand(self, t):
        return super().demand(t) if self.ph == 0 else 0.0

    def ext(self, t):
        return dict(rain_mm_h=self.rain_mm_h(t), evap_mm_d=self.evap_mm_d(t), demand=self.demand(t),
                    slurry=self.p.slurry_q if self.ph == 0 else 0.0, phase=self.ph)

    def forecast(self, t, hours=72, mode="normal"):
        if mode != "issued":
            return super().forecast(t, hours, mode)
        if self.issued is None:
            raise ValueError("this record has no issued forecast (fc_d1..fc_d3)")
        out = []
        for k in range(hours):
            i = int((t + (k + 0.5) * 3600) // 3600)
            src = self.issued[min(k // 24, 2)]
            out.append(src[i] if 0 <= i < len(src) else 0.0)
        return out
