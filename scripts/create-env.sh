#!/usr/bin/env bash
# Makes .env from .env.example, with a new random password for every "change-me".
# When .env is there already, it only adds what is missing, and an app key where that is empty. It never changes a password: the
# database was made with it.
# Everything is written to a new file first, which then takes the place of .env. So a full disk can't cost you your passwords.
set -euo pipefail
cd "$(dirname "$0")/.."

umask 077 # only you can read the files
new="$(mktemp .env.new.XXXXXX)"
trap 'rm -f "$new"' EXIT

random() { od -An -N24 -tx1 /dev/urandom | tr -d ' \n'; }

# Prints the settings of .env.example that .env doesn't have, with passwords filled in
missing_settings() {
  local line
  while IFS= read -r line; do
    if [[ $line =~ ^([A-Z_]+)= ]] && ! grep -q "^${BASH_REMATCH[1]}=" .env; then
      if [[ $line == *=change-me ]]; then line="${line%change-me}$(random)"; fi
      printf '%s\n' "$line"
    fi
  done <.env.example
}

# Prints the names of the passwords in .env with this value (a pattern)
passwords_that_are() {
  { grep -oE "^[A-Z_]+_PASSWORD=[[:space:]]*($1)[[:space:]]*\$" .env || true; } | cut -d= -f1 | paste -sd' '
}

if [ ! -e .env ]; then
  while IFS= read -r line; do
    if [[ $line == *=change-me ]]; then line="${line%change-me}$(random)"; fi
    printf '%s\n' "$line"
  done <.env.example >"$new"
  mv "$new" .env
  echo "Made .env with new passwords. Git ignores it."
  exit 0
fi

added="$(missing_settings)"
filled=""
no_key="^SENTINEL_APP_KEY=[[:space:]]*(\"\"|''|change-me)?[[:space:]]*\$"
while IFS= read -r line || [ -n "$line" ]; do
  if [[ $line =~ $no_key ]]; then
    line="SENTINEL_APP_KEY=$(random)"
    filled=1
  fi
  printf '%s\n' "$line"
done <.env >"$new"
if [ -n "$added" ]; then
  printf '\n# Added later by scripts/create-env.sh\n%s\n' "$added" >>"$new"
fi

if [ -n "$added$filled" ]; then
  mv "$new" .env
  if [ -n "$added" ]; then echo "Added to .env: $(cut -d= -f1 <<<"$added" | paste -sd' ')"; fi
  if [ -n "$filled" ]; then echo "Filled in .env: SENTINEL_APP_KEY"; fi
fi

known="$(passwords_that_are change-me)"
if [ -n "$known" ]; then
  echo "Warning: still change-me, which everyone can read in the repo: $known. Kept, because the database was made with it." >&2
fi
empty="$(passwords_that_are "\"\"|''|")"
if [ -n "$empty" ]; then
  echo "Empty in .env: $empty. Put back the password the database was made with; a new one would not fit it." >&2
  exit 1
fi
if [ -z "$added$filled" ]; then
  echo ".env already exists, nothing changed. The database was made with its passwords, so keep it." >&2
  exit 1
fi
