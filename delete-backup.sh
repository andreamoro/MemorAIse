#!/bin/sh
# delete-backup.sh FOLDER NAME...: deletes these backups. When the admin deletes some on the dashboard's Backups page, the
# server starts this in a process of its own, so a slow disk or NAS never holds the server up.
# It deletes only .db files right in that folder: a name with a path in it, a link or a folder is refused.
CDPATH=
cd -- "$1" || exit 1
shift
failed=0
refuse() { printf '%s: %s\n' "$1" "$2" >&2; failed=1; }
for name in "$@"; do
  case "$name" in
    */*) refuse "$name" "not deleted, because it is a path and not a name"; continue ;;
    *.db) ;;
    *) refuse "$name" "not deleted, because it is not a .db file"; continue ;;
  esac
  if [ -L "./$name" ]; then refuse "$name" "not deleted, because it is a link"
  elif [ -f "./$name" ]; then rm -f -- "./$name" || failed=1
  elif [ -e "./$name" ]; then refuse "$name" "not deleted, because it is not a file"
  fi                                    # already gone is fine
done
exit $failed
