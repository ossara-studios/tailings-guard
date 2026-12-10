# Why Atacama: what a tailings failure leaves behind

## The short version

When a tailings facility fails, the mine's waste does not stay on the mine. It ends up in the river, the town
and the sea. It stays there for generations, and the bill runs to billions. The Copiapó valley in Chile's
Atacama Region shows both halves of that story in one place:
- a coastline buried under mine waste;
- a desert storm that spread that waste back through a town;
- a region so short of water that its mines now pump desalinated seawater uphill.

The demo replays the real March 2015 Atacama storm against a tailings pond at Tierra Amarilla.

## Chañaral: a beach made of mine waste

- **The bay was buried.** From 1926 to 1974, about 150 million tonnes of copper tailings from the Potrerillos-El
  Salvador mines were sent down the Salado River into Chañaral Bay, with roughly 130 million more discharged
  nearby until 1989 [1].
- **The coast moved.** The tailings filled a stretch of beach about 1 km wide and 4.5 km long and pushed the
  shoreline out by about 1 km [1].
- **The people paid.** Studies found copper, cadmium, lead, zinc and arsenic on the town's beaches [1]. A 2025
  review of 34 studies reports toxic metals in street dust and in residents' urine, with concerns for
  children's breathing and adults' metabolic health [2].
- **The dumping only stopped in court.** In 1989 Chañaral's residents won a legal claim that forced the mine to
  stop depositing tailings in the bay [1]. The tailings were never removed: they remain where they were
  dumped and are still a source of heavy-metal contamination [3]. Recent proposals treat the beach as a deposit
  to be mined again for copper, not as something that can be cleaned [4].

Decades on, nobody has found a way to undo it. That is what "unfixable" looks like.

## March 2015: the desert floods and the waste moves again

- **The storm.** On 24-25 March 2015 a storm dropped 60-90 mm of rain on parts of the Atacama, the world's
  driest non-polar desert, in about two days [5][6]. The Open-Meteo reanalysis record the demo replays shows
  105 mm at Tierra Amarilla over those two days (`data/atacama_2015_demo.csv`).
- **The toll.** The floods killed 31 people, left 16 missing and displaced about 30,000 [7].
- **The waste moved again.** Mudflows hit Copiapó, Paipote, Tierra Amarilla and Chañaral, and part of the material
  came from tailings deposits [7][8]. In Chañaral, the floodwater eroded the old tailings beach and carried
  mine waste back into the town [7].

The Atacama Region holds a large share of Chile's tailings deposits, many of them old, unmonitored and close to
homes [8]. This was not a freak event that could not happen again. It is the region's design storm.

## The bill when a dam fails

| Failure | What it cost |
|---|---|
| Fundão dam, Mariana, Brazil (2015) | R$170 billion (about US$30 billion) reparation agreement with Samarco, Vale and BHP, signed October 2024 and ratified by Brazil's Supreme Court [9][10]. BHP still faces a separate damages claim in London [10]. |
| Córrego do Feijão dam, Brumadinho, Brazil (2019) | 270 deaths; US$7.03 billion settlement with Brazilian authorities [11] |
| Mount Polley, Canada (2014) | over C$70 million spent by the company on clean-up, plus about C$40 million borne by taxpayers [12][13] |

## Water: why the same region needs the water back

- **The valley's aquifer is overdrawn.** The Copiapó basin gets less than 30 mm of rain in a normal year, and its
  aquifer has been overexploited by agriculture and mining for decades [14][15].
- **Mines now import seawater.** The Candelaria mine beside Tierra Amarilla has run entirely on desalinated
  seawater since 2013: a 500 L/s plant at Caldera, pumped inland by pipeline [16].
- **Every cubic metre is expensive.** Water that sits in a tailings pond, evaporating, is water someone paid to
  desalinate and pump uphill.

## Why closed-loop control matters here

The same pond water drives both problems:
- too much of it, too close to the dam, when a storm arrives;
- too much of it lost to evaporation in a desert that has to import seawater.

Our system cannot change a dam's materials or undo what Chañaral already carries. What it can do is act on what
the engineers measure:
- draw the pond down before a forecast storm;
- keep water away from the dam wall;
- enforce the trigger levels automatically;
- call for inspections as the warning signs build;
- return more water to the plant.

