#!/usr/bin/env bash
# Removes the isolated copy: its containers, volumes, images and folder.   bash cleanup.sh <folder of the copy>
set -euo pipefail
copy="$(realpath "${1:?the folder of the copy}")"
cd "$copy"
grep -qxE 'name: sentinel-sectest(-[a-z0-9]+)?' compose.yaml || { echo "This is not the test copy" >&2; exit 1; }
unset COMPOSE_FILE
project="$(sed -n 's/^name: //p' compose.yaml)" # passed on with -p: COMPOSE_PROJECT_NAME in your shell would win over the file
docker compose -p "$project" --profile '*' down --volumes --remove-orphans
images="$(docker compose -p "$project" config --images | grep '^sectest-' | sort -u)"
[ -z "$images" ] || docker image rm $images
cd /
rm -rf -- "$copy"
