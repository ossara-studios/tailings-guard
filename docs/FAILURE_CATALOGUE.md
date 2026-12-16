# Routine-slips catalogue

Tailings dams rarely fail from events nobody could foresee. Most documented failures had warning signs that went unseen, or were seen and not acted on (UNEP / GRID-Arendal, *Mine Tailings Storage: Safety Is No Accident*, 2017). The standards (GISTM, ICOLD, a site's OMS manual and trigger-action plan) already say what to check. The gap is the time between checks, and the checks that slip.

Each entry below is an ordinary slip, run through the same model twice: once with today's manual routine, once with the agent. Numbers are from `python run_demo.py --life`. They are drafts for teammates to fit real stories to: swap in a real incident and keep the mechanism.

The last column is what the slip added under the manual routine beyond what it added under the agent, each measured against the same strategy's routine season with no slip.

| ID | Stage | Slip | Found after (routine → agent) | Extra harm under the routine |
|---|---|---|---|---|
| [OP1_spigot_blocked](stories/OP1_spigot_blocked.md) | Operation | A wall spigot blocks with coarse tailings. Nothing alarms: the slurry simply stops coming out there. | 8.0 h → 0.2 h | – |
| [OP2_spigots_not_rotated](stories/OP2_spigots_not_rotated.md) | Operation | The weekly spigot rotation is skipped for three weeks: the crew is busy with a plant shutdown. | – | 233 h of short beach |
| [OP3_sump_pump_fault](stories/OP3_sump_pump_fault.md) | Operation | The duty seepage sump pump fails at 21:00, after the evening check. | 11.0 h → 0.1 h | 605 m³ untreated release |
| [OP4_pressure_creep](stories/OP4_pressure_creep.md) | Operation | A toe drain slowly clogs. Wall pore pressure creeps up 0.25 kPa/day, well inside normal scatter on any one day. | 178.0 h → 101.9 h | – |
| [OP5_piping](stories/OP5_piping.md) | Operation | Internal erosion starts in the wall: seepage grows and turns cloudy. | 46.4 h → 19.7 h | 768 m³ untreated release |
| [CM1_crew_away](stories/CM1_crew_away.md) | Care & maintenance | Care & maintenance: the crew is away for 12 days. The sump pump fails on day 31 and a 70 mm storm arrives on day 35. | 264.0 h → 0.1 h | 26,255 m³ untreated release; 35 h of short beach |
| [CM2_decant_blocked](stories/CM2_decant_blocked.md) | Care & maintenance | Debris blocks 70 % of the decant inlet half-way between weekly visits. | 252.0 h → 0.5 h | – |
| [CL1_closure_pushed](stories/CL1_closure_pushed.md) | Closure | The closure schedule is pushed to 0.25 m/day to meet a date; the slope limit for the wet beach slopes is 0.15 m/day. | – | 41,485 m³ untreated release; 272 h over the slope limit |
| [CL2_storm_permit](stories/CL2_storm_permit.md) | Closure | A 120 mm storm during closure dewatering, with the treatment plant limited by a 30 000 m³/day discharge permit. | – | 48 h of short beach; 31 h above MOL |
| [PC1_pressure_trend](stories/PC1_pressure_trend.md) | Post-closure | Years after closure, a drain clogs. No one is on site; the next visit is quarterly. | 840.0 h → 105.9 h | 758 h with pore pressure above amber |
| [PC2_piping](stories/PC2_piping.md) | Post-closure | Internal erosion starts after closure, with no one on site. | 720.0 h → 31.1 h | 27,887 m³ untreated release |
| [PC3_spillway_debris](stories/PC3_spillway_debris.md) | Post-closure | Debris blocks the spillway after the quarterly visit; a 90 mm storm arrives 10 days later. | not found → 248.5 h | – |

Routine seasons and the full numbers: `results/life/summary.md`. Detection chart: `results/life/life_detection.png`.
