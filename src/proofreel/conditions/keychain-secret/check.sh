#!/bin/sh
set -eu
security find-generic-password -s "$SERVICE" -a "$ACCOUNT" ~/Library/Keychains/login.keychain-db >/dev/null
echo "Keychain item $SERVICE / $ACCOUNT is there."
