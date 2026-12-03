#!/bin/sh
set -eu
[ -d "$APP" ] || { echo "Set APP to the app in the guest that reads the key. No app at: $APP" >&2; exit 1; }
keychain=~/Library/Keychains/login.keychain-db
team=$(codesign -dv "$APP" 2>&1 | sed -n 's/^TeamIdentifier=//p')
case "$team" in ""|"not set") partition="apple-tool:,apple:,unsigned:" ;; *) partition="apple-tool:,apple:,teamid:$team" ;; esac
security unlock-keychain -p "$UNLOCK" "$keychain"
security delete-generic-password -s "$SERVICE" -a "$ACCOUNT" "$keychain" >/dev/null 2>&1 || true
security add-generic-password -s "$SERVICE" -a "$ACCOUNT" -w "$(cat secret)" -A -U "$keychain"
rm -f secret
security set-generic-password-partition-list -S "$partition" -s "$SERVICE" -a "$ACCOUNT" -k "$UNLOCK" "$keychain" >/dev/null
