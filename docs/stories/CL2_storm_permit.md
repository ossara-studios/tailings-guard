# CL2_storm_permit

**Stage:** Closure. **Run:** 120 mm storm during dewatering: contingency pond vs discharge permit.

![CL2_storm_permit](../../results/life/CL2_storm_permit.png)

## The slip

A 120 mm storm during closure dewatering, with the treatment plant limited by a 30 000 m³/day discharge permit.

## Today's routine

The crew re-sets the outflow once a day at the manual's rate. Between visits the flows cannot follow the pond, so the level overshoots the slope limit after each adjustment and the storm water stays above MOL longer. Treatment runs at the permit, so nothing is released untreated.

## With the agent

TreatmentControl holds discharge at the permit; LifecycleManager lowers the pond at 90 % of the slope limit until it is back under MOL, adjusting every 5 minutes.

## Why it matters

Both stay inside the permit here; the difference is how long the storm allowance is used up and how hard the wet slopes are drawn down. Closure is when that margin is thinnest.

## Numbers (same weather, same fault)

| | Manual routine | Agent | Same season, no slip (manual / agent) |
|---|---|---|---|
| Found after | – | – | – |
| Untreated release | 0 m³ | 0 m³ | 0 m³ / 0 m³ |
| Hours lowering faster than the slope limit | 85.6 | 22.7 | 72.0 / 3.9 |
| Hours above MOL | 462.5 | 355.5 | 244.2 / 165.8 |
| Hours with pore pressure above amber | 0.0 | 0.0 | 0.0 / 0.0 |
| Hours with the beach short of target | 48.5 | 0.0 | 0.0 / 0.0 |
| People's hours per week | 18.6 | 10.3 | 18.6 / 10.0 |

Once a slip is found, the engineer may order the pond lowered for the rest of the season. That can leave the routine run with fewer hours above MOL or of short beach than its season without the slip.

**Standard:** GISTM Req. 6.1 (operate to the design intent, including closure); site discharge licence.

*Draft card. Fit a real incident to it: keep the mechanism, replace the narrative.*
