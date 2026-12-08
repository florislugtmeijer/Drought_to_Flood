# What changed between R1 and R2

For each change: what the submitted version (R1) did, what R2 does, why, and
the effect on the reported numbers. The R1 computation is in `notebooks/`;
every R2 number comes from `scripts/` (see `README.md`). Internal numbering of
the review tasks is omitted here.

## 1. Event detection: the end of one-week events

**R1.** The end-of-event detection required the candidate week to lie strictly
after the start week. For an event of exactly one week the only correct week
was thereby excluded and the end was placed at the next gap further on. One
third of the droughts last one week.

**R2.** The end of an event is the last week of the event, also for one-week
events (`src/dtf/pipeline.py`, `extract_events`). Verified exhaustively over
all 1,024 patterns of ten weeks: 0 deviations in start, end and duration. Two
consequences in the same function: the duration is now a count of weeks (an
event of one week has duration 1, not 0), and the discharge peak after an
event is taken strictly after its last week (four weekly values, not five).

**Why.** The end week is the anchor of the coincidence window. For one-week
droughts the window was (t+1, t+5] instead of (t, t+4], missing the first week
after the drought and taking a fifth week instead.

**Effect.** Drought and flood counts unchanged. Matches +15.5% (4,764 to 5,503
over the 96 location-periods at the R1 null and the milder definition). Under
the R1 null the pooled ratio went from 1.59 to 1.82 in period 1 and from 1.55
to 1.81 in period 2. The copula input changes through the duration and the
peak window (see 4).

## 2. The null hypothesis of the Monte Carlo test

**R1.** Simulated flood onsets were placed uniformly over all weeks of the
period, also within droughts.

**R2.** Stratified permutation null (`scripts/36`, `scripts/37`): simulated
onsets are placed only on weeks where an onset can occur (weeks outside a
drought that are not preceded by a flood week), and the observed number of
onsets that fall within drought weeks is kept. 10,000 simulations per location
and period, fixed seed per location. The analytical Poisson p-value is kept in
Table 3 next to the Monte Carlo p-value; the text explains why they differ.

**Why.** Drought and flood labels come from the same discharge series, so a
flood can hardly start inside a drought by construction. A uniform null expects
too few coincidences and reports this definitional effect as dependence: at
the milder definition a flood starts in one of twenty drought weeks against two
of three non-drought weeks, and 71% of the matches fall in the first week after
a drought.

**Effect.** At the milder definition (SRI −0.5, flood quantile 0.6915) the
pooled ratio of observed to expected coincidences goes from 1.81 to 1.25 and
the number of significant location-periods from 92 to 80 of 96. At the main
definition (see 3) the pooled ratio is 1.26 under the uniform null and 1.07
under the stratified null, with 20 of 96 significant.

## 3. The event definition of the ECA, as described and as computed

**R1.** The methods section described droughts at SRI < −0.5 and floods above
the 69th percentile, while Table 3 had been computed with SRI < −1 and the
84.1st percentile (`docs/reproducibility-check.md`).

**R2.** The ECA uses SRI < −1 with the flood quantile 0.8413, the definition
that was computed, which follows the standard SPI classification of moderate
drought (McKee et al., 1993). The copula analysis keeps SRI < −0.5 with the
0.6915 quantile, as in R1, because it needs more events to estimate a
dependence structure and because at −1 the minor and major categories
coincide. The difference is stated in Section 2.3. The sensitivity of the ECA
result to both thresholds is in Appendix F (`scripts/37`, `scripts/43`).

**Effect.** Table 3 at the main definition: 13 and 17 of 48 locations
significant under the Poisson test, 10 and 10 under the stratified null;
pooled ratio 1.07. Under milder definitions the association is widespread
(pooled ratio 1.2 to 1.3, up to 44 of 48 locations) and for the most extreme
floods it is absent. Figure 4 now shows only the locations significant under
the stratified null.

## 4. The copula side

**R1.** (a) The conditional curve was read at the rank of the post-drought
peak while the unconditional curve was on the discharge-quantile scale; the
marginal CDF of the flood variable, F_Y, was fitted but not applied. (b) The
flood window after a drought included the last drought week (five weekly
values). (c) Mean severity divided by end minus start, one week short. (d) The
drought marginal was empirical while the text described parametric marginals.
(e) No random seed.

**R2.** (a) Curves are read at F_Y(q), so both curves are on the quantile
scale (`src/dtf/copula.py`, `fit_copula`, `axis="quantile"`). (b) Four weeks
strictly after the drought. (c) Duration counted in weeks. (d) Parametric
marginals by maximum likelihood, as described. (e) Seeds per location and
period, `SeedSequence(42).spawn(96)`.

