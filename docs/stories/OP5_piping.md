# OP5_piping

**Stage:** Operation. **Run:** internal erosion starts on day 5.4: seepage and turbidity grow.

![OP5_piping](../../results/life/OP5_piping.png)

## The slip

Internal erosion starts in the wall: seepage grows and turns cloudy.

## Today's routine

Found when the crew sees cloudy water at the daily sump check or the seepage data at the weekly review, whichever comes first.

## With the agent

SeepageMonitor compares measured with expected seepage and watches turbidity; both together raise PIPING_WARNING. The agent takes 0.5 m of head off the dam and calls an inspection.

## Why it matters

Piping can take a dam from cloudy seepage to breach in days. Every hour of warning is time to lower the pond and mobilise.

## Numbers (same weather, same fault)

| | Manual routine | Agent | Same season, no slip (manual / agent) |
|---|---|---|---|
| Found after | internal erosion (piping): 46.4 h | internal erosion (piping): 19.7 h | – |
| Untreated release | 768 m³ | 0 m³ | 0 m³ / 0 m³ |
| Hours lowering faster than the slope limit | 0.0 | 0.0 | 71.7 / 0.0 |
| Hours above MOL | 0.0 | 24.9 | 145.8 / 24.9 |
| Hours with pore pressure above amber | 0.0 | 0.0 | 97.6 / 0.0 |
| Hours with the beach short of target | 0.0 | 105.8 | 167.8 / 105.4 |
| People's hours per week | 25.6 | 15.6 | 25.1 / 14.2 |

Once a slip is found, the engineer may order the pond lowered for the rest of the season. That can leave the routine run with fewer hours above MOL or of short beach than its season without the slip.

**Standard:** GISTM Req. 7.2 (monitor potential failure modes), 7.4 (TARPs); ICOLD Bulletin 121 (internal erosion).

**A real case:** internal erosion through the wall at Sino-Metals (Zambia, 2025). See its replay in [`docs/INCIDENTS.md`](../INCIDENTS.md).
