#!/usr/bin/env bash
# Puts what "Hey E2" needs into E2's own data folder on the robot: the vosk speech library and a small English model
# (both Apache 2.0, about 90 MB). Nothing outside /home/pi/tony_data changes. Run once, then restart E2.
#   bash tools/setup_hey_e2.sh --host pi@192.168.1.x
set -euo pipefail
HOST=""
while [ $# -gt 0 ]; do
    case "$1" in
        --host) HOST="$2"; shift 2 ;;
        *) echo "usage: $0 --host pi@<robot-ip>" >&2; exit 2 ;;
    esac
done
[ -n "$HOST" ] || { echo "usage: $0 --host pi@<robot-ip>" >&2; exit 2; }
MODEL=vosk-model-small-en-us-0.15
SHA=30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498
# shellcheck disable=SC2086
ssh ${TONY_SSH_OPTS:-} "$HOST" "set -e
mkdir -p /home/pi/tony_data/pylib /home/pi/tony_data/models
python3 -c 'import sys; sys.path.append(\"/home/pi/tony_data/pylib\"); import vosk' 2>/dev/null \
    || python3 -m pip install --quiet --target /home/pi/tony_data/pylib vosk==0.3.45
cd /home/pi/tony_data/models
if [ ! -d $MODEL ]; then
    curl -fsS -o $MODEL.zip https://alphacephei.com/vosk/models/$MODEL.zip
    echo '$SHA  $MODEL.zip' | sha256sum -c -
    python3 -m zipfile -e $MODEL.zip .
    rm $MODEL.zip
fi
echo 'Hey E2 is ready. Restart E2: sudo systemctl restart tony.service'"
