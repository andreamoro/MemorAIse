#!/usr/bin/env bash
# Updates the MemorAIse! server from its git repository, on Linux and macOS:
#
#   bash ~/MemorAIse/update.sh
#
# It gets the new version and prepares it, asks before it stops the service, backs up your data, replaces the files and starts the service again.
# If the new version doesn't start, or this is interrupted, the old version and its data come back.
# The repository's address is [update] repository in MemorAIse.toml. It is asked for once if it isn't there.
# For a private repository, git on this computer must be allowed to read it.

set -euo pipefail

FOLDER="${MEMORAISE_FOLDER:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
export MEMORAISE_FOLDER="$FOLDER"
OLD="$FOLDER/.update"           # the version from before, until the new one has proved that it starts
temp=""
[ -f "$FOLDER/setup.sh" ] || { echo "MemorAIse! is not installed in $FOLDER. Install it with setup.sh" >&2; exit 1; }
MEMORAISE_LIBRARY=1; . "$FOLDER/setup.sh"      # what both need is only there: the service, the questions and the list of files
fail() { stopped "Update stopped:" "$*"; exit 1; }

answers() {             # answers SECONDS: whether the server answers within that time
  local port at; at="$(nearest "$(host_in "$SETTINGS")")"; port="$(sed -n 's/^port = "\{0,1\}\([0-9]*\).*/\1/p' "$SETTINGS")"
  for _ in $(seq $(($1 * 2))); do
    if curl -fs --max-time 5 --noproxy "$at" -o /dev/null "http://$at:$port/connect.py"; then return 0; fi
    sleep 0.5
  done
  return 1
}
managed() { [ -n "$(service autostart)" ]; }
starts() {              # whether the installed version runs. Without a service manager it is started only to see that
  if managed; then answers 30; return; fi
  "$FOLDER/memoraise" serve >/dev/null 2>&1 &
  local server=$! result=0
  answers 30 && kill -0 $server 2>/dev/null || result=1
  kill $server 2>/dev/null || true; wait $server 2>/dev/null || true
  return $result
}

