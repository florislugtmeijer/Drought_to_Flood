"""Klassegrenzen van de copulakant (minor en major) voor beide droogtematen.

Besluit 4 van 2 december 2026 (CHANGELOG-methodology.md, entry 2026-12-01): elke klasse
krijgt een gelijk aandeel droogtes. Minor is ongeveer de helft, major ongeveer een zesde.
Voor de piek zijn dat de ECA-definities SRI -1 en -1,5. Voor de gemiddelde ernst de
drempels die hetzelfde aantal events tellen (scripts/53_copula_class_thresholds.py):
gemiddelde SRI -0,85 en -1,15. Mean severity is in Tabel 2 de cumulatieve afwijking
onder de drempel -0,5 gedeeld door de duur, dus die grenzen zijn 0,35 en 0,65 op de
schaal van de variabele.

COPULA_CLASSES=r2 geeft de grenzen van R1 en R2 (piek 1 en 2; mean severity 0,5 en 1,
dat is gemiddelde SRI -1,0 en -1,5), voor het reproduceren van de oude resultaten.
Standaard: r3.
"""
import os

PAIRS_R2 = {"drought_peak": [1, 2], "mean_drought_severity": [0.5, 1]}
PAIRS_R3 = {"drought_peak": [1, 1.5], "mean_drought_severity": [0.35, 0.65]}
CLASSES = os.environ.get("COPULA_CLASSES", "r3")
PAIRS = {"r2": PAIRS_R2, "r3": PAIRS_R3}[CLASSES]

# C45 (co-auteur), besluit 2 december 2026: de major-curve en de major-cijfers worden
# alleen getoond als de klasse minstens zoveel droogtes telt. Daaronder is de curve
# extrapolatie van het copulamodel. COPULA_K_MIN=0 tekent alles, zoals in R1 en R2.
K_MAJOR_MIN = int(os.environ.get("COPULA_K_MIN", 5))