**Why.** (a) to (c) are corrections of the code to what the text describes;
(d) follows the text; (e) makes the draws reproducible.

**Effect.** At the 0.6915 quantile the median transition probability after a
minor drought goes from 0.274 to 0.775; the gap to the unconditional curve
from −0.422 to +0.057; the number of cells where the conditional curve lies
below the unconditional one from 188 to 33 of 192. The comparison of minor
against major droughts is unaffected by (a), since both were already on the
same scale. Four passages in Section 3 that compared the two curves change
sign. The selected copula family changes in about a third of the cells
through (b) and (c).

## 5. New: uncertainty and dependence tests on the copula side

**R2 adds.** 95% bootstrap intervals for every transition curve (2,000
resamples of the drought events, with re-estimation of the marginals and
re-selection of the family in each resample; `scripts/22`), a decomposition of
the difference to the unconditional curve into a marginal and a copula part,
and four dependence tests per cell (Kendall's tau, Hoeffding's D, a permutation
test on the copula fit and one on the copula part at 0.6915; `scripts/25`).
Locations where a more severe drought raises the transition probability are
counted only where at least three of the four tests are significant at 5%
(`scripts/29`). The copula family per cell, the margin of the AIC choice and
the stability of the selection in the bootstrap are in Table E1
(`scripts/40`, `scripts/42`).

## 6. New tables and figures

- Table 4 / Table G1: per location and period, number of droughts, median
  duration, share followed by a flood, the share expected under the stratified
  null, their ratio, the Monte Carlo p-value, median lag and dominant season
  (`scripts/27_physical_results_table`, `scripts/45`).
- Appendix F: the sensitivity grid of the ECA over the drought threshold
  (0.25 to 1.5) and the flood quantile (0.60 to 0.95), under the stratified
  null, plus the map at SRI −1 with the flood quantile unchanged (Figure F2).
- Appendix D regenerated for all 48 locations with the bootstrap bands, one
  page per location with a heading (`scripts/47`).
- Figures 5 to 9 regenerated with the corrected curves and bootstrap bands
  (`scripts/41`); Figure 9 (Vistula, Toruń) is new.

## 7. Text corrections without effect on the numbers

- The data start on 1 January 1995, not 1994.
- The number of Monte Carlo simulations (10,000) and the seeds are now stated.
- Period 2 runs from 2 January 2010 (index 5480) to 31 December 2024, one day
  shorter than period 1; moving the split by one day changes no count and no
  p-value to four decimals, so it was left as computed.
- The quantile reference of the flood threshold is the daily discharge of the
  period itself (daily values, per period), for both parts, as in R1; the
  alternative references were examined (`scripts/07`, `scripts/08`,
  `scripts/28_copula_quantile_reference`) and the choice is now stated in
  Section 2.3.
- Formula (1) and Appendix A now give the coincidence condition as it is
  computed: 0 < t_j^F − t_i^{D,end} ≤ ΔT, with the end of the drought as the
  anchor. Appendix A describes the stratified null and the 10,000 simulations.

# What changed after R2, in the co-author review (R3)

Same format: what R2 did, what R3 does, why, and the effect on the reported
numbers. The code for these changes is not yet on the main branch; it follows
with the resubmission. Table and figure numbers are those of the revised
manuscript (Table 2 definitions, Table 3 variables, Table 4 ECA).

## 8. The null hypothesis of the Monte Carlo test: run-block null

**R2.** Stratified permutation null (see 2): simulated flood onsets were
placed one by one on the weeks where an onset can occur.

**R3.** Run-block null: in each simulation the observed flood runs are
relocated as blocks of their own duration. Blocks do not overlap, onsets
observed in a drought week go to a drought week and all others to a week
outside a drought, and the droughts stay fixed. The null distribution is
sampled with Metropolis chains, 5,000 per location and period, with a fixed
seed. Table 4 gives the one-sided Monte Carlo p-values; the analytical Poisson
p-values move to Appendix F.

**Why.** A co-author asked whether the stratified permutation resolves the
dependence between the two event series. It does not fully: it places an onset
without the flood run that follows it, and so expects too few coincidences. On
series that are independent by construction (the flood series shifted
circularly by 1 to 14 whole years against the drought series) the stratified
null rejects in 19.9% of the cases at the 5% level (moderate level). The
run-block null rejects in 8.9%, 7.4% and 6.2% at the mild, moderate and severe
level, against 23.5%, 12.1% and 5.6% for the uniform relocation of R1. The
test is still slightly liberal; the text reports these rates and keeps the
nominal 5% level.

