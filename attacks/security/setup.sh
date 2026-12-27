#!/usr/bin/env bash
# Builds an isolated copy of Sentinel to attack: own folder, own Docker project, own ports, own images.
#   bash setup.sh <the Sentinel repo> <new folder for the copy>
# It never uses the normal stack's name ("sentinel"), ports, volumes or images.
set -euo pipefail
repo="$(realpath "${1:?the Sentinel repo}")"
copy="$(realpath -m "${2:?a new folder for the copy}")"
project="${SECTEST_PROJECT:-sentinel-sectest}"
offset="${SECTEST_PORTS:-10000}" # added to every port of the normal stack
[[ $project =~ ^sentinel-sectest(-[a-z0-9]+)?$ ]] || { echo "SECTEST_PROJECT must be sentinel-sectest or sentinel-sectest-<name>" >&2; exit 1; }
[[ $offset =~ ^[1-9][0-9]{3,4}$ ]] || { echo "SECTEST_PORTS must be a number from 1000 on" >&2; exit 1; }
unset COMPOSE_PROJECT_NAME COMPOSE_FILE # they would win over what is set below
port() { echo $(($1 + offset)); }
commit="${SECTEST_COMMIT:-026b149}" # the version that was attacked; set another one to test a fix
[ ! -e "$copy" ] || { echo "$copy exists already" >&2; exit 1; }
if [ -n "$(docker ps -aq --filter label=com.docker.compose.project=$project)" ]; then
  echo "A test stack exists already. Remove it first: bash cleanup.sh <its folder>" >&2; exit 1
fi

git clone -q "$repo" "$copy"
cd "$copy"
git remote remove origin # nothing can be pushed from here
git checkout -q --detach "$commit"

# Everything that must differ from the normal stack, set before anything starts
sed -i -E "s/^name: sentinel\b.*/name: $project/
  s/image: sentinel-(engine|auditor|dashboard):local/image: ${project#sentinel-}-\1:$commit/
  s/127\.0\.0\.1:5433:/127.0.0.1:$(port 5433):/; s/127\.0\.0\.1:6380:/127.0.0.1:$(port 6380):/
  s/127\.0\.0\.1:8100:/127.0.0.1:$(port 8100):/; s/127\.0\.0\.1:8101:/127.0.0.1:$(port 8101):/
  s/127\.0\.0\.1:3100:/127.0.0.1:$(port 3100):/; s#http://(127\.0\.0\.1|localhost):3100#http://\1:$(port 3100)#" compose.yaml
sed -i "s/127\.0\.0\.1:5433/127.0.0.1:$(port 5433)/; s/127\.0\.0\.1:6380/127.0.0.1:$(port 6380)/" .env.example

config="$(docker compose --env-file .env.example config)"
grep -q "^name: $project$" <<<"$config" || { echo "The project name wasn't changed, stopping" >&2; exit 1; }
if grep -E 'published: "(5433|6380|8100|8101|3100)"|image: sentinel-' <<<"$config"; then
  echo "A port or image of the normal stack is left, stopping" >&2; exit 1
fi

# MaxMind's test file with invented places, so that travel can be tested. It is in the repo for the engine's own tests
places=engine/tests/assets/location/GeoLite2-City-Test.mmdb
[ ! -f "$places" ] || cp "$places" engine/assets/GeoLite2-City.mmdb

bash scripts/create-env.sh # new random passwords, in the copy's .env only
docker compose build engine auditor dashboard
# The auditor stays off: the tests start it themselves, with fixed answers instead of a language model
docker compose up -d --wait engine
docker compose up -d --wait --no-deps dashboard
echo "Ready. Now: export SECTEST_STACK=$copy"