It turns a monitoring system that raises alarms into one that acts, with a human approving every unusual move.
On a coast that is still paying for the last failure, that difference is the pitch.

## Sources

Where the primary paper's full text could not be opened (publisher access), the claim is taken from its
abstract or from reporting about it. Those entries are marked *(abstract/secondary)*. Check them against the
full paper before publishing.

1. Wisskirchen, C. & Dold, B., *Tailings deposition in Chañaral Bay, northern Chile* (ASRS conference paper).
   https://www.asrs.us/wp-content/uploads/2021/09/2480-Wisskirchen.pdf
2. *Environmental and Public Health Impacts of Mining Tailings in Chañaral, Chile: A Narrative Case-Based
   Review* (2025), Pontificia Universidad Católica de Chile. https://www.ing.uc.cl/publicaciones/environmental-and-public-health-impacts-of-mining-tailings-in-chanaral-chile-a-narrative-case-based-review/
3. *Submarine Tailings in Chile: A Review*, Metals 11(5):780 (2021). https://dx.doi.org/10.3390/met11050780
4. *Is legacy mining waste the new frontier in resource recovery?*, Mining Magazine (Playa Verde project).
   https://www.miningmagazine.com/environment/news-analysis/4538366/legacy-mining-waste-frontier-resource-recovery
5. Barrett, B. et al. (2016), *Extreme temperature and precipitation events in March 2015 in central and northern
   Chile*, JGR Atmospheres. https://repositorio.uchile.cl/bitstream/handle/2250/141644/Extreme-temperature-and-precipitation-events-in-March-2015.pdf
6. Bozkurt, D. et al. (2016), *Impact of Warmer Eastern Tropical Pacific SST on the March 2015 Atacama Floods*,
   Monthly Weather Review 144(11). https://journals.ametsoc.org/view/journals/mwre/144/11/mwr-d-16-0041.1.xml
7. Wilcox, A. C. et al. (2016), *An integrated analysis of the March 2015 Atacama floods*, Geophysical Research
   Letters. https://agupubs.onlinelibrary.wiley.com/doi/full/10.1002/2016GL069751 *(abstract/secondary)*
8. Falcón, M. F. et al. (2017), Copiapó flood and tailings, UCL Discovery.
   https://discovery-pp.ucl.ac.uk/id/eprint/1567006/ *(abstract/secondary)*
9. Agência Brasil (Nov 2024), *Supreme Court ratifies BRL 170B reparation deal for Mariana tragedy*.
   https://agenciabrasil.ebc.com.br/en/justica/noticia/2024-11/supreme-court-ratifies-brl-170b-reparation-deal-tragedy-mariana
10. Al Jazeera (Oct 2024), *Brazil seals $30bn compensation deal with BHP, Vale over 2015 dam collapse*.
    https://www.aljazeera.com/economy/2024/10/25/brazil-seals-30bn-compensation-deal-with-bhp-vale-over-2015-dam-collapse
11. Al Jazeera (2021), *Vale reaches $7bn settlement over deadly dam collapse in Brazil* (cited in the proposal).
12. The Globe and Mail, Mount Polley remediation spending.
    https://www.theglobeandmail.com/amp/news/british-columbia/bc-mine-to-resume-full-operations-two-years-after-tailings-pond-spill/article30586124/
13. The Narwhal, *Mount Polley mine: five things*. https://thenarwhal.ca/mount-polley-mine-five-things-explainer
14. CSIRO, *Situation in the Copiapó River Basin*. https://research.csiro.au/gestion-copiapo/en/situacion-en-la-cuenca-de-copiapo
15. Bitrán, Rivera & Villena (2011), *Water management problems in the Copiapó Basin*, OECD Global Forum on
    Environment. https://research.csiro.au/gestion-copiapo/wp-content/uploads/sites/216/2018/01/124-Water-management-problems-in-the-Copiapo-Basin...2011.pdf
16. Lundin Mining, *Responsible water management at Candelaria*.
    https://www.lundinmining.com/sustainability/stories/responsible-water-management-at-candelaria

Weather data: Open-Meteo.com historical weather API (ERA5 reanalysis, Copernicus), CC BY 4.0.
