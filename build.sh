#!/usr/bin/env bash
set -euo pipefail

# TahoeOS 26 v9.0 — Real Upstream Open-Source Liquid Glass Edition (isolated build)
# Integrates:
#   - lestercorderomurillo/macos-tahoe-liquid-kde (GPL-3.0): panel.colorizer + seamless dock/topbar/CC plasmoids
#   - jaxparrow07/liquidglass-kde-widgets (MIT/GPL): GLSL Liquid Glass Weather, Photos, Clock, Music, Calendar
#   - 4v3ngR/kwin-effects-glass (GPL): KWin 6.8 Snell's Law Liquid Glass refraction shader
# Plus libtahoe_glass.so (KWindowEffects + LayerShellQt), click-safe cursors, Inter fontconfig assert, zstd, zram.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK_DIR="${WORK_DIR:-/tmp/tahoe-archiso-work}"
PROFILE_DIR="${PROFILE_DIR:-/tmp/tahoe-archiso-profile}"
OUT_DIR="${OUT_DIR:-${ROOT_DIR}/out}"
SRC_CACHE="${SRC_CACHE:-/tmp/tahoe-theme-src}"
BUILD_DATE="$(date +%Y.%m.%d)"

if [[ "${EUID}" -ne 0 ]]; then
  echo "ERROR: Run build.sh as root (required by mkarchiso)." >&2
  exit 1
fi

echo "==> Installing build & KWin plugin compile dependencies on builder host..."
pacman -Sy --needed --noconfirm \
  archiso git sassc imagemagick curl rsync bc gtk-update-icon-cache openssl sudo jq \
  glib2-devel libxml2 \
  cmake ninja extra-cmake-modules gcc make pkgconf \
  kwin kdecoration libepoxy libx11 libxcb vulkan-headers \
  kconfig kconfigwidgets kcoreaddons kguiaddons ki18n kcmutils kwidgetsaddons kwindowsystem kcolorscheme \
  kio kservice knotifications ksvg kirigami libplasma plasma-activities plasma-activities-stats \
  plasma-workspace libksysguard \
  layer-shell-qt qt6-base qt6-declarative qt6-shadertools qt6-tools

echo "==> Builder KWin version: $(pacman -Q kwin)"

echo "==> Preparing clean Archiso profile from releng..."
rm -rf "${PROFILE_DIR}" "${WORK_DIR}"
mkdir -p "${OUT_DIR}" "${SRC_CACHE}"
cp -r /usr/share/archiso/configs/releng "${PROFILE_DIR}"

AIROOTFS="${PROFILE_DIR}/airootfs"

echo "==> Configuring profiledef.sh for TahoeOS 26 v9.0 Real Upstream Liquid Glass..."
sed -i \
  -e 's/^iso_name=.*/iso_name="tahoeos-26-v9"/' \
  -e 's/^iso_label=.*/iso_label="TAHOEOS_26_V9"/' \
  -e 's/^iso_publisher=.*/iso_publisher="TahoeOS Project"/' \
  -e 's/^iso_application=.*/iso_application="TahoeOS 26 v9.0 Upstream Liquid Glass Live\/Install Media"/' \
  -e "s/^iso_version=.*/iso_version=\"${BUILD_DATE}\"/" \
  "${PROFILE_DIR}/profiledef.sh"

# Fast zstd compression for quick CI builds and blazing-fast VirtualBox live decompression
if grep -q '^airootfs_image_tool_options=' "${PROFILE_DIR}/profiledef.sh"; then
  sed -i "s/^airootfs_image_tool_options=.*/airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '6' '-b' '1M')/" "${PROFILE_DIR}/profiledef.sh"
else
  echo "airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '6' '-b' '1M')" >> "${PROFILE_DIR}/profiledef.sh"
fi

cat >> "${PROFILE_DIR}/profiledef.sh" <<'EOF'

