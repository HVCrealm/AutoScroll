#!/usr/bin/env bash
# ╔══════════════════════════════════════════════════════════╗
# ║  AutoScroll — Linux Build Script                         ║
# ║  Made by Harsh Vardhan Chopra — @HVCREALM               ║
# ║                                                          ║
# ║  Output: dist/AutoScroll  (single portable binary)       ║
# ║  Tested: Ubuntu 20.04+, Debian 11+, Fedora 36+, Arch    ║
# ╚══════════════════════════════════════════════════════════╝

set -e   # exit on first error

# ── colours ──────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; NC='\033[0m'

ok()   { echo -e "  ${GREEN}[OK]${NC} $*"; }
info() { echo -e "  ${CYAN}[>>]${NC} $*"; }
warn() { echo -e "  ${YELLOW}[!!]${NC} $*"; }
err()  { echo -e "  ${RED}[ERROR]${NC} $*"; exit 1; }

echo
echo -e "${BOLD} =========================================="
echo -e "  AutoScroll Linux Builder — @HVCREALM"
echo -e " ==========================================${NC}"
echo

# ── detect distro & package manager ───────────────────────────
detect_pkg_manager() {
    if   command -v apt-get &>/dev/null; then echo "apt"
    elif command -v dnf     &>/dev/null; then echo "dnf"
    elif command -v pacman  &>/dev/null; then echo "pacman"
    elif command -v zypper  &>/dev/null; then echo "zypper"
    else echo "unknown"
    fi
}
PKG=$(detect_pkg_manager)
ok "Detected package manager: $PKG"

# ── install system deps ────────────────────────────────────────
info "[1/5] Installing system dependencies..."

case "$PKG" in
    apt)
        sudo apt-get update -qq
        sudo apt-get install -y -qq \
            python3 python3-pip python3-tk \
            python3-dev libevdev-dev \
            binutils patchelf \
            libxcb1 libxcb-xinerama0 \
            policykit-1   # provides pkexec for GUI sudo
        ;;
    dnf)
        sudo dnf install -y -q \
            python3 python3-pip python3-tkinter \
            python3-devel libevdev-devel \
            binutils patchelf \
            polkit          # provides pkexec
        ;;
    pacman)
        sudo pacman -S --noconfirm --needed \
            python python-pip tk \
            libevdev binutils \
            patchelf polkit
        ;;
    zypper)
        sudo zypper install -y \
            python3 python3-pip python3-tk \
            libevdev-devel binutils patchelf polkit
        ;;
    *)
        warn "Unknown distro. Make sure these are installed:"
        warn "  python3 python3-pip python3-tk libevdev-dev policykit-1"
        ;;
esac
ok "System dependencies installed"

# ── Python deps ────────────────────────────────────────────────
info "[2/5] Installing Python packages..."
pip3 install --quiet --upgrade pip
pip3 install --quiet pynput pyinstaller
ok "pynput + PyInstaller installed"

# ── check tkinter ──────────────────────────────────────────────
python3 -c "import tkinter" 2>/dev/null || \
    err "tkinter not found. Install: sudo apt install python3-tk"

# ── clean previous build ───────────────────────────────────────
info "[3/5] Cleaning previous build..."
rm -rf build dist __pycache__ AutoScroll.spec
ok "Clean done"

# ── build binary ──────────────────────────────────────────────
info "[4/5] Building AutoScroll binary — may take 1-2 minutes..."
echo

python3 -m PyInstaller \
    --onefile \
    --windowed \
    --name "AutoScroll" \
    --hidden-import pynput \
    --hidden-import pynput.keyboard \
    --hidden-import pynput.mouse \
    --hidden-import pynput._util \
    --hidden-import pynput._util.xorg \
    --collect-all pynput \
    autoscroll.py

# --onefile    → single portable binary, no folder
# --windowed   → no terminal window (uses GUI only)
# pynput._util.xorg needed on Linux X11

# ── verify ────────────────────────────────────────────────────
info "[5/5] Verifying output..."
[ -f "dist/AutoScroll" ] || err "dist/AutoScroll not found — build failed"

chmod +x dist/AutoScroll
SIZE_BYTES=$(stat -c%s "dist/AutoScroll" 2>/dev/null || stat -f%z "dist/AutoScroll")
SIZE_MB=$(( SIZE_BYTES / 1048576 ))

# ── desktop entry (optional) ──────────────────────────────────
DESKTOP_FILE="$HOME/.local/share/applications/autoscroll.desktop"
mkdir -p "$(dirname "$DESKTOP_FILE")"
ABS_PATH="$(realpath dist/AutoScroll)"

cat > "$DESKTOP_FILE" << EOF
[Desktop Entry]
Name=AutoScroll
Comment=Auto-scroll tool for any browser — by @HVCREALM
Exec=$ABS_PATH
Icon=input-mouse
Terminal=false
Type=Application
Categories=Utility;
Keywords=scroll;snapchat;autoscroll;hvcrealm;
EOF

ok "Desktop shortcut created: $DESKTOP_FILE"

# ── pkexec policy (for GUI sudo on Linux) ─────────────────────
# Create a polkit policy so pkexec can launch without a terminal
POLKIT_DIR="/usr/share/polkit-1/actions"
POLKIT_FILE="$POLKIT_DIR/com.hvcrealm.autoscroll.policy"

if [ -d "$POLKIT_DIR" ] && [ -w "$POLKIT_DIR" ]; then
    cat > "$POLKIT_FILE" << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC
 "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig>
  <action id="com.hvcrealm.autoscroll">
    <description>Run AutoScroll with elevated privileges</description>
    <message>AutoScroll needs admin rights for reliable global hotkeys</message>
    <defaults>
      <allow_any>auth_admin</allow_any>
      <allow_inactive>auth_admin</allow_inactive>
      <allow_active>auth_admin</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">BINARY_PATH</annotate>
    <annotate key="org.freedesktop.policykit.exec.allow_gui">true</annotate>
  </action>
</policyconfig>
EOF
    # replace placeholder with actual binary path
    sed -i "s|BINARY_PATH|$ABS_PATH|g" "$POLKIT_FILE"
    ok "Polkit policy installed (GUI sudo support enabled)"
else
    warn "Could not install polkit policy (no write access to $POLKIT_DIR)"
    warn "Global hotkeys will still work — just without the GUI sudo dialog"
fi

# ── wayland note ──────────────────────────────────────────────
if [ "$XDG_SESSION_TYPE" = "wayland" ]; then
    echo
    warn "Wayland detected. Global hotkeys require xdotool or running under XWayland."
    warn "Install: sudo apt install xdotool   (Ubuntu/Debian)"
fi

echo
echo -e "${BOLD} =========================================="
echo -e "  BUILD SUCCESSFUL!"
echo -e " ==========================================${NC}"
echo
echo -e "  Output : ${CYAN}dist/AutoScroll${NC}"
echo -e "  Size   : ~${SIZE_MB} MB"
echo
echo "  How to run:"
echo "    ./dist/AutoScroll                # normal (asks GUI sudo on launch)"
echo "    pkexec ./dist/AutoScroll         # force GUI sudo"
echo "    sudo ./dist/AutoScroll           # terminal sudo"
echo
echo "  To install system-wide:"
echo "    sudo cp dist/AutoScroll /usr/local/bin/AutoScroll"
echo
echo "  Desktop shortcut added to your app menu."
echo -e "  Made by ${BOLD}Harsh Vardhan Chopra${NC} — ${CYAN}@HVCREALM${NC}"
echo
