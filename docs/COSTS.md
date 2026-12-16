# What it costs and when it pays back (planning estimates)

**Every cost below is a team planning estimate, not a quote.** EAE licence prices are not public; replace each
row with a quote from Schneider Electric and the site's integrator. The savings come from the model results in
this folder, which rest on the workload assumptions in `tsf/params.py` (`wk_*`), still to be validated with a
site's OMS manual.

## Costs per facility

Assumes the site already has level, piezometer and seepage instruments and a SCADA network (most GISTM sites
do). If it doesn't, instruments are extra and are not counted here.

| Item | One-off (US$) | Per year (US$) | Basis |
|---|---|---|---|
| EAE runtime licence and Soft dPAC | 10,000 – 30,000 | | estimate; to be quoted |
| Industrial PC or edge server (control zone) | 3,000 – 8,000 | | estimate |
| Integration and commissioning: I/O mapping, OPC UA, HMI, tuning limits with the engineer of record | 20,000 – 60,000 | | 200 – 400 engineer-hours at US$100 – 150/h |
| Weather forecast feed | | 0 – 3,000 | free tier to a commercial API or national service |
| Support and updates | | 2,000 – 6,000 | about 20 % of the licence per year |
| **Total** | **33,000 – 98,000** | **2,000 – 9,000** | |

## Savings per facility

| Source | Per year (US$) | Basis |
|---|---|---|
| Routine work no longer done by people | 22,000 – 57,000 | 9 – 11 fewer hours a week in the staffed stages (operation 25 → 14, care & maintenance 12 → 3, closure 19 → 10; `results/life/summary.md`), about 450 – 570 h a year, at US$50 – 100/h loaded |
| One untreated release avoided | 53,000 – 2,700,000 per event | e.g. the crew-away slip (CM1, 26,255 m³) at US$2 – 104/m³ (`tsf/damages.py`); not counted as a yearly saving because slips are rare |

## Payback

- **From routine work alone:** one-off cost ÷ (yearly saving − yearly cost) = **about 0.6 years at best, about
  7.5 years at worst** (US$33 k ÷ US$55 k/yr; US$98 k ÷ US$13 k/yr).
- **One avoided release** of the size the model shows for a single routine slip pays back the whole system on
  its own, at almost any point in the cost range.
- **Not counted:** fines and regulator action (Chinchorro's were about US$55 k), insurance, the value of the audit
  trail for GISTM conformance, and the post-closure stage, where the agent costs slightly more people-time
  (1.6 vs 1.4 h/week) but finds problems weeks sooner.
