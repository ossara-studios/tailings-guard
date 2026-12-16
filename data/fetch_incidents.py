"""Fetch the real weather before three tailings-facility failures and write it in the demo's replay format
(hour, rain_mm_h, evap_mm_d, time_local [, fc_d1, fc_d2, fc_d3]).

  python data/fetch_incidents.py        -> data/brumadinho_2018.csv, data/chambishi_2025.csv, data/chinchorro_2024.csv

Rain and ET0: Open-Meteo historical weather API (ERA5 / ERA5-Land reanalysis).
Chinchorro only: also the rain forecast *as it was issued* 1, 2 and 3 days before each hour, from Open-Meteo's
Previous Model Runs API (archived from 2024, so the 2018 and early-2025 cases have no issued forecast here).

Data: Open-Meteo.com (CC BY 4.0), Copernicus Climate Change Service (ERA5). Standard library only.
"""
import csv
import json
import urllib.request
from pathlib import Path

ARCHIVE = ("https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}&start_date={a}&end_date={b}"
           "&hourly=precipitation,et0_fao_evapotranspiration&timezone={tz}")
PREVIOUS = ("https://previous-runs-api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&start_date={a}"
            "&end_date={b}&hourly=precipitation_previous_day1,precipitation_previous_day2,"
            "precipitation_previous_day3&timezone={tz}")

# site, coordinates, window (the failure is at the end of each window)
SITES = {
    # Feijao Dam I, Corrego do Feijao mine, Brumadinho, Minas Gerais. Failed 25 Jan 2019, 12:28 local.
    "brumadinho_2018": dict(lat=-20.119, lon=-44.121, a="2018-10-01", b="2019-01-25", tz="America%2FSao_Paulo",
                            fc=False),
    # Sino-Metals Leach Zambia, tailings dam No. 15, Chambishi, Copperbelt. Failed 18 Feb 2025.
    "chambishi_2025": dict(lat=-12.66, lon=28.06, a="2025-01-01", b="2025-02-18", tz="Africa%2FLusaka", fc=False),
    # Chinchorro TSF, Penablanca near Cabildo, Valparaiso. Overtopped about 20:00 on 13 June 2024.
    "chinchorro_2024": dict(lat=-32.468, lon=-71.090, a="2024-06-01", b="2024-06-17", tz="America%2FSantiago",
                            fc=True),
}


def get(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.load(r)["hourly"]


def fetch(name, s, here):
    h = get(ARCHIVE.format(**s))
    cols = ["hour", "rain_mm_h", "evap_mm_d", "time_local"]
    fc = None
    if s["fc"]:
        fc = get(PREVIOUS.format(**s))
        assert fc["time"] == h["time"], "forecast and record hours differ"
        cols += ["fc_d1", "fc_d2", "fc_d3"]
    path = here / f"{name}.csv"
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for i, t in enumerate(h["time"]):
            row = [i, h["precipitation"][i] or 0.0, round((h["et0_fao_evapotranspiration"][i] or 0.0) * 24, 4), t]
            if fc:
                row += [fc[f"precipitation_previous_day{k}"][i] or 0.0 for k in (1, 2, 3)]
            w.writerow(row)
    rain = [x or 0.0 for x in h["precipitation"]]
    print(f"{path.name}: {len(rain)} h, total rain {sum(rain):.0f} mm, wettest day "
          f"{max(sum(rain[i:i + 24]) for i in range(0, len(rain), 24)):.0f} mm")


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    for name, s in SITES.items():
        fetch(name, s, here)
