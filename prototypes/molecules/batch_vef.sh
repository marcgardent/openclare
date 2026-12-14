#!/bin/sh
# Runs every case of the vertices -> edges -> faces study, four at a time, one thread each.
#   DATA=<root of a clone that has the models> OUT=<folder> sh prototypes/molecules/batch_vef.sh
# spot and part are not tracked: spot comes from Keenan Crane's repository (bench/import_crane.py),
# part from bench/make_corpus.py.
DATA=${DATA:-.}
OUT=${OUT:-prototypes/molecules/out-vef}
HERE=$(dirname "$0")
# LAYOUT="--layout adaptive --patch-atoms 250" for patches as large as the surface allows
LAYOUT=${LAYOUT:-}
SPOT=$DATA/bench/corpus-large/crane/spot/spot/spot_triangulated.obj
PART=${PART:-$DATA/scratch/curves-port/part-tri.obj}
mkdir -p "$OUT"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
ulimit -S -v 32000000
cat <<CASES | xargs -P 4 -L 1 sh -c 'python3 '"$HERE"'/run_vef.py "$@" --out '"$OUT"' > '"$OUT"'/$(echo "$@" | tr -c "a-zA-Z0-9\n" "_").log 2>&1' _
--mesh $DATA/assets/ogre.obj --name ogre --points 2500 $LAYOUT
--mesh $SPOT --name spot --points 1500 $LAYOUT
--mesh $PART --name part --points 1500 --sharp 40 $LAYOUT
--case sphere --points 600 $LAYOUT
--case torus --points 800 $LAYOUT
--case cube --points 600 --sharp 40 --patch-atoms 100 $LAYOUT
--case hairpin --points 1500 $LAYOUT
--mesh $DATA/assets/suzanne.obj --name suzanne --points 1500 $LAYOUT
CASES
