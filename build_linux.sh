#!/usr/bin/env bash
# ╔══════════════════════════════════════════════════════════╗
# ║  AutoScroll — Linux Build Script                         ║
# ║  Made by Harsh Vardhan Chopra — @HVCREALM               ║
# ║                                                          ║
# ║  Outputs:                                                ║
# ║    dist/AutoScroll          — portable binary            ║
# ║    dist/AutoScroll.deb      — Debian/Ubuntu installer    ║
# ║    dist/AutoScroll.AppImage — universal portable app     ║
# ║                                                          ║
# ║  Works on: Ubuntu, Debian, Fedora, Arch                  ║
# ║  Works in: GitHub Codespaces, local machine              ║
# ╚══════════════════════════════════════════════════════════╝

# NOTE: intentionally NOT using set -e
# Some steps (apt-get update, yarn GPG) fail in Codespace
# but don't affect the build — we handle errors manually.

APP_NAME="AutoScroll"
APP_VERSION="2.1"
APP_AUTHOR="Harsh Vardhan Chopra"
APP_HANDLE="HVCREALM"
APP_DESC="Auto-scroll tool for any browser — by @HVCREALM"
MAIN_SCRIPT="autoscroll.py"

# ── colours ───────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; NC='\033[0m'

ok()   { echo -e "  ${GREEN}[OK]${NC} $*"; }
info() { echo -e "  ${CYAN}[>>]${NC} $*"; }
warn() { echo -e "  ${YELLOW}[!!]${NC} $*"; }
err()  { echo -e "  ${RED}[ERROR]${NC} $*"; exit 1; }
sep()  { echo -e "  ${BOLD}──────────────────────────────────${NC}"; }

echo
echo -e "${BOLD}${CYAN} ============================================"
echo -e "  AutoScroll Linux Builder — @${APP_HANDLE}"
echo -e " ============================================${NC}"
echo -e "  Builds: Binary  |  .deb  |  .AppImage"
echo

# ── sanity checks ─────────────────────────────────────────
[ -f "$MAIN_SCRIPT" ] || err "$MAIN_SCRIPT not found. Run this from the repo root."

# ── detect package manager ────────────────────────────────
if   command -v apt-get &>/dev/null; then PKG="apt"
elif command -v dnf     &>/dev/null; then PKG="dnf"
elif command -v pacman  &>/dev/null; then PKG="pacman"
elif command -v zypper  &>/dev/null; then PKG="zypper"
else PKG="unknown"
fi
ok "Package manager: $PKG"

# ── detect Python — prefer 3.11, fallback to system python3 ──
PYTHON=""
for py in python3.11 python3.12 python3.10 python3; do
    if command -v "$py" &>/dev/null; then
        # Check if it has a shared lib (required by PyInstaller)
        if "$py" -c "import ctypes; ctypes.CDLL(None)" &>/dev/null 2>&1; then
            PYTHON="$py"
            break
        else
            # Still try it — PyInstaller will tell us if it fails
            PYTHON="$py"
            break
        fi
    fi
done
[ -z "$PYTHON" ] && err "No Python 3 found. Install python3."
ok "Using Python: $PYTHON ($(${PYTHON} --version))"

# ════════════════════════════════════════════════════════════
#  STEP 1 — SYSTEM DEPENDENCIES
# ════════════════════════════════════════════════════════════
sep
info "[1/6] Installing system dependencies..."

case "$PKG" in
    apt)
        # --allow-unauthenticated skips broken GPG keys (Codespace yarn issue)
        sudo apt-get update --allow-unauthenticated -qq 2>/dev/null || true
        sudo apt-get install -y --allow-unauthenticated \
            python3-dev python3-tk \
            libevdev-dev binutils patchelf \
            libxcb1 libxcb-xinerama0 \
            dpkg-dev fakeroot          \
            policykit-1 2>/dev/null || \
        sudo apt-get install -y --allow-unauthenticated \
            python3-dev python3-tk \
            libevdev-dev binutils patchelf \
            libxcb1 libxcb-xinerama0 \
            dpkg-dev fakeroot 2>/dev/null || true
        ;;
    dnf)
        sudo dnf install -y -q \
            python3-devel python3-tkinter \
            libevdev-devel binutils patchelf \
            polkit rpm-build 2>/dev/null || true
        ;;
    pacman)
        sudo pacman -S --noconfirm --needed \
            python tk libevdev binutils patchelf polkit 2>/dev/null || true
        ;;
    zypper)
        sudo zypper install -y \
            python3-devel python3-tk libevdev-devel \
            binutils patchelf polkit 2>/dev/null || true
        ;;
    *)
        warn "Unknown distro — skipping system deps. Install manually if build fails."
        ;;
