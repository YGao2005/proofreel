#!/bin/sh
set -eu
umask 077
if [ -n "$FILE" ]; then
  [ -f "$FILE" ] || { echo "No file at $FILE." >&2; exit 1; }
  grep "^$KEY=" "$FILE" | head -1 | cut -d= -f2- | sed -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'\$//" > "$OUT/secret"
else
  printenv "$KEY" > "$OUT/secret" || { echo "The host has no variable $KEY." >&2; exit 1; }
fi
[ -s "$OUT/secret" ] || { echo "No value for $KEY." >&2; rm -f "$OUT/secret"; exit 1; }
