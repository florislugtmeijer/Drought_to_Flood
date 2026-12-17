#!/bin/sh
# Vraag C32 (co-auteur): runblok-nul met maandstratificatie (elk blok blijft in de
# kalendermaand van zijn waargenomen start), drie niveaus, venster 4 weken.
# Zelfde instellingen als de productierun. Hervatbaar op manifest.
# Gebruik: sh scripts/59_run_season_block.sh [parallel, standaard 1]
P=${1:-1}
OUT=results/2026-12-08_season_runblock
mkdir -p $OUT/logs
for LV in 1.5 1.0 0.5; do echo "$LV"; done | xargs -n 1 -P $P sh -c '
  LV=$0; OUT=results/2026-12-08_season_runblock
  case $LV in 0.5) FQX=0.6914624612740131;; 1.0) FQX=0.8413447460685429;; 1.5) FQX=0.9331927987311419;; esac
  TAGN=$( [ "$LV" = "1.0" ] && echo "" || echo "_sri${LV}" )
  [ -f $OUT/manifest_block_month${TAGN}_mcmc.yaml ] && exit 0
  BLOCK_SEASON=month VARIANT=block SAMPLER=mcmc MCMC_SWEEPS=1200 NSIM=5000 ST=$LV FQ=$FQX TAG=_mcmc OUT=$OUT OMP_NUM_THREADS=1 \
    uv run --frozen python scripts/48_coauthor_checks.py > $OUT/logs/month_sri${LV}.log 2>&1
'
echo "seizoen klaar: $(ls $OUT/manifest_*.yaml 2>/dev/null | wc -l) cellen"