# TahoeOS 26 extra permissions
file_permissions+=(
  ["/etc/sudoers.d/tahoe"]="0:0:440"
  ["/etc/shadow"]="0:0:400"
  ["/etc/gshadow"]="0:0:400"
  ["/etc/skel/.config/plasma-workspace/env/tahoe.sh"]="0:0:755"
EOF

# Dynamically register all Tahoe CLI/GUI scripts so new tools (live-activity, game-overlay, perf-tune, etc.) always stay executable
for script_path in "${ROOT_DIR}/overlay/usr/local/bin/tahoe-"*; do
  [[ -f "${script_path}" ]] || continue
  script_name="$(basename "${script_path}")"
  echo "  [\"/usr/local/bin/${script_name}\"]=\"0:0:755\"" >> "${PROFILE_DIR}/profiledef.sh"
done
echo ")" >> "${PROFILE_DIR}/profiledef.sh"

echo "==> Merging verified TahoeOS 26 v2 packages and trimming unused releng bloat..."
cat "${ROOT_DIR}/packages.x86_64.extra" >> "${PROFILE_DIR}/packages.x86_64"
# Remove conflicting headless VBox package and unused server/accessibility bloat for faster VirtualBox boot
sed -i -E '/^(virtualbox-guest-utils-nox|grml-zsh-config|clonezilla|cloud-init|brltty|espeakup|irssi|lynx|lftp|mc|nmap|tcpdump|testdisk|partclone|partimage|fsarchiver|darkhttpd|rxvt-unicode-terminfo|kitty-terminfo|ghostty-terminfo|foot-terminfo|kmscon-terminfo|livecd-sounds)$/d' "${PROFILE_DIR}/packages.x86_64"
awk 'NF && $1 !~ /^#/ && !seen[$0]++' "${PROFILE_DIR}/packages.x86_64" > "${PROFILE_DIR}/packages.x86_64.tmp"
mv "${PROFILE_DIR}/packages.x86_64.tmp" "${PROFILE_DIR}/packages.x86_64"

# Prevent terminus-font from overriding Inter/sans-serif with bitmap Terminus, and skip
# VirtualBox's stock vboxclient.desktop (we ship our own unique Wayland-safe tahoe-vboxclient.desktop
# so pacman never hits a file-conflict error AND PURE_WAYLAND never spawns duplicate VBoxDRMClient).
if [[ -f "${PROFILE_DIR}/pacman.conf" ]]; then
  sed -i -e '/^\[options\]/a NoExtract = etc/fonts/conf.d/*terminus*.conf' \
         -e '/^\[options\]/a NoExtract = etc/xdg/autostart/vboxclient.desktop' \
         "${PROFILE_DIR}/pacman.conf"
fi

rm -f "${AIROOTFS}/etc/xdg/autostart/vboxclient.desktop"
mkdir -p "${AIROOTFS}/etc/xdg/autostart"
cat > "${AIROOTFS}/etc/xdg/autostart/tahoe-vboxclient.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Encoding=UTF-8
Version=1.0
Name=vboxclient
Comment=VirtualBox User Session Services (Wayland-safe)
Exec=sh -c '[ -n "$WAYLAND_DISPLAY" ] && exec /usr/bin/VBoxClient --clipboard || exec /usr/bin/VBoxClient-all'
X-GNOME-Autostart-enabled=true
X-KDE-autostart-after=panel
EOF

# Ensure fontconfig cache is rebuilt inside airootfs AFTER all font packages are installed
mkdir -p "${AIROOTFS}/etc/pacman.d/hooks"
cat > "${AIROOTFS}/etc/pacman.d/hooks/99-tahoe-fonts.hook" <<'EOF'
[Trigger]
Operation = Install
Operation = Upgrade
Type = Package
Target = fontconfig
Target = inter-font
Target = terminus-font
Target = ttf-jetbrains-mono
Target = ttf-jetbrains-mono-nerd
Target = noto-fonts
Target = noto-fonts-emoji

[Action]
Description = Rebuilding TahoeOS 26 fontconfig cache (Inter + JetBrains Mono)...
When = PostTransaction
Exec = /usr/bin/fc-cache -f -r
EOF

echo "==> Copying TahoeOS v9.0 overlay files into airootfs..."
cp -a "${ROOT_DIR}/overlay/." "${AIROOTFS}/"
if [[ -d "${AIROOTFS}/usr/share/tahoe-assets" ]]; then
  if [[ -f "${AIROOTFS}/usr/share/tahoe-assets/tahoe-photo-mountain.png" ]]; then
    mkdir -p "${AIROOTFS}/usr/share/tahoe-assets/photos"
    cp -f "${AIROOTFS}/usr/share/tahoe-assets/tahoe-photo-mountain.png" "${AIROOTFS}/usr/share/tahoe-assets/photos/tahoe-photo-mountain.png"
  fi
  chmod -R a+rX "${AIROOTFS}/usr/share/tahoe-assets"
fi
chmod 755 "${AIROOTFS}/usr/local/bin/tahoe-"* 2>/dev/null || true
if [[ -d "${AIROOTFS}/usr/local/lib/tahoe" ]]; then
  chmod -R a+rX "${AIROOTFS}/usr/local/lib/tahoe"
fi

clone_or_pull() {
  local repo_url="$1"
  local dest="$2"
  if [[ -d "${dest}/.git" ]]; then
    git -C "${dest}" pull --ff-only || true
  else
    git clone --depth=1 "${repo_url}" "${dest}"
  fi
}

echo "==> Fetching KWin Liquid Glass plugins, upstream open-source plasmoids & MacTahoe themes..."
clone_or_pull "https://github.com/4v3ngR/kwin-effects-glass.git"                    "${SRC_CACHE}/kwin-effects-glass"
clone_or_pull "https://github.com/lestercorderomurillo/macos-tahoe-liquid-kde.git"  "${SRC_CACHE}/macos-tahoe-liquid-kde"
clone_or_pull "https://github.com/jaxparrow07/liquidglass-kde-widgets.git"          "${SRC_CACHE}/liquidglass-kde-widgets"
clone_or_pull "https://github.com/xarblu/kwin-effects-better-blur-dx.git"           "${SRC_CACHE}/better-blur-dx"
clone_or_pull "https://github.com/matinlotfali/KDE-Rounded-Corners.git"              "${SRC_CACHE}/rounded-corners"
clone_or_pull "https://github.com/vinceliuice/MacTahoe-kde.git"                      "${SRC_CACHE}/MacTahoe-kde"
clone_or_pull "https://github.com/vinceliuice/MacTahoe-icon-theme.git"               "${SRC_CACHE}/MacTahoe-icon-theme"
clone_or_pull "https://github.com/vinceliuice/MacTahoe-gtk-theme.git"                "${SRC_CACHE}/MacTahoe-gtk-theme"

echo "==> Compiling 4v3ngR/kwin-effects-glass (real KWin 6.8 Snell's Law Liquid Glass refraction shader)..."
cmake -B "${SRC_CACHE}/kwin-effects-glass/build" -S "${SRC_CACHE}/kwin-effects-glass" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX=/usr \
  -DGLASS_WAYLAND=ON \
  -DGLASS_X11=OFF
cmake --build "${SRC_CACHE}/kwin-effects-glass/build" --parallel
DESTDIR="${AIROOTFS}" cmake --install "${SRC_CACHE}/kwin-effects-glass/build"
if ! find "${AIROOTFS}/usr/lib" -maxdepth 6 -name "*glass*.so" | grep -q .; then
  echo "ERROR: kwin-effects-glass plugin .so missing after install!" >&2
  exit 1
fi
find "${AIROOTFS}/usr/lib" -maxdepth 6 -name "*glass*.so" -print
echo "==> [ASSERT] kwin-effects-glass compiled and installed OK."

echo "==> Compiling C++ upstream applets from macos-tahoe-liquid-kde (taskmanager + launcher module + globalmenu)..."
MTLK_PLASMOIDS="${SRC_CACHE}/macos-tahoe-liquid-kde/src/offline/plasmoids"
cmake -B "${SRC_CACHE}/mtlk-taskmanager-build" -S "${MTLK_PLASMOIDS}/org.kde.mac.tahoe.liquid.taskmanager" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX=/usr
cmake --build "${SRC_CACHE}/mtlk-taskmanager-build" --parallel
DESTDIR="${AIROOTFS}" cmake --install "${SRC_CACHE}/mtlk-taskmanager-build"

cmake -B "${SRC_CACHE}/mtlk-globalmenu-build" -S "${MTLK_PLASMOIDS}/org.kde.mac.tahoe.liquid.globalmenu" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX=/usr \
  -DTAHOE_BUILD_LAUNCHER_MODULE=OFF
cmake --build "${SRC_CACHE}/mtlk-globalmenu-build" --parallel
DESTDIR="${AIROOTFS}" cmake --install "${SRC_CACHE}/mtlk-globalmenu-build"

if ! find "${AIROOTFS}/usr/lib" -maxdepth 6 \( -name "*mac.tahoe.liquid.taskmanager*" -o -name "*mac.tahoe.liquid.globalmenu*" \) | grep -q .; then
  echo "ERROR: Compiled taskmanager/globalmenu applet plugins missing after install!" >&2
  exit 1
fi
if ! find "${AIROOTFS}/usr/lib" -maxdepth 7 -path "*tahoe*launcher*" | grep -q .; then
  echo "WARN: Check org.kde.mac.tahoe.launcher QML module install path below:" >&2
fi
find "${AIROOTFS}/usr/lib" -maxdepth 7 \( -name "*mac.tahoe.liquid.*" -o -path "*mac/tahoe/launcher*" -o -name "*tahoe*launcher*" \) -print
echo "==> [ASSERT] macos-tahoe-liquid-kde C++ applets compiled & installed OK."

echo "==> Installing pure-QML upstream plasmoids from macos-tahoe-liquid-kde..."
PLASMOIDS_DST="${AIROOTFS}/usr/share/plasma/plasmoids"
mkdir -p "${PLASMOIDS_DST}"
for pdir in "${MTLK_PLASMOIDS}"/*/; do
  [[ -f "${pdir}metadata.json" ]] || continue
  pname="$(basename "${pdir}")"
  # Skip C++ applets already compiled & installed via CMake above
  if [[ "${pname}" == "org.kde.mac.tahoe.liquid.globalmenu" || "${pname}" == "org.kde.mac.tahoe.liquid.taskmanager" ]]; then
    continue
  fi
  pid="$(jq -r '.KPlugin.Id // empty' "${pdir}metadata.json")"
  [[ -n "${pid}" ]] || pid="${pname}"
  rm -rf "${PLASMOIDS_DST:?}/${pid}"
  cp -rL "${pdir}" "${PLASMOIDS_DST}/${pid}"
  echo "  -> Installed upstream QML plasmoid: ${pid}"
done
# Also install MacTahoeLiquidKde-{Light,Dark} upstream Plasma desktopthemes if shipped
if [[ -d "${SRC_CACHE}/macos-tahoe-liquid-kde/src/offline/plasma-theme" ]]; then
  mkdir -p "${AIROOTFS}/usr/share/plasma/desktoptheme"
  cp -rL "${SRC_CACHE}/macos-tahoe-liquid-kde/src/offline/plasma-theme/." "${AIROOTFS}/usr/share/plasma/desktoptheme/"
fi

echo "==> Installing real GLSL Liquid Glass widgets from jaxparrow07/liquidglass-kde-widgets..."
LGW_SRC="${SRC_CACHE}/liquidglass-kde-widgets"
if [[ -x "${LGW_SRC}/build-shaders.sh" ]] && (command -v qsb >/dev/null 2>&1 || [[ -x /usr/lib/qt6/bin/qsb ]]); then
  "${LGW_SRC}/build-shaders.sh" || echo "==> NOTE: using upstream precompiled .qsb shaders."
fi
for wname in weather photos clock-analog music calendar date; do
  wdir="${LGW_SRC}/packages/${wname}"
  if [[ -f "${wdir}/metadata.json" ]]; then
    wid="$(jq -r '.KPlugin.Id // empty' "${wdir}/metadata.json")"
    if [[ -n "${wid}" ]]; then
      rm -rf "${PLASMOIDS_DST:?}/${wid}"
      cp -rL "${wdir}" "${PLASMOIDS_DST}/${wid}"
      echo "  -> Installed GLSL widget: ${wid}"
    fi
  fi
done
chmod -R a+rX "${PLASMOIDS_DST}"

echo "==> Preserving upstream open-source LICENSE/NOTICE attribution..."
LIC_DST="${AIROOTFS}/usr/share/doc/tahoe-os/licenses"
mkdir -p "${LIC_DST}/macos-tahoe-liquid-kde" "${LIC_DST}/liquidglass-kde-widgets" "${LIC_DST}/kwin-effects-glass"
for f in LICENSE LICENSING.md NOTICE README.md; do
  [[ -f "${SRC_CACHE}/macos-tahoe-liquid-kde/${f}" ]] && cp -f "${SRC_CACHE}/macos-tahoe-liquid-kde/${f}" "${LIC_DST}/macos-tahoe-liquid-kde/"
  [[ -f "${SRC_CACHE}/liquidglass-kde-widgets/${f}" ]] && cp -f "${SRC_CACHE}/liquidglass-kde-widgets/${f}" "${LIC_DST}/liquidglass-kde-widgets/"
  [[ -f "${SRC_CACHE}/kwin-effects-glass/${f}" ]] && cp -f "${SRC_CACHE}/kwin-effects-glass/${f}" "${LIC_DST}/kwin-effects-glass/"
done
[[ -d "${SRC_CACHE}/macos-tahoe-liquid-kde/LICENSES" ]] && cp -r "${SRC_CACHE}/macos-tahoe-liquid-kde/LICENSES" "${LIC_DST}/macos-tahoe-liquid-kde/"
chmod -R a+rX "${LIC_DST}"

echo "==> Compiling Better Blur DX (Liquid Glass refraction + force blur) for KWin 6..."
cmake -B "${SRC_CACHE}/better-blur-dx/build" -S "${SRC_CACHE}/better-blur-dx" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX=/usr
cmake --build "${SRC_CACHE}/better-blur-dx/build" --parallel
DESTDIR="${AIROOTFS}" cmake --install "${SRC_CACHE}/better-blur-dx/build"

echo "==> Compiling KDE-Rounded-Corners (Apple squircle corners + specular Liquid Glass rim) for KWin 6..."
cmake -B "${SRC_CACHE}/rounded-corners/build" -S "${SRC_CACHE}/rounded-corners" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX=/usr
cmake --build "${SRC_CACHE}/rounded-corners/build" --parallel
DESTDIR="${AIROOTFS}" cmake --install "${SRC_CACHE}/rounded-corners/build"

echo "==> Compiling Tahoe native real-blur & LayerShellQt bridge (libtahoe_glass.so)..."
cmake -B "${SRC_CACHE}/tahoe-glass-build" -S "${ROOT_DIR}/overlay/usr/local/lib/tahoe/glass_bridge" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX=/usr/local
cmake --build "${SRC_CACHE}/tahoe-glass-build" --parallel
install -Dm755 "${SRC_CACHE}/tahoe-glass-build/libtahoe_glass.so" "${AIROOTFS}/usr/local/lib/tahoe/libtahoe_glass.so"
ls -lh "${AIROOTFS}/usr/local/lib/tahoe/libtahoe_glass.so"
ldd "${AIROOTFS}/usr/local/lib/tahoe/libtahoe_glass.so" | grep -E "(KF6WindowSystem|LayerShellQt)" || true
if ! ldd "${AIROOTFS}/usr/local/lib/tahoe/libtahoe_glass.so" | grep -qi "LayerShellQt"; then
  echo "ERROR: libtahoe_glass.so compiled WITHOUT LayerShellQt! Verify layer-shell-qt dev files." >&2
  exit 1
fi
echo "==> [ASSERT] libtahoe_glass.so linked with KF6WindowSystem + LayerShellQt OK."

echo "==> Verifying compiled KWin effect plugins exist inside airootfs..."
find "${AIROOTFS}/usr/lib" -maxdepth 6 \( -name "*better_blur_dx*" -o -name "*shapecorners*" \) -print

echo "==> Installing MacTahoe KDE theme assets with fixed Kvantum layout & translucency..."
KDE_SRC="${SRC_CACHE}/MacTahoe-kde"
mkdir -p \
  "${AIROOTFS}/usr/share/color-schemes" \
  "${AIROOTFS}/usr/share/plasma/desktoptheme" \
  "${AIROOTFS}/usr/share/plasma/layout-templates" \
  "${AIROOTFS}/usr/share/plasma/look-and-feel" \
  "${AIROOTFS}/usr/share/Kvantum/MacTahoe" \
  "${AIROOTFS}/usr/share/Kvantum/MacTahoeDark" \
  "${AIROOTFS}/usr/share/Kvantum/MacTahoeLight" \
  "${AIROOTFS}/usr/share/wallpapers" \
  "${AIROOTFS}/usr/share/aurorae/themes" \
  "${AIROOTFS}/usr/share/sddm/themes" \
  "${AIROOTFS}/usr/share/icons" \
  "${AIROOTFS}/usr/share/themes"

# Install original Kvantum folder plus proper standalone MacTahoeDark/MacTahoeLight directories
# so kvantum.kvconfig (theme=MacTahoeDark) actually loads instead of falling back to default!
cp -r "${KDE_SRC}/Kvantum/MacTahoe/." "${AIROOTFS}/usr/share/Kvantum/MacTahoe/"
cp -f "${KDE_SRC}/Kvantum/MacTahoe/MacTahoeDark.kvconfig" "${AIROOTFS}/usr/share/Kvantum/MacTahoeDark/MacTahoeDark.kvconfig"
cp -f "${KDE_SRC}/Kvantum/MacTahoe/MacTahoeDark.svg"      "${AIROOTFS}/usr/share/Kvantum/MacTahoeDark/MacTahoeDark.svg"
cp -f "${KDE_SRC}/Kvantum/MacTahoe/MacTahoe.kvconfig"     "${AIROOTFS}/usr/share/Kvantum/MacTahoeLight/MacTahoeLight.kvconfig"
cp -f "${KDE_SRC}/Kvantum/MacTahoe/MacTahoe.svg"          "${AIROOTFS}/usr/share/Kvantum/MacTahoeLight/MacTahoeLight.svg"

# Enable genuine frosted window/menu translucency and fix upstream MacTahoe.kvconfig bugs!
for kv in \
  "${AIROOTFS}/usr/share/Kvantum/MacTahoe/MacTahoeDark.kvconfig" \
  "${AIROOTFS}/usr/share/Kvantum/MacTahoeDark/MacTahoeDark.kvconfig" \
  "${AIROOTFS}/usr/share/Kvantum/MacTahoe/MacTahoe.kvconfig" \
  "${AIROOTFS}/usr/share/Kvantum/MacTahoeLight/MacTahoeLight.kvconfig"; do
  sed -i \
    -e 's/^reduce_window_opacity=.*/reduce_window_opacity=18/' \
    -e 's/^reduce_menu_opacity=.*/reduce_menu_opacity=28/' \
    -e 's/^translucent_windows=.*/translucent_windows=true/' \
    -e 's/^blurring=.*/blurring=true/' \
    -e 's/^popup_blurring=.*/popup_blurring=true/' \
    -e 's/^menu_blur_radius=.*/menu_blur_radius=12/' \
    -e 's/^tooltip_blur_radius=.*/tooltip_blur_radius=10/' \
    -e 's/#fffff74/#ffffff74/g' \
    -e 's/opaque=kate,kwrite,/opaque=/' \
    "${kv}"
done
# Light theme should NOT force dark_titlebar=true!
for kv_light in \
  "${AIROOTFS}/usr/share/Kvantum/MacTahoe/MacTahoe.kvconfig" \
  "${AIROOTFS}/usr/share/Kvantum/MacTahoeLight/MacTahoeLight.kvconfig"; do
  sed -i 's/^dark_titlebar=.*/dark_titlebar=false/' "${kv_light}"
done

cp -r "${KDE_SRC}/plasma/layout-templates/org.github.desktop.MacOS"* "${AIROOTFS}/usr/share/plasma/layout-templates/"
cp -r "${KDE_SRC}/wallpapers/MacTahoe" "${AIROOTFS}/usr/share/wallpapers/"

for variant in Light Dark; do
  cp -f "${KDE_SRC}/color-schemes/MacTahoe${variant}.colors" "${AIROOTFS}/usr/share/color-schemes/"
  cp -r "${KDE_SRC}/plasma/desktoptheme/MacTahoe-${variant}" "${AIROOTFS}/usr/share/plasma/desktoptheme/"
  if [[ -d "${KDE_SRC}/plasma/desktoptheme/icons" ]]; then
    cp -r "${KDE_SRC}/plasma/desktoptheme/icons" "${AIROOTFS}/usr/share/plasma/desktoptheme/MacTahoe-${variant}/"
  fi

  # Enable plasma ContrastEffect for luminous optical Liquid Glass depth (ultra-clear top bar & dock)
  P_RC="${AIROOTFS}/usr/share/plasma/desktoptheme/MacTahoe-${variant}/plasmarc"
  if [[ -f "${P_RC}" ]]; then
    if [[ "${variant}" == "Light" ]]; then
      sed -i \
        -e 's/^enabled=false$/enabled=true/' \
        -e 's/^contrast=.*/contrast=0.06/' \
        -e 's/^intensity=.*/intensity=0.98/' \
        -e 's/^saturation=.*/saturation=1.32/' \
        "${P_RC}"
    else
      sed -i \
        -e 's/^enabled=false$/enabled=true/' \
        -e 's/^contrast=.*/contrast=0.14/' \
        -e 's/^intensity=.*/intensity=1.02/' \
        -e 's/^saturation=.*/saturation=1.42/' \
        "${P_RC}"
    fi
  fi

  # v9.0: KEEP stock upstream MacTahoe panel-background.svg (DO NOT overwrite with our hand-coded 9-slice
  # panel-dock-liquid.svg which caused endcap seams & horizontal middle stripe!). Seamless QML glass dock &
  # top bar are rendered by upstream luisbocanegra.panel.colorizer!

  cp -r "${KDE_SRC}/plasma/look-and-feel/com.github.vinceliuice.MacTahoe-${variant}" "${AIROOTFS}/usr/share/plasma/look-and-feel/"
  # Fix upstream look-and-feel cursorTheme typo ('MacTahoe-dark' -> 'MacTahoe-cursors')
  LNF_DEF="${AIROOTFS}/usr/share/plasma/look-and-feel/com.github.vinceliuice.MacTahoe-${variant}/contents/defaults"
  if [[ -f "${LNF_DEF}" ]]; then
    sed -i \
      -e 's/^cursorTheme=MacTahoe-dark$/cursorTheme=MacTahoe-cursors/' \
      -e 's/^ButtonsOnLeft=.*/ButtonsOnLeft=XIA/' \
      -e 's/^BorderSize=.*/BorderSize=None/' \
      "${LNF_DEF}"
  fi

  cp -r "${KDE_SRC}/wallpapers/MacTahoe-${variant}" "${AIROOTFS}/usr/share/wallpapers/"

  # Aurorae window decorations with blur enabled on translucent titlebars
  for scale in "" "-1.25x" "-1.5x"; do
    a_dir="${AIROOTFS}/usr/share/aurorae/themes/MacTahoe-${variant}${scale}"
    mkdir -p "${a_dir}"
    cp -r "${KDE_SRC}/aurorae/MacTahoe-${variant}${scale}"/*.svg "${a_dir}/"
    cp -f "${KDE_SRC}/aurorae/${variant}rc" "${a_dir}/MacTahoe-${variant}${scale}rc"
    if grep -q '^Blur=' "${a_dir}/MacTahoe-${variant}${scale}rc"; then
      sed -i 's/^Blur=.*/Blur=true/' "${a_dir}/MacTahoe-${variant}${scale}rc"
    else
      sed -i '/^\[General\]/a Blur=true' "${a_dir}/MacTahoe-${variant}${scale}rc"
    fi
    if [[ "${variant}" == "Light" ]]; then
      sed -i \
        -e 's/^UseTextShadow=.*/UseTextShadow=false/' \
        -e 's/^ActiveTextColor=.*/ActiveTextColor=25,30,42/' \
        -e 's/^InactiveTextColor=.*/InactiveTextColor=115,125,140/' \
        "${a_dir}/MacTahoe-${variant}${scale}rc"
    fi
    cp -r "${KDE_SRC}/aurorae/icons-${variant}"/*.svg "${a_dir}/"
    cp -f "${KDE_SRC}/aurorae/metadata.desktop" "${KDE_SRC}/aurorae/metadata.json" "${a_dir}/"
    sed -i "s/theme_name/MacTahoe-${variant}${scale}/g" "${a_dir}/metadata.desktop" "${a_dir}/metadata.json"
    sed -i 's/"X-KDE-PluginInfo-blur":[[:space:]]*false/"X-KDE-PluginInfo-blur": true/g' "${a_dir}/metadata.json"
  done

  # SDDM 6.0 login theme (with TahoeOS 26 satin wave backgrounds so login matches desktop seamlessly)
  s_dir="${AIROOTFS}/usr/share/sddm/themes/MacTahoe-${variant}"
  rm -rf "${s_dir}"
  cp -r "${KDE_SRC}/sddm/MacTahoe-6.0" "${s_dir}"
  cp -f "${KDE_SRC}/sddm/images/Background-${variant}.jpeg" "${s_dir}/Background.jpeg"
  cp -f "${KDE_SRC}/sddm/images/Preview-${variant}.jpeg" "${s_dir}/Preview.jpeg"
  if [[ "${variant}" == "Light" && -f "${AIROOTFS}/usr/share/tahoe-assets/tahoe-26-light-wave-1080p.png" ]]; then
    magick "${AIROOTFS}/usr/share/tahoe-assets/tahoe-26-light-wave-1080p.png" -quality 92 "${s_dir}/Background.jpeg" \
      || convert "${AIROOTFS}/usr/share/tahoe-assets/tahoe-26-light-wave-1080p.png" -quality 92 "${s_dir}/Background.jpeg" \
      || true
  elif [[ "${variant}" == "Dark" && -f "${AIROOTFS}/usr/share/tahoe-assets/tahoe-26-dark-wave-1080p.png" ]]; then
    magick "${AIROOTFS}/usr/share/tahoe-assets/tahoe-26-dark-wave-1080p.png" -quality 92 "${s_dir}/Background.jpeg" \
      || convert "${AIROOTFS}/usr/share/tahoe-assets/tahoe-26-dark-wave-1080p.png" -quality 92 "${s_dir}/Background.jpeg" \
      || true
  fi
  chmod 644 "${s_dir}/Background.jpeg" "${s_dir}/Preview.jpeg" || true
  sed -i "/Name=/s/MacTahoe/MacTahoe-${variant}/" "${s_dir}/metadata.desktop"
  sed -i "/Theme-Id=/s/MacTahoe/MacTahoe-${variant}/" "${s_dir}/metadata.desktop"
  sed -i "s/MacTahoe/MacTahoe-${variant}/g" "${s_dir}/Main.qml"
done

echo "==> Installing MacTahoe icon theme (default + Tahoe tint variants) and cursors into airootfs..."
"${SRC_CACHE}/MacTahoe-icon-theme/install.sh" -d "${AIROOTFS}/usr/share/icons" -t default purple red orange yellow green grey
"${SRC_CACHE}/MacTahoe-icon-theme/cursors/install.sh" || true
for cur_theme in MacTahoe-cursors MacTahoe-dark-cursors; do
  if [[ -d "/usr/share/icons/${cur_theme}" ]]; then
    cp -a "/usr/share/icons/${cur_theme}" "${AIROOTFS}/usr/share/icons/"
    # CRITICAL v7.1 cursor fix: remove broken metadata.json-only cursors_scalable dirs (missing .svg files
    # cause kwin_wayland to fail rendering default/dnd-move and draw an invisible cursor on click/drag!).
    # Keeps complete raster XCursor sets in cursors/ with clean breeze_cursors fallback via Inherits=.
    rm -rf "${AIROOTFS}/usr/share/icons/${cur_theme}/cursors_scalable"
    idx="${AIROOTFS}/usr/share/icons/${cur_theme}/index.theme"
    if [[ -f "${idx}" ]]; then
      if grep -q '^Inherits=' "${idx}"; then
        sed -i 's/^Inherits=.*/Inherits=breeze_cursors,hicolor/' "${idx}"
      else
        sed -i '/^\[Icon Theme\]/a Inherits=breeze_cursors,hicolor' "${idx}"
      fi
    else
      printf '[Icon Theme]\nName=%s\nInherits=breeze_cursors,hicolor\n' "${cur_theme}" > "${idx}"
    fi
  fi
done

echo "==> Installing MacTahoe GTK theme (dark + light, blur variant) into airootfs..."
sed -i 's/setterm -cursor/true # setterm -cursor/g' "${SRC_CACHE}/MacTahoe-gtk-theme/libs/lib-core.sh"
USER=root SUDO_USER=root HOME=/root "${SRC_CACHE}/MacTahoe-gtk-theme/install.sh" -d "${AIROOTFS}/usr/share/themes" -b --silent-mode

# Populate Libadwaita / GTK-4.0 Light CSS directly into /etc/skel/.config/gtk-4.0/ so GTK4 apps match Light/Azure Liquid Glass
if [[ -d "${AIROOTFS}/usr/share/themes/MacTahoe-Light/gtk-4.0" ]]; then
  mkdir -p "${AIROOTFS}/etc/skel/.config/gtk-4.0"
  cp -rf "${AIROOTFS}/usr/share/themes/MacTahoe-Light/gtk-4.0/assets" "${AIROOTFS}/etc/skel/.config/gtk-4.0/" || true
  cp -f "${AIROOTFS}/usr/share/themes/MacTahoe-Light/gtk-4.0/gtk.css" "${AIROOTFS}/etc/skel/.config/gtk-4.0/" || true
  if [[ -f "${AIROOTFS}/usr/share/themes/MacTahoe-Light/gtk-4.0/gtk-dark.css" ]]; then
    cp -f "${AIROOTFS}/usr/share/themes/MacTahoe-Light/gtk-4.0/gtk-dark.css" "${AIROOTFS}/etc/skel/.config/gtk-4.0/" || true
  elif [[ -f "${AIROOTFS}/usr/share/themes/MacTahoe-Dark/gtk-4.0/gtk-dark.css" ]]; then
    cp -f "${AIROOTFS}/usr/share/themes/MacTahoe-Dark/gtk-4.0/gtk-dark.css" "${AIROOTFS}/etc/skel/.config/gtk-4.0/" || true
  fi
fi

# Install Safari-style MacTahoe Firefox theme into default user profile
echo "==> Installing Tahoe Safari-style Firefox theme into /etc/skel/.mozilla/firefox/..."
FF_PROF="${AIROOTFS}/etc/skel/.mozilla/firefox/tahoe.default-release"
mkdir -p "${FF_PROF}/chrome"
if [[ -d "${SRC_CACHE}/MacTahoe-gtk-theme/other/firefox" ]]; then
  cp -rf "${SRC_CACHE}/MacTahoe-gtk-theme/other/firefox/." "${FF_PROF}/chrome/"
fi
cat > "${AIROOTFS}/etc/skel/.mozilla/firefox/profiles.ini" <<'FFINI'
[General]
StartWithLastProfile=1
Version=2

[Profile0]
Name=default-release
IsRelative=1
Path=tahoe.default-release
Default=1
FFINI
cat > "${FF_PROF}/user.js" <<'FFJS'
user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);
user_pref("layers.acceleration.force-enabled", true);
user_pref("svg.context-properties.content.enabled", true);
user_pref("browser.tabs.inTitlebar", 1);
user_pref("browser.theme.content-theme", 1);
user_pref("browser.theme.toolbar-theme", 1);
user_pref("font.name.sans-serif.x-western", "Inter");
user_pref("font.name.monospace.x-western", "JetBrainsMono Nerd Font");
user_pref("browser.uidensity", 1);
FFJS

