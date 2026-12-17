#!/bin/sh
# Vraag C31 (co-auteur): coïncidentievenster 1, 2, 3 en 6 weken onder de runblok-nul,
# op de drie niveaus (mild, moderate, severe), 12 cellen. Zelfde instellingen als de
# productierun (mcmc, 1200 sweeps, 5000 simulaties, exact floodniveau). Cellen met een
# bestaand manifest worden overgeslagen, dus het script kan hervat worden.
# Gebruik: sh scripts/58_run_window_block.sh [parallel, standaard 2]
P=${1:-2}
OUT=results/2026-12-08_window_runblock
mkdir -p $OUT/logs
for LV in 1.5 1.0 0.5; do
  for W in 1 2 3 6; do echo "$LV $W"; done
done | xargs -n 2 -P $P sh -c '
  LV=$0; W=$1; OUT=results/2026-12-08_window_runblock
  case $LV in 0.5) FQX=0.6914624612740131;; 1.0) FQX=0.8413447460685429;; 1.5) FQX=0.9331927987311419;; esac
  TAGN=$( [ "$LV" = "1.0" ] && echo "" || echo "_sri${LV}" )
  [ -f $OUT/manifest_block_w${W}${TAGN}_mcmc.yaml ] && exit 0
  VARIANT=block SAMPLER=mcmc MCMC_SWEEPS=1200 NSIM=5000 ST=$LV FQ=$FQX WINDOW=$W TAG=_mcmc OUT=$OUT OMP_NUM_THREADS=1 \
    uv run --frozen python scripts/48_coauthor_checks.py > $OUT/logs/w${W}_sri${LV}.log 2>&1
'
echo "vensters klaar: $(ls $OUT/manifest_*.yaml 2>/dev/null | wc -l) cellen"
