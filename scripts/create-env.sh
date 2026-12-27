#!/usr/bin/env bash
# Makes .env from .env.example, with a new random password for every "change-me".
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -e .env ]; then
  echo ".env already exists, nothing changed. The database was made with its passwords, so keep it." >&2
  exit 1
fi

umask 077 # only you can read the file
while IFS= read -r line; do
  if [[ $line == *=change-me ]]; then
    line="${line%change-me}$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')"
  fi
  printf '%s\n' "$line"
done <.env.example >.env
echo "Made .env with new passwords. Git ignores it."