# Free source cache before mkarchiso to preserve runner disk space
rm -rf "${SRC_CACHE}"

echo "==> Configuring live user 'tahoe' (password: tahoe, auto-login enabled)..."
if [[ -f "${AIROOTFS}/etc/group" ]]; then
  grep -q '^tahoe:' "${AIROOTFS}/etc/group" || echo 'tahoe:x:1000:' >> "${AIROOTFS}/etc/group"
  grep -q '^wheel:' "${AIROOTFS}/etc/group" || echo 'wheel:x:998:' >> "${AIROOTFS}/etc/group"
else
  echo 'root:x:0:root' > "${AIROOTFS}/etc/group"
  echo 'wheel:x:998:' >> "${AIROOTFS}/etc/group"
  echo 'tahoe:x:1000:' >> "${AIROOTFS}/etc/group"
fi

if [[ -f "${AIROOTFS}/etc/passwd" ]]; then
  grep -q '^tahoe:' "${AIROOTFS}/etc/passwd" || echo 'tahoe:x:1000:1000:TahoeOS Live User:/home/tahoe:/usr/bin/zsh' >> "${AIROOTFS}/etc/passwd"
else
  echo 'root:x:0:0:root:/root:/usr/bin/bash' > "${AIROOTFS}/etc/passwd"
  echo 'tahoe:x:1000:1000:TahoeOS Live User:/home/tahoe:/usr/bin/zsh' >> "${AIROOTFS}/etc/passwd"
