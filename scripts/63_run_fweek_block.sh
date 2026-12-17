#!/bin/sh
# Vraag Floris 9 december (bij C32/C38): de runblok-nul met floods per kalenderweek
# gestandaardiseerd (FLOOD_REF=week, Gringorten op het weekmaximum), drie niveaus,
# venster 4 weken. Zelfde instellingen als de productierun (5000 simulaties, 1200
# sweeps). Elk niveau in vier delen. Hervatbaar op manifest.
# Gebruik: sh scripts/63_run_fweek_block.sh [parallel, standaard 10]
P=${1:-10}
OUT=results/2026-12-09_fweek_runblock
mkdir -p $OUT/logs
for LV in 0.5 1.0 1.5; do for R in 0:12 12:24 24:36 36:48; do echo "$LV:$R"; done; done | xargs -n 1 -P $P sh -c '
  LV=${0%%:*}; R=${0#*:}; A=${R%%:*}; B=${R#*:}; OUT=results/2026-12-09_fweek_runblock
  case $LV in 0.5) FQX=0.6914624612740131;; 1.0) FQX=0.8413447460685429;; 1.5) FQX=0.9331927987311419;; esac
  TAGN=$( [ "$LV" = "1.0" ] && echo "" || echo "_sri${LV}" )
  [ -f $OUT/manifest_block${TAGN}_fweek_mcmc_l${A}-${B}.yaml ] && exit 0
  FLOOD_REF=week VARIANT=block SAMPLER=mcmc MCMC_SWEEPS=1200 NSIM=5000 ST=$LV FQ=$FQX TAG=_mcmc \
    LOC_RANGE=$A:$B OUT=$OUT OMP_NUM_THREADS=1 \
    uv run --frozen python scripts/48_coauthor_checks.py > $OUT/logs/fweek_sri${LV}_l${A}-${B}.log 2>&1
'
echo "fweek klaar: $(ls $OUT/manifest_*.yaml 2>/dev/null | wc -l) van 12 delen"