esac
ok "System dependencies done"

# ════════════════════════════════════════════════════════════
#  STEP 2 — PYTHON PACKAGES
# ════════════════════════════════════════════════════════════
sep
info "[2/6] Installing Python packages..."
$PYTHON -m pip install --quiet --upgrade pip 2>/dev/null || true
$PYTHON -m pip install --quiet pynput pyinstaller
ok "pynput + PyInstaller installed"

# ── verify tkinter ────────────────────────────────────────
$PYTHON -c "import tkinter" 2>/dev/null \
    || err "tkinter missing. Run: sudo apt install python3-tk"

# ════════════════════════════════════════════════════════════
#  STEP 3 — CLEAN
# ════════════════════════════════════════════════════════════
sep
info "[3/6] Cleaning previous build..."
rm -rf build dist __pycache__ "${APP_NAME}.spec"
mkdir -p dist
ok "Clean done"

# ════════════════════════════════════════════════════════════
#  STEP 4 — BUILD BINARY (PyInstaller)
# ════════════════════════════════════════════════════════════
sep
info "[4/6] Building binary — may take 1-2 minutes..."
echo

# DISPLAY=:99 suppresses the pynput X connection warning during collection
# It's just a warning — the built binary works fine on real desktops
export DISPLAY="${DISPLAY:-:99}"

$PYTHON -m PyInstaller \
    --onefile \
    --windowed \
    --name "$APP_NAME" \
    --hidden-import pynput \
    --hidden-import pynput.keyboard \
    --hidden-import pynput.mouse \
    --hidden-import pynput._util \
    --hidden-import pynput._util.xorg \
    --collect-all pynput \
    "$MAIN_SCRIPT"

[ -f "dist/$APP_NAME" ] || err "Binary build failed — dist/$APP_NAME not found."
chmod +x "dist/$APP_NAME"
ok "Binary built: dist/$APP_NAME"

# ════════════════════════════════════════════════════════════
#  STEP 5 — BUILD .DEB PACKAGE
# ════════════════════════════════════════════════════════════
sep
info "[5/6] Building .deb package..."

DEB_DIR="dist/deb_build"
DEB_NAME="${APP_NAME,,}_${APP_VERSION}_amd64"   # lowercase name

# directory structure that dpkg expects
mkdir -p "${DEB_DIR}/${DEB_NAME}/DEBIAN"
mkdir -p "${DEB_DIR}/${DEB_NAME}/usr/local/bin"
mkdir -p "${DEB_DIR}/${DEB_NAME}/usr/share/applications"
mkdir -p "${DEB_DIR}/${DEB_NAME}/usr/share/doc/autoscroll"
mkdir -p "${DEB_DIR}/${DEB_NAME}/usr/share/polkit-1/actions"

# ── copy binary ──────────────────────────────────────────
cp "dist/$APP_NAME" "${DEB_DIR}/${DEB_NAME}/usr/local/bin/${APP_NAME}"
chmod +x "${DEB_DIR}/${DEB_NAME}/usr/local/bin/${APP_NAME}"

# ── control file (package metadata) ─────────────────────
cat > "${DEB_DIR}/${DEB_NAME}/DEBIAN/control" << EOF
Package: autoscroll
Version: ${APP_VERSION}
Section: utils
Priority: optional
Architecture: amd64
Maintainer: ${APP_AUTHOR} <@${APP_HANDLE}>
Description: ${APP_DESC}
 AutoScroll simulates mouse-wheel scroll input so it works on any
 website that blocks arrow keys or middle-click scroll (e.g. Snapchat Web).
 Supports global hotkeys, customisable speed/direction, laptop presets,
 and auto-stops when you move your mouse.
