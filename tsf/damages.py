"""Projected environmental damages prevented, in two layers. Neither layer is a prediction.

Layer 1, measured: the untreated water each run releases (sump overflow, contingency-pond overflow,
overtopping), in m3, times a cost per m3 taken from real releases. The range is wide because real costs
are: from about US$2/m3 to about US$104/m3. We show both ends, never a single number.

Layer 2, at stake: for each real failure replayed in tsf/incidents.py, the trigger condition that came before
the real failure. When today's routine reproduces that trigger in the model and the agent does not, we list the
real incident's documented consequences as "at stake". This does not say the agent would have prevented the
failure. It says the condition that preceded it did not occur, or was reported in time, under the agent.
"""

# cost per m3 of contaminated water released (US$), from real releases. Arithmetic in each note.
UNIT_COST = {
    "low": dict(usd_m3=2.0, case="Mount Polley, Canada, 2014",
                note="about C$70 M clean-up (The Narwhal) for about 25 Mm3 of water and tailings released "
                     "(17 Mm3 of water + 7.9 Mm3 of tailings, ENR) = C$2.8/m3, about US$2/m3",
                src=["https://thenarwhal.ca/?p=57024",
                     "https://enr.com/articles/3661-canadians-evaluating-damages-from-massive-tailings-pond-failure"]),
    "high": dict(usd_m3=104.0, case="Piney Point, Florida, 2021",
                 note="US$85 M spent by the state on clean-up by March 2022 (Florida Museum timeline) after 215 "
                      "million gallons (814,000 m3) of process water were released to Tampa Bay = US$104/m3. That "
                      "spending also covered managing the water left on site under a court-appointed receiver "
                      "working toward closure (Florida DEP update), so it is an upper end: release response plus "
                      "site management, not the release alone",
                 src=["https://www.floridamuseum.ufl.edu/earth-systems/blog/a-timeline-of-the-piney-point-wastewater-disaster",
                      "https://floridadep.gov/sites/default/files/Piney%20Point%20Updates%20March%202022.pdf"]),
}
# for context only (not used in the range): what has been paid and claimed for the Sino-Metals release
SINO_CONTEXT = ("Sino-Metals had paid about US$0.59 M in compensation by September 2025 for about 50,000 m3 "
                "(US$12/m3; Inside Climate News); victims claim US$420 M in emergency compensation (Mining.com).")


def release_cost(m3):
    """(low, high) US$ for a release of m3."""
    return m3 * UNIT_COST["low"]["usd_m3"], m3 * UNIT_COST["high"]["usd_m3"]


def money(x):
    if x >= 1e9:
        return f"US${x / 1e9:.1f} bn"
    if x >= 1e6:
        return f"US${x / 1e6:.1f} M"
    if x >= 1e3:
        return f"US${x / 1e3:.0f} k"
    return f"US${x:.0f}"


def range_str(m3):
    lo, hi = release_cost(m3)
    return f"{money(lo)} to {money(hi)}" if m3 > 0 else "none"


# what each real failure cost (layer 2). Claims are marked as claims.
AT_STAKE = {
    "B1_brumadinho_2018": dict(
        items=["270 people killed (most of them Vale workers in the canteen and offices below the dam)",
               "US$7.0 bn (R$37.7 bn) global settlement with the state of Minas Gerais, February 2021",
               "US$19 bn of Vale's market value lost in one day",
               "9.7 Mm3 of tailings released; the Paraopeba river contaminated"],
        src=["https://www.aljazeera.com/economy/2021/2/4/vale-reaches-7bn-settlement-over-deadly-dam-collapse-in-brazil",
             "https://www.mining.com/web/vale-stock-plunges-brazil-disaster-19b-market-cap-erased/",
             "https://damfailures.org/sites/default/files/wp-pdf/IR_Feijao-Dam.pdf"],
        usd=7.0e9),
    "Z1_sino_metals_2025": dict(
        items=["about 50,000 m3 of acidic effluent (pH 1.8-3.5 reported) into the Mwambashi and Kafue rivers",
               "fish killed at least 100 km downstream; crops and livestock lost",
               "water supply to Kitwe (about 500,000-700,000 people) shut off",
               "US$0.59 M compensation paid by September 2025; US$420 M emergency compensation claimed "
               "(a claim, not a judgment)"],
        src=["https://en.wikipedia.org/wiki/2025_Sino-Metals_Leach_Zambia_dam_disaster",
             "https://www.dailymaverick.co.za/article/2025-03-04-chambishi-tailings-failure-a-canary-in-zambias-copperbelt",
             "https://insideclimatenews.org/news/04092025/china-sino-metals-zambia-toxic-spill/",
             "https://www.mining.com/web/chinese-firm-faces-420-million-zambia-mine-spill-damages-claims/"],
        usd=420e6),
    "C1_chinchorro_2024": dict(
        items=["dam wall eroded by overtopping; tailings and contaminated water in the El Maqui and Rincon del "
               "Chinchorro ravines and the La Ligua river",
               "thickened tailings: little tailings left the dam (Landslide Blog)",
               "regulator orders within 24 h, five SMA charges (2025), DGA fines of more than CLP 51 M "
               "(about US$55 k); runoff reached the ravine again in July 2026"],
        src=["https://eos.org/thelandslideblog/the-13-june-2024-tailings-dam-failure-at-the-chinchorro-tsf-at-penablanca-in-chile",
             "https://www.reporteminero.cl/noticia/noticias/2025/06/multa-minera-las-cenizas-por-contaminacion-del-rio-ligua",
             "https://www.reporteminero.cl/noticia/noticias/2025/07/sma-formula-cinco-cargos-contra-minera-las-cenizas"],
        usd=55e3),
}
