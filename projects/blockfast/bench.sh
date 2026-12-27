#!/bin/bash
# bench.sh <recordings dir>: time the three reference scenes
for a in "tapA 10-25" "tapB 450-465" "tapB 530-545"; do set -- $a $1; echo "== $a"; target/release/blockfast ${D:-.}/$1 $2 ${D:-.}/rs/p.mp4 --stats; done
