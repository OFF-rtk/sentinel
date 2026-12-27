#!/usr/bin/env bash
# Makes .env from .env.example, with a new random password for every "change-me".
# When .env is there already, it only adds the settings that are missing: the database was made with the passwords in it.
set -euo pipefail
cd "$(dirname "$0")/.."

umask 077 # only you can read the file

# Prints the settings of .env.example that .env doesn't have, with passwords filled in
missing_settings() {
  local line
  while IFS= read -r line; do
    if [[ $line =~ ^([A-Z_]+)= ]] && ! grep -q "^${BASH_REMATCH[1]}=" .env; then
      if [[ $line == *=change-me ]]; then
        line="${line%change-me}$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')"
      fi
      printf '%s\n' "$line"
    fi
  done <.env.example
}

if [ -e .env ]; then
  added="$(missing_settings)"
  if [ -z "$added" ]; then
    echo ".env already exists, nothing changed. The database was made with its passwords, so keep it." >&2
    exit 1
  fi
  [ -z "$(tail -c1 .env)" ] || echo >>.env # it didn't end with a new line
  printf '\n# Added later by scripts/create-env.sh\n%s\n' "$added" >>.env
  echo "Added to .env: $(cut -d= -f1 <<<"$added" | paste -sd' ')"
  exit 0
fi

while IFS= read -r line; do
  if [[ $line == *=change-me ]]; then
    line="${line%change-me}$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')"
  fi
  printf '%s\n' "$line"
done <.env.example >.env
echo "Made .env with new passwords. Git ignores it."
