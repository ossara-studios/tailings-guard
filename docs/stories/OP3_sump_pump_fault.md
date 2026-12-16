# OP3_sump_pump_fault

**Stage:** Operation. **Run:** the duty seepage sump pump fails at 21:00 on day 4.

![OP3_sump_pump_fault](../../results/life/OP3_sump_pump_fault.png)

## The slip

The duty seepage sump pump fails at 21:00, after the evening check.

## Today's routine

The second pump is on manual standby; the failure is found at the next daily sump check. The sump overflows overnight in the rain.

## With the agent

SeepageControl sees the pump commanded but not running, flags SUMP_PUMP_FAULT and starts the lag pump on the next scan.

## Why it matters

Sump overflow is untreated mine water leaving site: a reportable release.

## Numbers (same weather, same fault)

| | Manual routine | Agent | Same season, no slip (manual / agent) |
|---|---|---|---|
| Found after | sump pump failed: 11.0 h | sump pump failed: 0.1 h | – |
| Untreated release | 605 m³ | 0 m³ | 0 m³ / 0 m³ |
| Hours lowering faster than the slope limit | 71.5 | 0.0 | 71.7 / 0.0 |
| Hours above MOL | 145.5 | 24.9 | 145.8 / 24.9 |
| Hours with pore pressure above amber | 97.3 | 0.0 | 97.6 / 0.0 |
| Hours with the beach short of target | 166.8 | 105.4 | 167.8 / 105.4 |
| People's hours per week | 25.6 | 14.7 | 25.1 / 14.2 |

Once a slip is found, the engineer may order the pond lowered for the rest of the season. That can leave the routine run with fewer hours above MOL or of short beach than its season without the slip.

**Standard:** GISTM Req. 6.1 (operate to the design intent), 7.4 (act on deviations through TARPs); site discharge licence.

**A real case:** at Sino-Metals (Zambia, 2025) seepage and erosion went unchecked between inspections. See its replay in [`docs/INCIDENTS.md`](../INCIDENTS.md).
