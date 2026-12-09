#!/bin/sh
# Vraag C32/C38: size van de runblok-nul met maandstratificatie. De floodreeks
# wordt 1 tot 14 hele jaren verschoven t.o.v. de droogtereeks (seizoen, duur en
# clustering blijven, de koppeling breekt); aandeel p < 0,05 hoort rond 0,05.
# Zelfde instellingen als de size-meting van de hoofdnul (500 simulaties,
# 800 sweeps), exact floodniveau. Mild in vier delen, matig en zwaar in twee.
# Hervatbaar op manifest.
# Gebruik: sh scripts/62_run_size_month_block.sh [parallel, standaard 8]
P=${1:-8}
OUT=results/2026-12-09_size_month_runblock
mkdir -p $OUT/logs
for J in 0.5:0:12 0.5:12:24 0.5:24:36 0.5:36:48 1.0:0:24 1.0:24:48 1.5:0:24 1.5:24:48; do echo "$J"; done | xargs -n 1 -P $P sh -c '
  LV=${0%%:*}; R=${0#*:}; A=${R%%:*}; B=${R#*:}; OUT=results/2026-12-09_size_month_runblock
  case $LV in 0.5) FQX=0.6914624612740131;; 1.0) FQX=0.8413447460685429;; 1.5) FQX=0.9331927987311419;; esac
  TAGN=$( [ "$LV" = "1.0" ] && echo "" || echo "_sri${LV}" )
  [ -f $OUT/manifest_shift_month_block${TAGN}_l${A}-${B}.yaml ] && exit 0
  VARIANT=shift SHIFT_NULL=block SHIFT_SEASON=month SAMPLER=mcmc MCMC_SWEEPS=800 NSIM=500 ST=$LV FQ=$FQX \
    LOC_RANGE=$A:$B OUT=$OUT OMP_NUM_THREADS=1 \
    uv run --frozen python scripts/48_coauthor_checks.py > $OUT/logs/size_month_sri${LV}_l${A}-${B}.log 2>&1
'
echo "size maandnul klaar: $(ls $OUT/manifest_*.yaml 2>/dev/null | wc -l) van 8 delen"