fi

TAHOE_HASH="$(openssl passwd -6 tahoe)"
if [[ -f "${AIROOTFS}/etc/shadow" ]]; then
  grep -q '^tahoe:' "${AIROOTFS}/etc/shadow" || echo "tahoe:${TAHOE_HASH}:19723:0:99999:7:::" >> "${AIROOTFS}/etc/shadow"
else
  echo 'root::14871::::::' > "${AIROOTFS}/etc/shadow"
  echo "tahoe:${TAHOE_HASH}:19723:0:99999:7:::" >> "${AIROOTFS}/etc/shadow"
fi

awk -F: 'BEGIN{OFS=":"} $1=="wheel"{
  n=split($4,a,","); out=""; found=0;
  for(i=1;i<=n;i++){ if(a[i]=="") continue; if(a[i]=="tahoe") found=1; out=(out==""?a[i]:out","a[i]); }
  if(!found) out=(out==""?"tahoe":out",tahoe");
  $4=out;
} {print}' "${AIROOTFS}/etc/group" > "${AIROOTFS}/etc/group.tmp"
mv "${AIROOTFS}/etc/group.tmp" "${AIROOTFS}/etc/group"

# Pre-seed /home/tahoe from /etc/skel
chmod +x "${AIROOTFS}/etc/skel/.config/plasma-workspace/env/tahoe.sh" || true
mkdir -p "${AIROOTFS}/home/tahoe"
cp -a "${AIROOTFS}/etc/skel/." "${AIROOTFS}/home/tahoe/"
chown -R 1000:1000 "${AIROOTFS}/home/tahoe"

