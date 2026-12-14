#!/bin/sh
# Runs every case of the study, four at a time, one thread each.
#   DATA=<root of a clone that has the models> OUT=<folder> sh prototypes/molecules/batch.sh
# spot and part are not tracked: spot comes from Keenan Crane's repository (bench/import_crane.py),
# part from bench/make_corpus.py.
DATA=${DATA:-.}
OUT=${OUT:-prototypes/molecules/out}
HERE=$(dirname "$0")
SPOT=$DATA/bench/corpus-large/crane/spot/spot/spot_triangulated.obj
PART=${PART:-$DATA/scratch/curves-port/part-tri.obj}
mkdir -p "$OUT"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
ulimit -S -v 32000000
cat <<CASES | xargs -P 4 -L 1 sh -c 'python3 '"$HERE"'/run.py "$@" --out '"$OUT"' > '"$OUT"'/$(echo "$@" | tr -c "a-zA-Z0-9\n" "_").log 2>&1' _
--case sphere --arms 4 --points 600
--case sphere --arms 6 --points 600
--case sphere --arms 0 --points 600
--case torus --arms 4 --points 800
--case torus --arms 6 --points 800
--case cube --arms 4 --points 600 --sharp 40
--case cube --arms 4 --points 600
--case cube --arms 6 --points 600 --sharp 40
--mesh $SPOT --name spot --arms 4 --points 1500
--mesh $SPOT --name spot --arms 6 --points 1500
--mesh $DATA/assets/ogre.obj --name ogre --arms 4 --points 2500
--mesh $DATA/assets/ogre.obj --name ogre --arms 4 --points 2500 --neighbours euclidean
--mesh $DATA/assets/ogre.obj --name ogre --arms 6 --points 2500
--mesh $PART --name part --arms 4 --points 1500 --sharp 40
--mesh $PART --name part --arms 4 --points 1500
--mesh $PART --name part --arms 6 --points 1500 --sharp 40
CASES