Homepage: https://github.com/${APP_HANDLE}/AutoScroll
EOF

# ── post-install script (registers desktop entry) ───────
cat > "${DEB_DIR}/${DEB_NAME}/DEBIAN/postinst" << 'EOF'
#!/bin/bash
update-desktop-database /usr/share/applications 2>/dev/null || true
EOF
chmod 755 "${DEB_DIR}/${DEB_NAME}/DEBIAN/postinst"

# ── desktop entry ────────────────────────────────────────
cat > "${DEB_DIR}/${DEB_NAME}/usr/share/applications/autoscroll.desktop" << EOF
[Desktop Entry]
Name=AutoScroll
Comment=${APP_DESC}
Exec=/usr/local/bin/${APP_NAME}
Icon=input-mouse
Terminal=false
Type=Application
Categories=Utility;Accessibility;
Keywords=scroll;autoscroll;snapchat;browser;hvcrealm;
EOF

# ── polkit policy ────────────────────────────────────────
cat > "${DEB_DIR}/${DEB_NAME}/usr/share/polkit-1/actions/com.hvcrealm.autoscroll.policy" << EOF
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
    <annotate key="org.freedesktop.policykit.exec.path">/usr/local/bin/${APP_NAME}</annotate>
    <annotate key="org.freedesktop.policykit.exec.allow_gui">true</annotate>
  </action>
</policyconfig>
EOF

# ── copyright file ───────────────────────────────────────
cat > "${DEB_DIR}/${DEB_NAME}/usr/share/doc/autoscroll/copyright" << EOF
AutoScroll v${APP_VERSION}
Copyright (c) 2025 ${APP_AUTHOR} (@${APP_HANDLE})
MIT License — https://github.com/${APP_HANDLE}/AutoScroll/blob/main/LICENSE
EOF

# ── build the .deb ───────────────────────────────────────
if command -v dpkg-deb &>/dev/null; then
    dpkg-deb --build "${DEB_DIR}/${DEB_NAME}" "dist/${APP_NAME}_${APP_VERSION}_amd64.deb"
    ok ".deb built: dist/${APP_NAME}_${APP_VERSION}_amd64.deb"
else
    warn "dpkg-deb not found — skipping .deb build."
    warn "Install with: sudo apt install dpkg-dev"
fi

# ════════════════════════════════════════════════════════════
#  STEP 6 — BUILD .APPIMAGE
# ════════════════════════════════════════════════════════════
sep
info "[6/6] Building .AppImage..."

APPDIR="dist/${APP_NAME}.AppDir"
mkdir -p "${APPDIR}/usr/bin"
mkdir -p "${APPDIR}/usr/share/applications"
mkdir -p "${APPDIR}/usr/share/icons/hicolor/256x256/apps"

# ── copy binary ──────────────────────────────────────────
cp "dist/$APP_NAME" "${APPDIR}/usr/bin/${APP_NAME}"
chmod +x "${APPDIR}/usr/bin/${APP_NAME}"

# ── AppRun entrypoint ────────────────────────────────────
cat > "${APPDIR}/AppRun" << EOF
#!/bin/bash
HERE="\$(dirname "\$(readlink -f "\$0")")"
exec "\${HERE}/usr/bin/${APP_NAME}" "\$@"
EOF
chmod +x "${APPDIR}/AppRun"

# ── desktop entry ────────────────────────────────────────
cat > "${APPDIR}/autoscroll.desktop" << EOF
[Desktop Entry]
Name=AutoScroll
Comment=${APP_DESC}
Exec=AutoScroll
Icon=autoscroll
Terminal=false
Type=Application
Categories=Utility;Accessibility;
EOF
cp "${APPDIR}/autoscroll.desktop" \
   "${APPDIR}/usr/share/applications/autoscroll.desktop"