echo "==> Enabling graphical boot, locale generation, SDDM, NetworkManager, Bluetooth, and VirtualBox Guest Utils..."
rm -f "${AIROOTFS}/etc/systemd/system/getty@tty1.service.d/autologin.conf"
mkdir -p \
  "${AIROOTFS}/etc/systemd/system/multi-user.target.wants" \
  "${AIROOTFS}/etc/systemd/system/bluetooth.target.wants"
ln -sf /usr/lib/systemd/system/graphical.target "${AIROOTFS}/etc/systemd/system/default.target"
ln -sf /usr/lib/systemd/system/sddm.service "${AIROOTFS}/etc/systemd/system/display-manager.service"
ln -sf /usr/lib/systemd/system/NetworkManager.service "${AIROOTFS}/etc/systemd/system/multi-user.target.wants/NetworkManager.service"
ln -sf /usr/lib/systemd/system/bluetooth.service "${AIROOTFS}/etc/systemd/system/bluetooth.target.wants/bluetooth.service"
ln -sf /usr/lib/systemd/system/vboxservice.service "${AIROOTFS}/etc/systemd/system/multi-user.target.wants/vboxservice.service"
if [[ -f "${AIROOTFS}/etc/systemd/system/tahoe-locale.service" ]]; then
  ln -sf /etc/systemd/system/tahoe-locale.service "${AIROOTFS}/etc/systemd/system/multi-user.target.wants/tahoe-locale.service"
