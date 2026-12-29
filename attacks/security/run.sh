#!/usr/bin/env bash
# Runs every test and saves what it prints.   bash run.sh <new folder for the outputs>
# Took 26 minutes on our laptop. A failing test means that the hole is open. Needs SECTEST_STACK (see README.md).
# expected-failures.txt lists the tests that fail while their hole is open. A fix removes its line there.
set -uo pipefail
: "${SECTEST_STACK:?set it to the folder of the copy}"
out="$(realpath -m "${1:?a new folder for the outputs}")"
cd "$(dirname "$0")"
[ ! -e "$out" ] || { echo "$out exists already" >&2; exit 1; }
mkdir -p "$out"
for test in $(ls test_*.py | grep -v size) test_priv22_25_30_size.py; do # the size tests last: they can stop the copy
  python3 -B "$test" >"$out/${test%.py}.txt" 2>&1
  sed -i "s#$PWD/##g; s#$SECTEST_STACK#<the copy>#g" "$out/${test%.py}.txt" # no private folder names in the outputs
  echo "$test: $(grep -E '^(OK|FAILED)' "$out/${test%.py}.txt" || echo 'did not finish')"
  diff <(grep "^$test " expected-failures.txt | sort) <(sed -nE "s/^(FAIL|ERROR): (test_[a-z0-9_]+) .*/$test \2/p" "$out/${test%.py}.txt" | sort) |
    sed -nE 's/^< [^ ]+ /    CHANGED, passes now: /p; s/^> [^ ]+ /    CHANGED, fails now: /p'
done
