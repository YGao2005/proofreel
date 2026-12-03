#!/bin/sh
set -eu
security unlock-keychain -p "$UNLOCK" ~/Library/Keychains/login.keychain-db
security delete-generic-password -s "$SERVICE" -a "$ACCOUNT" ~/Library/Keychains/login.keychain-db >/dev/null
echo "Keychain item $SERVICE / $ACCOUNT removed."
