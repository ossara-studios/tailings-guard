# CM2_decant_blocked

**Stage:** Care & maintenance. **Run:** debris blocks 70 % of the decant inlet on day 11.75, half-way between crew visits.

![CM2_decant_blocked](../../results/life/CM2_decant_blocked.png)

## The slip

Debris blocks 70 % of the decant inlet half-way between weekly visits.

## Today's routine

The crew sets the decant valve at each visit; they notice the flow is far below the table at the next pump session and book a clean-out.

## With the agent

DecantControl sees the flow far below what the valve position and pond level should give for 30 minutes, flags DECANT_BLOCKED and moves the outflow to the pumps.

## Why it matters

A blocked decant quietly stops the pond going down; the storm allowance is eaten before anyone looks.

## Numbers (same weather, same fault)

| | Manual routine | Agent | Same season, no slip (manual / agent) |
|---|---|---|---|
| Found after | decant blocked: 252.0 h | decant blocked: 0.5 h | – |
| Untreated release | 0 m³ | 0 m³ | 0 m³ / 0 m³ |
| Hours lowering faster than the slope limit | 0.0 | 0.0 | 0.0 / 0.0 |
| Hours above MOL | 0.0 | 0.0 | 0.0 / 0.0 |
| Hours with pore pressure above amber | 0.0 | 0.0 | 0.0 / 0.0 |
| Hours with the beach short of target | 0.0 | 0.0 | 23.0 / 0.0 |
| People's hours per week | 12.1 | 3.4 | 11.9 / 3.2 |

Once a slip is found, the engineer may order the pond lowered for the rest of the season. That can leave the routine run with fewer hours above MOL or of short beach than its season without the slip.

**Standard:** GISTM Req. 6.4 (OMS Manual: maintenance), 7.4 (TARPs); ICOLD Bulletin 121 (decant structures).

**A real case:** at Brumadinho (Brazil, 2019) a disconnected dewatering line went unnoticed at an idle dam. See its replay in [`docs/INCIDENTS.md`](../INCIDENTS.md).
