#!/bin/sh
# Gevoeligheidsraster van de ECA onder de runblok-nul (Appendix F, R4-01), 7 december 2026.
# Elke cel is een run van script 48 (VARIANT=block, Metropolis-sampler, 5000 simulaties,
# 1200 sweeps), zoals de productieruns van Tabel 3. Droogtedrempels 0,25 tot 1,5,
# floodniveaus 0,60, Phi(0,5), 0,80, Phi(1), 0,90, Phi(1,5), 0,95. De drie gespiegelde cellen
# (0,5/Phi(0,5), 1/Phi(1), 1,5/Phi(1,5)) bestaan al in results/2026-11-26_coauthor_checks/
# (block_sri0.5_mcmc_exact, block_mcmc, block_sri1.5_fq0.9332_mcmc_exact) en worden overgeslagen.
# Cellen met een bestaand manifest worden overgeslagen, dus het script kan hervat worden.
# Draaien vanuit de repo-root: sh scripts/57_run_sensitivity_grid_block.sh [aantal parallel, default 8]
OUT=results/2026-12-07_sensitivity_grid_runblock
P=${1:-8}
mkdir -p $OUT/logs
for ST in 0.5 0.25 0.75 1.0 1.5; do
  for FQ in 0.6000 0.6915 0.8000 0.8413 0.9000 0.9332 0.9500; do
    case "$ST-$FQ" in 0.5-0.6915|1.0-0.8413|1.5-0.9332) continue;; esac
    echo "$ST $FQ"
  done
done | xargs -P $P -L 1 sh -c '
  ST=$0; FQ=$1; OUT=results/2026-12-07_sensitivity_grid_runblock
  case $FQ in 0.6915) FQX=0.6914624612740131;; 0.8413) FQX=0.8413447460685429;; 0.9332) FQX=0.9331927987311419;; *) FQX=$FQ;; esac
  TAGN=$( [ "$ST" = "1.0" ] && echo "" || echo "_sri${ST}" )
  [ -f $OUT/manifest_block${TAGN}_fq${FQ}_mcmc.yaml ] && exit 0
  TAGV=_fq${FQ}_mcmc
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VARIANT=block SAMPLER=mcmc MCMC_SWEEPS=1200 NSIM=5000 \
    ST=$ST FQ=$FQX TAG=$TAGV OUT=$OUT uv run --frozen python scripts/48_coauthor_checks.py \
    > $OUT/logs/sri${ST}_fq${FQ}.log 2>&1'
echo "raster klaar: $(ls $OUT/manifest_*.yaml | wc -l) cellen"