**Effect.** At the moderate level (SRI −1, the main definition of R2) the
number of significant location-periods goes from 20 to 3 of 96, all three in
period 2, and the pooled ratio of observed to expected coincidences from 1.07
to 0.87 (period 1) and 0.92 (period 2). At the mild level 13 and 11 of the 48
locations are significant in the two periods (pooled ratio 1.05 and 1.03),
concentrated on the Douro, the Ebro and the Po. At the severe level none is
significant and the pooled ratio is 0.60 in both periods.

## 9. One set of three drought levels for both parts

**R2.** The ECA used SRI < −1 with the flood quantile 0.8413; the copula
analysis used SRI < −0.5 with 0.6915 and compared a minor and a major drought
class. The major class often held one drought or none.

**R3.** Both parts use three levels, defined once in Table 2: mild (SRI <
−0.5, flood quantile 0.6915), moderate (SRI < −1, 0.8413) and severe (SRI <
−1.5, 0.9332). The ECA is reported at all three. The copula is fitted on the
droughts of the mild level and conditioned on the three levels: any drought
(mild), drought peak ≥ 1 or mean severity ≥ 0.35 (moderate), drought peak ≥
1.5 or mean severity ≥ 0.65 (severe). A severe curve is shown only where at
least five droughts reach that level.

**Why.** A co-author pointed out that the major-drought curves rested on one
drought or none and were mostly an extrapolation of the fitted copula, and
that the two parts of the analysis used different definitions.

**Effect.** The severe level holds a median of 14 (drought peak) and 13 (mean
severity) droughts per location and period, against 2 and 1 for the major
class of R2; 21 of the 190 combinations have fewer than five and show no
severe curve. At the flood threshold the transition probability at the
moderate level lies above the unconditional one by a median of 0.060, positive
in 138 of 190 combinations. With the moderate level as reference, the
criterion of 5 (at least three of four dependence tests significant) gives 1,
1, 2 and 5 locations with an increase and 2, 1, 0 and 0 with a decrease
(period 1 drought peak, period 1 mean severity, period 2 drought peak, period
2 mean severity). The statements about dependence rest on the four tests over
all droughts, not on the severe curve.

## 10. Tables and figures

- Table 2 is new: the three levels with the observed and nominal share of
  weeks beyond each threshold. 44.6%, 26.2% and 12.8% of the weeks lie above
  the flood threshold at the mild, moderate and severe level, so the text now
  calls the exceedances high-flow events and keeps "flood" elsewhere for
  continuity. The SRI is well calibrated at −1 (15.1% of the weeks against a
  nominal 15.9%) and less so at −0.5 (35.8% against 30.9%).
- Table 3: Maximum Discharge Peak is expressed as a quantile, as it is
  computed and as Section 2.4.2 describes it, not in m3/s. Section 2.3 states
  that the copula analysis uses Drought Peak, Mean Severity and Maximum
  Discharge Peak.
- Table 4: one-sided Monte Carlo p-values under the run-block null at the
  three levels, per location and period.
- Figure 1 is redrawn: the two methods stand next to each other (the copula
  analysis runs at all locations and is not conditional on a significant ECA
  result), with the three levels and the three variables of the copula
  analysis.
- Figure 4: ratio of observed to expected coincidences at the three levels
  and the two periods, with a marked edge where the one-sided p-value is below
  0.05.
- Figures 5 to 9: three curves (mild, moderate, severe) with 95% bootstrap
  bands, the unconditional curve, and in the panel titles the number of
  droughts, the number of severe droughts, Kendall's tau and the number of
  significant tests. The band of the mild curve needs no new bootstrap: the
  bootstrap of 5 already resamples 1 − F_Y per replicate.

## 11. Checks asked for by the co-authors, without effect on the numbers

- Bootstrap and serial dependence: a block bootstrap gives the same interval
  width as the simple bootstrap (median ratio 1.01, range 0.96 to 1.08 over
  the 190 combinations), and consecutive droughts hardly correlate (median
  lag-1 correlation 0.07). The simple bootstrap is kept; the limitations call
  the intervals a lower bound.
- The weeks after a drought are modestly wetter than an arbitrary window: the
  95% interval of the marginal part lies above zero in 22 of 95
  location-periods and below zero in 7.

## 12. Not yet final

The sensitivity grid of the ECA over the drought and flood thresholds, the
coincidence windows of 1, 2, 3 and 6 weeks and a month-stratified variant are
being recomputed under the run-block null. Appendix F and the corresponding
sentences follow when these runs are complete. Appendix A will give the formal
definition of the run-block null.