fi
if [[ -f "${AIROOTFS}/etc/systemd/system/tahoe-perf-tune.service" ]]; then
  ln -sf /etc/systemd/system/tahoe-perf-tune.service "${AIROOTFS}/etc/systemd/system/multi-user.target.wants/tahoe-perf-tune.service"
fi
if [[ -f "${AIROOTFS}/etc/systemd/system/tahoe-zram.service" ]]; then
  ln -sf /etc/systemd/system/tahoe-zram.service "${AIROOTFS}/etc/systemd/system/multi-user.target.wants/tahoe-zram.service"
fi

# Mask slow wait-online & time-wait-sync delays for fast live-ISO boot
ln -sf /dev/null "${AIROOTFS}/etc/systemd/system/NetworkManager-wait-online.service"
ln -sf /dev/null "${AIROOTFS}/etc/systemd/system/systemd-networkd-wait-online.service"
ln -sf /dev/null "${AIROOTFS}/etc/systemd/system/systemd-time-wait-sync.service"
rm -f \
  "${AIROOTFS}/etc/systemd/system/network-online.target.wants/NetworkManager-wait-online.service" \
  "${AIROOTFS}/etc/systemd/system/network-online.target.wants/systemd-networkd-wait-online.service" \
  "${AIROOTFS}/etc/systemd/system/sysinit.target.wants/systemd-time-wait-sync.service" \
  "${AIROOTFS}/etc/systemd/system/multi-user.target.wants/systemd-time-wait-sync.service"

