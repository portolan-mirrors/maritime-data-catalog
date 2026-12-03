#!/usr/bin/env bash
# Rebuild every built collection, then the icons, the root catalog and the gates.
# Builders download their own sources into sources/ (gitignored), so a fresh
# checkout rebuilds the whole catalog with this script.
#
# A builder that needs a credential reads it from the environment and stops the
# run with a message naming the variable when it is missing. Export it before
# this script; never write one into the repository (AGENTS.md). Known so far:
# GFW_API_TOKEN, for any Global Fishing Watch collection.
#
# ORDER names the builders that must run before the rest, in order, because a
# later builder reads an earlier one's GeoParquet. LAST names the derived
# products, which read the source collections and so run after all of them:
# derived/maritime-zones-lookup is built last of all (AGENTS.md "Built for the
# join"). The loop in between runs everything else in file-name order.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python}

# No builders yet: tools/collections/ is empty until the first source is built.
# Add an id here only when order matters; a builder with no dependency needs no
# entry and is picked up by the loop.
ORDER=()
LAST=(maritime-zones-lookup)

for id in ${ORDER[@]+"${ORDER[@]}"}; do
  f="tools/collections/build_${id}.py"; [ -f "$f" ] && "$PY" "$f"
done
for f in tools/collections/build_*.py; do
  [ -f "$f" ] || continue
  id=$(basename "$f" .py); id=${id#build_}
  [[ " ${ORDER[*]-} " == *" $id "* ]] && continue
  [[ " ${LAST[*]-} " == *" $id "* ]] && continue
  "$PY" "$f"
done
for id in ${LAST[@]+"${LAST[@]}"}; do
  f="tools/collections/build_${id}.py"; [ -f "$f" ] && "$PY" "$f"
done
"$PY" tools/icons.py
"$PY" tools/make_catalog.py
"$PY" tests/run_all.py
