"""Fetch an hourly weather record for Tierra Amarilla / Copiapo (Atacama, Chile) from the Open-Meteo
historical weather API (ERA5-based reanalysis, free, no key) and write it in the demo's replay format:
hour, rain_mm_h, evap_mm_d.

  python data/fetch_weather.py                      -> data/atacama_2015_demo.csv (14 days around the
                                                       24-25 March 2015 storm) and data/atacama_2015_year.csv
  python data/fetch_weather.py 2015-03-18 2015-03-31 out.csv   -> any window

Data: Open-Meteo.com (CC BY 4.0), based on ERA5 / ERA5-Land reanalysis (Copernicus Climate Change Service).
Standard library only.
"""
import csv
import json
import sys
import urllib.request
from pathlib import Path

LAT, LON = -27.48, -70.27          # Tierra Amarilla, Copiapo valley, Atacama Region, Chile
URL = ("https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}&start_date={a}&end_date={b}"
       "&hourly=precipitation,et0_fao_evapotranspiration&timezone=America%2FSantiago")


def fetch(start, end):
    with urllib.request.urlopen(URL.format(lat=LAT, lon=LON, a=start, b=end), timeout=60) as r:
        return json.load(r)


def write(data, path):
    h = data["hourly"]
    times, rain, et0 = h["time"], h["precipitation"], h["et0_fao_evapotranspiration"]
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["hour", "rain_mm_h", "evap_mm_d", "time_local"])
        for i, (t, r, e) in enumerate(zip(times, rain, et0)):
            # ET0 is mm per hour; the demo wants an evaporation rate in mm/day for that hour
            w.writerow([i, r or 0.0, round((e or 0.0) * 24, 4), t])
    total = sum(x or 0.0 for x in rain)
    print(f"{path}: {len(times)} hours, total rain {total:.1f} mm, "
          f"max hourly {max((x or 0.0) for x in rain):.1f} mm")


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    if len(sys.argv) == 4:
        write(fetch(sys.argv[1], sys.argv[2]), sys.argv[3])
    else:
        write(fetch("2015-03-18", "2015-03-31"), here / "atacama_2015_demo.csv")
        write(fetch("2015-01-01", "2015-12-31"), here / "atacama_2015_year.csv")