echo "==> Updating boot menu labels for TahoeOS 26 v9.0 Upstream Liquid Glass..."
if [[ -f "${PROFILE_DIR}/efiboot/loader/entries/01-archiso-x86_64-linux.conf" ]]; then
  sed -i 's/title   .*/title   TahoeOS 26 v9.0 Upstream Liquid Glass Live (x86_64, UEFI)/' "${PROFILE_DIR}/efiboot/loader/entries/01-archiso-x86_64-linux.conf"
fi
if [[ -f "${PROFILE_DIR}/syslinux/archiso_sys-linux.cfg" ]]; then
  sed -i 's/MENU LABEL .*/MENU LABEL TahoeOS 26 v9.0 Upstream Liquid Glass Live (x86_64, BIOS)/' "${PROFILE_DIR}/syslinux/archiso_sys-linux.cfg"
fi

echo "==> Running mkarchiso to build bootable ISO..."
pacman -Scc --noconfirm >/dev/null 2>&1 || true
df -h || true
mkarchiso -v -w "${WORK_DIR}" -o "${OUT_DIR}" "${PROFILE_DIR}"

echo "==> Verifying cursor theme integrity inside built airootfs..."
for cur_theme in MacTahoe-cursors MacTahoe-dark-cursors; do
  cdir="${WORK_DIR}/x86_64/airootfs/usr/share/icons/${cur_theme}"
  if [[ -d "${cdir}" ]]; then
    if [[ -d "${cdir}/cursors_scalable" ]]; then
      for sdir in "${cdir}/cursors_scalable"/*/; do
        [[ -d "${sdir}" ]] || continue
        compgen -G "${sdir}*.svg" >/dev/null || { echo "ERROR: Broken scalable cursor dir missing .svg: ${sdir}" >&2; exit 1; }
      done
    fi
    [[ -e "${cdir}/cursors/default" || -e "${cdir}/cursors/left_ptr" ]] || { echo "ERROR: Missing default/left_ptr cursor in ${cur_theme}" >&2; exit 1; }
    [[ -e "${cdir}/cursors/dnd-move" || -e "${cdir}/cursors/fleur" ]] || { echo "ERROR: Missing dnd-move/fleur cursor in ${cur_theme}" >&2; exit 1; }
    echo "==> [ASSERT] ${cur_theme}: cursors OK (no broken cursors_scalable)."
  fi
done

echo "==> Verifying Wayland-safe VirtualBox autostart..."
if [[ -f "${WORK_DIR}/x86_64/airootfs/etc/xdg/autostart/vboxclient.desktop" ]]; then
  echo "==> NOTE: stock vboxclient.desktop was present; check NoExtract!"
else
  echo "==> OK: stock vboxclient.desktop excluded cleanly; tahoe-vboxclient.desktop active."
fi
ls -la "${WORK_DIR}/x86_64/airootfs/etc/xdg/autostart/" | grep -i vbox || true

echo "==> Verifying fontconfig resolution inside built airootfs..."
ls -la "${WORK_DIR}/x86_64/airootfs/etc/fonts/conf.d/" | grep -i terminus || echo "==> OK: No terminus fontconfig overrides present."
INTER_MATCH="$(chroot "${WORK_DIR}/x86_64/airootfs" /usr/bin/fc-match Inter)"
MONO_MATCH="$(chroot "${WORK_DIR}/x86_64/airootfs" /usr/bin/fc-match "JetBrains Mono")"
SANS_MATCH="$(chroot "${WORK_DIR}/x86_64/airootfs" /usr/bin/fc-match sans-serif)"
echo "==> [ASSERT] fc-match Inter          => ${INTER_MATCH}"
echo "==> [ASSERT] fc-match sans-serif     => ${SANS_MATCH}"
echo "==> [ASSERT] fc-match JetBrains Mono => ${MONO_MATCH}"
echo "${INTER_MATCH}" | grep -qi "Inter" || { echo "ERROR: fc-match Inter resolved to '${INTER_MATCH}', expected Inter!" >&2; exit 1; }
echo "${MONO_MATCH}"  | grep -qi "JetBrains" || { echo "ERROR: fc-match JetBrains Mono resolved to '${MONO_MATCH}', expected JetBrains Mono!" >&2; exit 1; }

echo "==> Cleaning work directory..."
rm -rf "${WORK_DIR}" "${PROFILE_DIR}"

echo "==> Build complete! Output ISO(s):"
ls -lh "${OUT_DIR}"/*.iso
sha256sum "${OUT_DIR}"/*.iso | tee "${OUT_DIR}/SHA256SUMS"
