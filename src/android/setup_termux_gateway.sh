#!/data/data/com.termux/files/usr/bin/bash
# One-command Termux setup for the Ghana Phone SOCKS5 Gateway
set -euo pipefail
pkg update -y && pkg install -y python curl
mkdir -p "$HOME/bg-gateway"
curl -fsSL "https://raw.githubusercontent.com/amoakoh22/bg-prop-firm-guru/main/src/android/ghana_socks5.py" -o "$HOME/bg-gateway/ghana_socks5.py"
termux-wake-lock || true
echo "Starting Ghana SOCKS5 gateway on port 1080..."
exec python "$HOME/bg-gateway/ghana_socks5.py" --host 0.0.0.0 --port 1080
