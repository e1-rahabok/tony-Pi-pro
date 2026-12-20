#!/usr/bin/env bash
# Copy Tony's code to the robot, fetch the face models once, install the service.
# Usage: tools/deploy_tony.sh [--host pi@192.168.1.16] [--enable] [--token path/to/google_token.json] [--disable-vendor-wifi]
# Without --enable the service is installed but not started at boot.
set -euo pipefail
HOST="pi@192.168.1.16"; ENABLE=0; TOKEN=""; VENDOR_WIFI=0
KEY="${TONY_SSH_KEY:-$HOME/.ssh/tonypi_ed25519}"
while [ $# -gt 0 ]; do case "$1" in --host) HOST="$2"; shift 2;; --enable) ENABLE=1; shift;; --token) TOKEN="$2"; shift 2;; --disable-vendor-wifi) VENDOR_WIFI=1; shift;; *) echo "unknown $1"; exit 1;; esac; done
# Extra SSH options, for example "-o HostKeyAlias=e2-robot" when the robot's address has changed (tools/qa.py sets this).
OPTS="${TONY_SSH_OPTS:-}"
SSH="ssh -i $KEY $OPTS -o BatchMode=yes $HOST"
cd "$(dirname "$0")/.."
echo "1/4 copying the code"
# Power-loss safe: unpack into a new folder, flush it to disk, then swap folders with rename (atomic).
# If the power dies at any point the robot has either the old complete copy or the new complete copy.
# The previous copy is kept as tony_app.old so a bad update can be rolled back by hand.
$SSH 'mkdir -p /home/pi/tony_data/models && rm -rf /home/pi/tony_app.new && mkdir -p /home/pi/tony_app.new'
tar czf - -C robot tony | $SSH 'tar xzf - -C /home/pi/tony_app.new && find /home/pi/tony_app.new -type f \( -name "*.py" -o -name "*.txt" \) -exec sed -i "s/\r$//" {} + && sync'
$SSH 'cd /home/pi && python3 -m compileall -q tony_app.new/tony >/dev/null && rm -rf tony_app.old && { [ ! -d tony_app ] || mv tony_app tony_app.old; } && mv tony_app.new tony_app && sync'
echo "2/4 face models (once)"
$SSH 'cd /home/pi/tony_data/models
 [ -s face_detection_yunet_2023mar.onnx ] || curl -fsSL -o face_detection_yunet_2023mar.onnx https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
 [ -s face_recognition_sface_2021dec.onnx ] || curl -fsSL -o face_recognition_sface_2021dec.onnx https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx
 ls -la'
if [ -f owner.txt ]; then
  echo "about the owner"; tr -d '\r' < owner.txt | $SSH 'cat > /home/pi/tony_data/owner.txt.new && mv /home/pi/tony_data/owner.txt.new /home/pi/tony_data/owner.txt'
fi
if [ -n "$TOKEN" ]; then
  echo "photo sign-in token"; scp -i "$KEY" $OPTS -q "$TOKEN" "$HOST:/home/pi/tony_data/google_token.json"; $SSH 'chmod 600 /home/pi/tony_data/google_token.json'
fi
echo "3/4 installing the service"
scp -i "$KEY" $OPTS -q robot/tony.service "$HOST:/tmp/tony.service"
$SSH 'sudo -n cp /tmp/tony.service /etc/systemd/system/tony.service.new && sudo -n mv /etc/systemd/system/tony.service.new /etc/systemd/system/tony.service && sync && sudo -n systemctl daemon-reload'
$SSH 'chmod -R go-rwx /home/pi/tony_data 2>/dev/null || true'     # chat history, token and recordings: the pi user only
if [ "$ENABLE" = 1 ]; then $SSH 'sudo -n systemctl enable tony.service'; echo "enabled at boot"; fi
if [ "$VENDOR_WIFI" = 1 ]; then
  # The vendor wifi.service deletes ALL saved Wi-Fi networks at every boot and keeps only the one in its own config file.
  # Turning it off lets NetworkManager keep every venue's network. Safety: do it only if a saved network with a password already exists,
  # otherwise the robot could come back with no Wi-Fi. To undo: sudo systemctl enable wifi.service
  N=$($SSH 'sudo -n nmcli -t -f NAME,TYPE con show | grep -c ":802-11-wireless$" || true')
  if [ "${N:-0}" -ge 1 ]; then $SSH 'sudo -n systemctl disable wifi.service'; echo "vendor wifi.service disabled ($N saved network(s) kept by NetworkManager)"; else echo "NOT disabling wifi.service: no saved Wi-Fi network found"; fi
fi
echo "4/4 done. Start it with: ssh $HOST sudo systemctl restart tony.service ; watch: journalctl -u tony.service -f"
