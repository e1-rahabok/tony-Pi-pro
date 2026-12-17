#!/usr/bin/env bash
# Looks for private details before they are committed. The rules are in docs/security.md ("What stays out of the repository").
#   tools/check_private.sh --staged   the lines about to be committed (the git pre-commit hook runs this)
#   tools/check_private.sh --all      every tracked text file
#   tools/check_private.sh --install  make git run the check before every commit on this computer
# Your own private words (real Wi-Fi names, E2's Google address, the robot's serial number) go in `.private-words`, one per line.
# That file is ignored by git, so the words never reach the repository.
cd "$(git rev-parse --show-toplevel)" || exit 2
MODE="${1:---staged}"
if [ "$MODE" = "--install" ]; then
  printf '#!/bin/sh\nexec bash tools/check_private.sh --staged\n' > .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit && echo "installed: .git/hooks/pre-commit"; exit 0
fi
if [ "$MODE" = "--all" ]; then
  FEED() { git grep -I -n -H -e '' -- . ':!*.lock' ':!gradlew*' | sed 's/^\([^:]*\):\([0-9]*\):/\1:\2:/'; }
else
  FEED() { git diff --cached -U0 --diff-filter=ACM -- . ':!*.lock' | awk '/^\+\+\+ b\//{f=substr($0,7)} /^@@/{split($3,a,",");n=substr(a[1],2)-1;next} /^\+[^+]/{n++;print f":"n":"substr($0,2)} /^\+$/{n++}'; }
fi
TMP="$(mktemp)"; FEED > "$TMP"
bad=0
report() { echo "PRIVATE DETAIL ($1): $2"; bad=1; }
check() {   # check <label> <extended regex> [allowed-regex]
  local hits; hits="$(grep -E -i -o -H -e "$2" "$TMP" 2>/dev/null | sed 's/^[^:]*://' )"
  [ -z "$hits" ] && return
  while IFS= read -r line; do
    [ -z "$line" ] && continue
    if [ -n "$3" ] && echo "$line" | grep -E -q -e "$3"; then continue; fi
    report "$1" "$line"
  done < <(grep -E -i -n -e "$2" "$TMP" | cut -c1-200)
}
# Home addresses. Examples must use 192.168.1.x, 127.x or 10.42.0.1 (NetworkManager's own hotspot address).
check "home IP address" '(^|[^0-9.])(10\.[0-9]+\.[0-9]+\.[0-9]+|172\.(1[6-9]|2[0-9]|3[01])\.[0-9]+\.[0-9]+|192\.168\.[0-9]+\.[0-9]+|169\.254\.[0-9]+\.[0-9]+)' '(^|[^0-9.])(192\.168\.1\.[0-9]+|10\.42\.0\.1)([^0-9]|$)'
check "MAC address" '([0-9a-f]{2}:){5}[0-9a-f]{2}'
check "email address" '[a-z0-9._%+-]+@[a-z0-9-]+\.[a-z.]{2,}' 'iwan\.ang@gmail\.com|noreply@anthropic\.com|@[a-z0-9-]+\.service|@tty|@types'
check "key or token" 'AIza[0-9A-Za-z_-]{20,}|AQ\.[A-Za-z0-9_-]{20,}|GOCSPX-[A-Za-z0-9_-]+|ya29\.[A-Za-z0-9_-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----'
check "user folder" 'Users[\\/][A-Za-z0-9._-]+' 'Users[\\/](<[a-z]+>|you|user|your|name|\$)'
if [ -f .private-words ]; then
  while IFS= read -r w; do
    [ -z "$w" ] && continue
    case "$w" in \#*) continue;; esac
    grep -F -i -q -e "$w" "$TMP" && { report "your private word" "\"$w\" is in:"; grep -F -i -n -e "$w" "$TMP" | cut -c1-160 | head -5; }
  done < .private-words
else
  echo "note: no .private-words file, so your own Wi-Fi names are not checked. See docs/security.md."
fi
if [ "$MODE" = "--staged" ] && git diff --cached --name-only --diff-filter=ACM | grep -qiE '\.(png|jpe?g|gif|webp)$'; then
  echo "note: images are staged. Look at each one. No home Wi-Fi name, real IP address, face or room photo, and no chat that names a person."
fi
rm -f "$TMP"
[ "$bad" = 1 ] && { echo "Fix these, then commit again. The rules: docs/security.md, 'What stays out of the repository'."; exit 1; }
echo "check_private: nothing found"; exit 0