# ── icon (use a simple SVG as placeholder if no PNG) ─────
# If you have a real icon, place it at assets/icon.png
# and it will be used automatically.
if [ -f "assets/icon.png" ]; then
    cp "assets/icon.png" \
       "${APPDIR}/usr/share/icons/hicolor/256x256/apps/autoscroll.png"
    cp "assets/icon.png" "${APPDIR}/autoscroll.png"
    ok "Custom icon found and used"
else
    # Create a minimal valid PNG (1x1 purple pixel) as fallback
    # so appimagetool doesn't fail on missing icon
    printf '\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x1f\x00\x00\x00\x03\x00\x01\x18\xdd\x8d\xb4\x00\x00\x00\x00IEND\xaeB`\x82' \
        > "${APPDIR}/autoscroll.png"
    cp "${APPDIR}/autoscroll.png" \
       "${APPDIR}/usr/share/icons/hicolor/256x256/apps/autoscroll.png"
    warn "No icon found at assets/icon.png — using placeholder"
fi

# ── download appimagetool if not present ─────────────────
APPIMAGETOOL="./appimagetool-x86_64.AppImage"
if [ ! -f "$APPIMAGETOOL" ]; then
    info "Downloading appimagetool..."
    curl -sLo "$APPIMAGETOOL" \
        "https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-x86_64.AppImage"
    if [ $? -ne 0 ]; then
        warn "Could not download appimagetool — skipping .AppImage build."
        warn "Download manually: https://github.com/AppImage/AppImageKit/releases"
        APPIMAGETOOL=""
    else
        chmod +x "$APPIMAGETOOL"
        ok "appimagetool downloaded"
    fi
fi

if [ -n "$APPIMAGETOOL" ] && [ -f "$APPIMAGETOOL" ]; then
    # ARCH must be set for appimagetool
    ARCH=x86_64 "$APPIMAGETOOL" \
        --no-appstream \
        "${APPDIR}" \
        "dist/${APP_NAME}-${APP_VERSION}-x86_64.AppImage" \
        2>/dev/null

    if [ -f "dist/${APP_NAME}-${APP_VERSION}-x86_64.AppImage" ]; then
        chmod +x "dist/${APP_NAME}-${APP_VERSION}-x86_64.AppImage"
        ok ".AppImage built: dist/${APP_NAME}-${APP_VERSION}-x86_64.AppImage"
    else
        warn ".AppImage build produced no output — check appimagetool errors above."
    fi
fi

# ════════════════════════════════════════════════════════════
#  SUMMARY
# ════════════════════════════════════════════════════════════
sep
echo
echo -e "${BOLD}${GREEN} ============================================"
echo -e "  BUILD COMPLETE — @${APP_HANDLE}"
echo -e " ============================================${NC}"
echo
echo -e "  ${BOLD}Outputs in dist/ :${NC}"
echo

for f in \
    "dist/${APP_NAME}" \
    "dist/${APP_NAME}_${APP_VERSION}_amd64.deb" \
    "dist/${APP_NAME}-${APP_VERSION}-x86_64.AppImage"
do
    if [ -f "$f" ]; then
        SIZE=$(du -sh "$f" 2>/dev/null | cut -f1)
        echo -e "  ${GREEN}✔${NC}  $(basename $f)  ${CYAN}(${SIZE})${NC}"
    else
        echo -e "  ${YELLOW}–${NC}  $(basename $f)  ${YELLOW}(not built)${NC}"
    fi
done

echo
echo -e "  ${BOLD}How to use:${NC}"
echo
echo "  Binary     → ./dist/${APP_NAME}"
echo "  Install    → sudo dpkg -i dist/${APP_NAME}_${APP_VERSION}_amd64.deb"
echo "  Portable   → ./dist/${APP_NAME}-${APP_VERSION}-x86_64.AppImage"
echo
echo -e "  ${BOLD}Upload all three to GitHub Releases!${NC}"
echo
echo -e "  Made by ${BOLD}${APP_AUTHOR}${NC} — ${CYAN}@${APP_HANDLE}${NC}"
echo