#!/usr/bin/env bash
# Exports the bevelled parts again without bevels, so the viewer can switch bevels off. Usage: sharp.sh <out.glb>
set -euo pipefail
cd "$(dirname "$0")"
{ grep -E '^(units|pi2|_pond|_paver|paver_a|paver_b|floor|step|_post|posts|lintel|_slat|counter_slats|counter_top|sign_board|sign_frame|open_board|bench|planters) ?(=|\()' shop.sculta | sed -E 's/ \| bevel\([^)]*\)//g'; } > "${TMPDIR:-/tmp}/sharp.sculta"
sculta eval --strict --scene --out "$1" "${TMPDIR:-/tmp}/sharp.sculta" | head -1
