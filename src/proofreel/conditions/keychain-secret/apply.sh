#!/bin/sh
set -eu
keychain=~/Library/Keychains/login.keychain-db
security unlock-keychain -p "$UNLOCK" "$keychain"
security delete-generic-password -s "$SERVICE" -a "$ACCOUNT" "$keychain" >/dev/null 2>&1 || true
security add-generic-password -s "$SERVICE" -a "$ACCOUNT" -w "$(cat secret)" -A -U "$keychain"
rm -f secret