repository() {          # prints the address in the settings. Asks for it, and writes it there, if there is none
  local settings="$SETTINGS" address
  address="$(sed -n '/^\[update\]/,/^\[[^u]/s/^repository *= *"\([^"]*\)".*/\1/p' "$settings" | head -1)"
  if [ -z "$address" ]; then
    can_ask || fail "set the address of the git repository first, as repository under [update] in $settings"
    printf '\nAddress of the git repository [https://github.com/andreamoro/MemorAIse.git]: ' > /dev/tty
    read -r address < /dev/tty || fail "nothing was changed"
    address="${address:-https://github.com/andreamoro/MemorAIse.git}"
    case "$address" in ""|*[\"\\]*) fail "nothing was changed, because that is no address" ;; esac
    git ls-remote -- "$address" HEAD >/dev/null || fail "git can't read $address, so nothing was changed"
    if grep -q '^\[update\]' "$settings"; then
      awk -v line="repository = \"$address\"" '/^\[update\]/ {print; print line; inside=1; next} /^\[/ {inside=0} inside && /^repository *=/ {next} {print}' "$settings" > "$temp/toml"
    else { cat "$settings"; printf '\n[update]\nrepository = "%s"\n' "$address"; } > "$temp/toml"; fi
    cat "$temp/toml" > "$settings"
  fi
  printf '%s\n' "$address"
}

keep_old() {            # copies what an update replaces. The libraries are moved, so the new version gets its own
  local name database backup
  rm -rf "$OLD"; mkdir "$OLD"
  for name in $FILES memoraise; do
    case "$name" in agents/*|dashboard/*|docs/*) ;; *) [ ! -f "$FOLDER/$name" ] || cp -p "$FOLDER/$name" "$OLD/$name" ;; esac
  done
  cp -Rp "$FOLDER/agents" "$OLD/agents"
  for name in dashboard docs; do [ ! -d "$FOLDER/$name" ] || cp -Rp "$FOLDER/$name" "$OLD/$name"; done
  database="$(cd "$FOLDER" && .venv/bin/python -c 'import server; import sys; server.load_config(sys.argv[1]); print(server.cfg["storage"]["database"])' "$SETTINGS")"
  mkdir -p "$(dirname "$database")/backups"
  backup="$(dirname "$database")/backups/before-update-$(date +%Y%m%d-%H%M%S).db"
  "$FOLDER/memoraise" backup "$backup" >/dev/null || fail "could not back up your data"
  say "Backed up your data to $backup"
  printf '%s\n%s\n' "$database" "$backup" > "$OLD/ready"       # from here on, going back means putting all of it back
  mv "$FOLDER/.venv" "$OLD/.venv"
}

go_back() {             # puts the old version back, with the data it had: a newer version may have changed the tables
  local database backup name
  [ -d "$OLD" ] || return 0
  service stop || true
  if [ -f "$OLD/ready" ]; then
    { read -r database; read -r backup; } < "$OLD/ready"
    if [ -d "$OLD/.venv" ]; then rm -rf "$FOLDER/.venv"; mv "$OLD/.venv" "$FOLDER/.venv"; fi
    for name in "$OLD"/*; do
      case "${name##*/}" in ready) ;; agents|dashboard|docs) rm -rf "$FOLDER/${name##*/}"; cp -Rp "$name" "$FOLDER/" ;; *) cp -p "$name" "$FOLDER/" ;; esac
    done
    cp "$backup" "$database.part" && chmod 600 "$database.part"
    rm -f "$database-wal" "$database-shm"; mv "$database.part" "$database"
  fi
  rm -rf "$OLD"
}

finish() {              # runs at every end, also after an error or Ctrl+C
  local code=$?
  trap '' INT TERM HUP; set +e
  if [ -d "$OLD" ]; then
    say "" "The update didn't work, so the version from before is being put back..." >&2
    if (set -e; go_back); then
      if [ -z "$autostart" ]; then say "The old version and its data are back. Start the server yourself: $FOLDER/memoraise serve" >&2
      elif service start "$autostart" && answers 30; then say "The old version is running again, with its data." >&2
      else say "The old version and its data are back, but it doesn't answer. See why with: $FOLDER/memoraise serve" >&2; fi
    else say "That failed. The old files are in $OLD, and your data is in $(sed -n 2p "$OLD/ready" 2>/dev/null). Run this again to try once more." >&2; fi
    code=1
  elif [ -n "$stopped" ] && [ -n "$autostart" ]; then service start "$autostart"; fi
  rm -rf "$temp"
  exit $code
}

main() {                # in a function, because this file is replaced while it runs
  local address new name now next same=yes
  [ $# = 0 ] || fail "update.sh takes no options. The repository's address is in $SETTINGS"
  [ -f "$SETTINGS" ] && [ -f "$FOLDER/memoraise" ] || fail "MemorAIse! is not installed in $FOLDER. Install it with setup.sh"
  [ -n "${HEADED:-}" ] || program_header          # setup.sh's menu showed it already
  command -v git >/dev/null || fail "this needs git"
  autostart="$(service autostart)"; stopped=""
  temp="$(mktemp -d)"
  if [ -d "$OLD" ]; then
    say "An earlier update was cut off, so the version from before is put back first."
    go_back; stopped=yes
  fi
  trap finish EXIT; trap 'exit 130' INT TERM HUP

  address="$(repository)"
  say "Getting the new version from $(printf '%s' "$address" | sed 's#//[^/@]*@#//#')..."
  new="$temp/new"
  git clone --quiet --depth 1 -- "$address" "$new" || fail "git could not get it, so nothing was changed"
  [ -f "$new/server.py" ] && [ -f "$new/setup.sh" ] && [ -f "$new/update.sh" ] || fail "this repository has no MemorAIse! server with an update.sh in it, so nothing was changed"
  now="$(version "$FOLDER")"; next="$(version "$new")"
  for name in $(MEMORAISE_LIBRARY=1 bash -c '. "$1"; echo $FILES' - "$new/setup.sh"); do cmp -s "$new/$name" "$FOLDER/$name" || same=no; done
  if [ $same = yes ]; then say "This is already the newest version, $now."; show_addresses; return; fi
  if [ -n "$next" ] && [ -n "$now" ] && older "$next" "$now"; then fail "the repository has version $next, which is older than yours, $now. Nothing was changed"; fi

  say "Updating from ${now:-an unknown version} to ${next:-an unknown version}."
  # Everything that takes long, or needs an answer, while the old version still runs
  MEMORAISE_PREPARE=yes MEMORAISE_SOURCE="$new" bash "$new/setup.sh" --autostart "${autostart:-no}" || fail "the new version could not be prepared, so nothing was changed"
  if [ -n "$autostart" ] && [ "$(ask "Everything is ready. Restart the server now, with the new version?" yes)" = no ]; then say "The server goes on with the version it had."; show_addresses; return; fi
  service stop || true; stopped=yes
  if answers 1; then fail "the server is still running, so it was started by hand. Stop it, and run this again. Nothing was changed"; fi
  keep_old
  MEMORAISE_BACKED_UP=yes MEMORAISE_SOURCE="$new" bash "$new/setup.sh" --autostart "${autostart:-no}" || fail "the new version could not be installed"
  starts || fail "the new version doesn't start"
  rm -rf "$OLD"; stopped=yes
  place_data || say "So your data and settings stay where they are."        # only if they are still in the program's folder
  if [ -n "$STOPPED" ]; then service start "$autostart"; answers 30 || say "The server doesn't answer. See why with: $FOLDER/memoraise serve"; fi
  stopped=""
  delete_old_backups
  say "" "Updated to version ${next:-from the repository}. CHANGELOG.md in $FOLDER says what is new."
}

main "$@"; exit
