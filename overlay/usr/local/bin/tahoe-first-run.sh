#!/usr/bin/env bash
# TahoeOS 26 v9.0 — First-run Plasma layout & upstream Liquid Glass setup
# Layout adapted from macos-tahoe-liquid-kde (GPL-3.0, https://github.com/lestercorderomurillo/macos-tahoe-liquid-kde)
# Desktop widgets powered by liquidglass-kde-widgets (https://github.com/jaxparrow07/liquidglass-kde-widgets)
# Compositor refraction powered by kwin-effects-glass (https://github.com/4v3ngR/kwin-effects-glass)
set -euo pipefail

FORCE=0
if [[ "${1:-}" == "--force" ]]; then
  FORCE=1
fi

STAMP="${HOME}/.config/.tahoe-26-v9-initialized"
if [[ "${FORCE}" -eq 0 && -f "${STAMP}" ]]; then
  exit 0
fi

QDBUS="$(command -v qdbus6 || command -v qdbus || true)"
if [[ -z "${QDBUS}" ]]; then
  exit 0
fi

# Wait cleanly for PlasmaShell and KWin D-Bus readiness (0.5s polling, max ~30s)
for _ in $(seq 1 60); do
  if "${QDBUS}" org.kde.plasmashell /PlasmaShell >/dev/null 2>&1 && \
     "${QDBUS}" org.kde.KWin /KWin >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done

# Ensure Downloads stack directory exists for bottom dock
mkdir -p "${HOME}/Downloads" "${HOME}/.config/tahoe"

# Detect VM / software render state via tahoe-perf-tune (or inline fallback)
TAHOE_IS_VM=0
TAHOE_SW_RENDER=0
TAHOE_PROFILE="smooth"
if [[ -x /usr/local/bin/tahoe-perf-tune ]]; then
  # shellcheck disable=SC1090
  eval "$(/usr/local/bin/tahoe-perf-tune --probe 2>/dev/null || true)"
else
  VIRT_TYPE="$(systemd-detect-virt 2>/dev/null || echo none)"
  case "${VIRT_TYPE}" in
    oracle|vmware|qemu|kvm|virtualbox|bochs|microsoft|xen) TAHOE_IS_VM=1 ;;
  esac
  if ! ls /dev/dri/renderD* >/dev/null 2>&1; then
    TAHOE_SW_RENDER=1
  fi
  if [[ "${TAHOE_IS_VM}" -eq 1 || "${TAHOE_SW_RENDER}" -eq 1 ]]; then
    TAHOE_PROFILE="smooth"
  else
    TAHOE_PROFILE="gpu"
  fi
fi

# Read user theme preference from ~/.config/tahoe/state.json (default: "light" Azure Liquid Glass)
THEME_MODE="light"
if [[ -f "${HOME}/.config/tahoe/state.json" ]] && command -v python3 >/dev/null 2>&1; then
  PARSED_MODE="$(python3 -c '
import json, sys
try:
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        d = json.load(f)
    m = str(d.get("theme") or d.get("mode") or "light").lower()
    print("dark" if m == "dark" else "light")
except Exception:
    print("light")
' "${HOME}/.config/tahoe/state.json" 2>/dev/null || echo light)"
  THEME_MODE="${PARSED_MODE}"
fi

# Select optimal wallpaper asset (1080p fast VM texture on VMs, 4K on bare-metal)
pick_wallpaper() {
  local mode="$1" is_vm="$2" cand
  local -a candidates
  if [[ "${mode}" == "dark" ]]; then
    if [[ "${is_vm}" -eq 1 ]]; then
      candidates=(
        "/usr/share/tahoe-assets/tahoe-26-dark-wave-1080p.png"
        "/usr/share/tahoe-assets/tahoe-26-dark-wave.png"
        "/usr/share/wallpapers/MacTahoe-Dark/contents/images/3840x2160.jpeg"
      )
    else
      candidates=(
        "/usr/share/tahoe-assets/tahoe-26-dark-wave.png"
        "/usr/share/tahoe-assets/tahoe-26-dark-wave-1080p.png"
        "/usr/share/wallpapers/MacTahoe-Dark/contents/images/3840x2160.jpeg"
      )
    fi
  else
    if [[ "${is_vm}" -eq 1 ]]; then
      candidates=(
        "/usr/share/tahoe-assets/tahoe-26-light-wave-1080p.png"
        "/usr/share/tahoe-assets/tahoe-26-light-wave.png"
        "/usr/share/wallpapers/MacTahoe-Light/contents/images/3840x2160.jpeg"
      )
    else
      candidates=(
        "/usr/share/tahoe-assets/tahoe-26-light-wave.png"
        "/usr/share/tahoe-assets/tahoe-26-light-wave-1080p.png"
        "/usr/share/wallpapers/MacTahoe-Light/contents/images/3840x2160.jpeg"
      )
    fi
  fi
  for cand in "${candidates[@]}"; do
    if [[ -f "${cand}" ]]; then
      echo "${cand}"
      return 0
    fi
  done
  echo ""
}

WALLPAPER_PATH="$(pick_wallpaper "${THEME_MODE}" "${TAHOE_IS_VM}")"

# Prefer upstream MacTahoeLiquidKde desktop theme when installed
if [[ "${THEME_MODE}" == "dark" ]]; then
  PLASMA_THEME="MacTahoe-Dark"
  [[ -d /usr/share/plasma/desktoptheme/MacTahoeLiquidKde-Dark ]] && PLASMA_THEME="MacTahoeLiquidKde-Dark"
  MENU_ICON="/usr/share/tahoe-assets/tahoe-menu-emblem.svg"
  ICON_SPOT="/usr/share/tahoe-assets/icons/topbar-spotlight.svg"
  ICON_CC="/usr/share/tahoe-assets/icons/topbar-control-center.svg"
else
  PLASMA_THEME="MacTahoe-Light"
  [[ -d /usr/share/plasma/desktoptheme/MacTahoeLiquidKde-Light ]] && PLASMA_THEME="MacTahoeLiquidKde-Light"
  MENU_ICON="/usr/share/tahoe-assets/tahoe-menu-emblem-dark.svg"
  ICON_SPOT="/usr/share/tahoe-assets/icons/topbar-spotlight-dark.svg"
  ICON_CC="/usr/share/tahoe-assets/icons/topbar-control-center-dark.svg"
fi
[[ -f "${MENU_ICON}" ]] || MENU_ICON="start-here"
[[ -f "${ICON_SPOT}" ]] || ICON_SPOT="edit-find"
[[ -f "${ICON_CC}" ]] || ICON_CC="preferences-system"

# Choose photos directory for liquidglass-kde-widgets Photos widget
PHOTOS_DIR="/usr/share/tahoe-assets"
[[ -d /usr/share/tahoe-assets/photos ]] && PHOTOS_DIR="/usr/share/tahoe-assets/photos"

# Apply theme defaults (Light Azure Liquid Glass default)
if command -v kwriteconfig6 >/dev/null 2>&1; then
  if [[ "${THEME_MODE}" == "dark" ]]; then
    kwriteconfig6 --file kdeglobals --group General --key ColorScheme "MacTahoeDark"
    kwriteconfig6 --file kdeglobals --group Icons --key Theme "MacTahoe-dark"
    kwriteconfig6 --file kdeglobals --group KDE --key LookAndFeelPackage "com.github.vinceliuice.MacTahoe-Dark"
    kwriteconfig6 --file kdeglobals --group KDE --key widgetStyle "kvantum-dark"
    kwriteconfig6 --file konsolerc --group "Desktop Entry" --key DefaultProfile "TahoeDark.profile"
    kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key theme "__aurorae__svg__MacTahoe-Dark"
  else
    kwriteconfig6 --file kdeglobals --group General --key ColorScheme "MacTahoeLight"
    kwriteconfig6 --file kdeglobals --group Icons --key Theme "MacTahoe"
    kwriteconfig6 --file kdeglobals --group KDE --key LookAndFeelPackage "com.github.vinceliuice.MacTahoe-Light"
    kwriteconfig6 --file kdeglobals --group KDE --key widgetStyle "kvantum"
    kwriteconfig6 --file konsolerc --group "Desktop Entry" --key DefaultProfile "TahoeLight.profile"
    kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key theme "__aurorae__svg__MacTahoe-Light"
  fi

  kwriteconfig6 --file plasmarc --group Theme --key name "${PLASMA_THEME}"
  kwriteconfig6 --file plasmarc --group AdaptiveTransparency --key enabled "true"
  kwriteconfig6 --file kdeglobals --group General --key font "Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
  kwriteconfig6 --file kdeglobals --group General --key fixed "JetBrainsMono Nerd Font,11,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
  kwriteconfig6 --file kdeglobals --group General --key menuFont "Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
  kwriteconfig6 --file kdeglobals --group General --key toolBarFont "Inter,9,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
  kwriteconfig6 --file kdeglobals --group WM --key activeFont "Inter,10,-1,5,600,0,0,0,0,0,0,0,0,0,0,1"
  kwriteconfig6 --file kdeglobals --group KDE --key AnimationDurationFactor "0.65"
  kwriteconfig6 --file kcminputrc --group Mouse --key cursorTheme "${XCURSOR_THEME:-MacTahoe-cursors}"
  kwriteconfig6 --file kcminputrc --group Mouse --key cursorSize "24"
  kwriteconfig6 --file kwinrc --group Plugins --key hidecursorEnabled "false"
  kwriteconfig6 --file kwinrc --group Plugins --key shakecursorEnabled "false"

  # Fallback KWin window rules for Tahoe LayerShellQt/PyQt6 overlays (zero stray dock icons)
  kwriteconfig6 --file kwinrulesrc --group "General" --key "count" "3"
  kwriteconfig6 --file kwinrulesrc --group "General" --key "rules" "1,2,3"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "Description" "Tahoe Widgets"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "title" "Tahoe Widgets"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "titlematch" "1"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "position" "16,42"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "positionrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "noborder" "true"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "noborderrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "skiptaskbar" "true"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "skiptaskbarrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "skippager" "true"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "skippagerrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "skipswitcher" "true"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "skipswitcherrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "below" "true"
  kwriteconfig6 --file kwinrulesrc --group "1" --key "belowrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "2" --key "Description" "Tahoe Control Center"
  kwriteconfig6 --file kwinrulesrc --group "2" --key "title" "Tahoe Control Center"
  kwriteconfig6 --file kwinrulesrc --group "2" --key "titlematch" "1"
  kwriteconfig6 --file kwinrulesrc --group "2" --key "noborder" "true"
  kwriteconfig6 --file kwinrulesrc --group "2" --key "noborderrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "2" --key "skiptaskbar" "true"
  kwriteconfig6 --file kwinrulesrc --group "2" --key "skiptaskbarrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "2" --key "skippager" "true"
  kwriteconfig6 --file kwinrulesrc --group "2" --key "skippagerrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "2" --key "skipswitcher" "true"
  kwriteconfig6 --file kwinrulesrc --group "2" --key "skipswitcherrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "2" --key "above" "true"
  kwriteconfig6 --file kwinrulesrc --group "2" --key "aboverule" "2"
  kwriteconfig6 --file kwinrulesrc --group "3" --key "Description" "Tahoe Spotlight"
  kwriteconfig6 --file kwinrulesrc --group "3" --key "title" "Spotlight Search"
  kwriteconfig6 --file kwinrulesrc --group "3" --key "titlematch" "1"
  kwriteconfig6 --file kwinrulesrc --group "3" --key "noborder" "true"
  kwriteconfig6 --file kwinrulesrc --group "3" --key "noborderrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "3" --key "skiptaskbar" "true"
  kwriteconfig6 --file kwinrulesrc --group "3" --key "skiptaskbarrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "3" --key "skippager" "true"
  kwriteconfig6 --file kwinrulesrc --group "3" --key "skippagerrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "3" --key "skipswitcher" "true"
  kwriteconfig6 --file kwinrulesrc --group "3" --key "skipswitcherrule" "2"
  kwriteconfig6 --file kwinrulesrc --group "3" --key "above" "true"
  kwriteconfig6 --file kwinrulesrc --group "3" --key "aboverule" "2"

  kwriteconfig6 --file krunnerrc --group General --key FreeFloating "true"
  kwriteconfig6 --file baloofilerc --group "Basic Settings" --key "Indexing-Enabled" "false"

  # KWin MacTahoe titlebars + left traffic-light buttons
  kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key ButtonsOnLeft "XIA"
  kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key ButtonsOnRight ""
  kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key BorderSize "None"
  kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key BorderSizeAuto "false"
  kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key library "org.kde.kwin.aurorae"

  # Free Alt+Space from KRunner so Spotlight owns Alt+Space exclusively (KRunner stays on Alt+F2)
  kwriteconfig6 --file kglobalshortcutsrc --group "services" --group "org.kde.krunner.desktop" --key "_launch" "Alt+F2,Alt+F2,KRunner"
  kwriteconfig6 --file kglobalshortcutsrc --group "org.kde.krunner.desktop" --key "_launch" "Alt+F2,Alt+F2,KRunner"
  kwriteconfig6 --file kglobalshortcutsrc --group "krunner.desktop" --key "_launch" "Alt+F2,Alt+F2,KRunner"

  # Register global shortcuts for Spotlight, Control Center, Live Activities & Game Overlay
  kwriteconfig6 --file kglobalshortcutsrc --group "services" --group "tahoe-spotlight.desktop" --key "_launch" "Alt+Space,Alt+Space,Spotlight Search"
  kwriteconfig6 --file kglobalshortcutsrc --group "tahoe-spotlight.desktop" --key "_launch" "Alt+Space,none,Spotlight Search"
  kwriteconfig6 --file kglobalshortcutsrc --group "services" --group "tahoe-control-center.desktop" --key "_launch" "Meta+Shift+C,Meta+Shift+C,Control Center"
  kwriteconfig6 --file kglobalshortcutsrc --group "tahoe-control-center.desktop" --key "_launch" "Meta+Shift+C,none,Control Center"
  if [[ -f /usr/share/applications/tahoe-live-activity.desktop ]]; then
    kwriteconfig6 --file kglobalshortcutsrc --group "services" --group "tahoe-live-activity.desktop" --key "_launch" "Meta+Shift+L,Meta+Shift+L,Live Activities"
    kwriteconfig6 --file kglobalshortcutsrc --group "tahoe-live-activity.desktop" --key "_launch" "Meta+Shift+L,none,Live Activities"
  fi
  if [[ -f /usr/share/applications/tahoe-game-overlay.desktop ]]; then
    kwriteconfig6 --file kglobalshortcutsrc --group "services" --group "tahoe-game-overlay.desktop" --key "_launch" "Meta+G,Meta+G,Game Overlay"
    kwriteconfig6 --file kglobalshortcutsrc --group "tahoe-game-overlay.desktop" --key "_launch" "Meta+G,none,Game Overlay"
  fi

  # Unregister KRunner's live global shortcut in embedded kglobalaccel on boot #1
  "${QDBUS}" org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel.unregister "org.kde.krunner.desktop" "_launch" >/dev/null 2>&1 || true
  "${QDBUS}" org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel.unregister "krunner.desktop" "_launch" >/dev/null 2>&1 || true
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user restart plasma-kglobalaccel.service >/dev/null 2>&1 || true
  fi
fi

# Run session VM/compositor tuning (disables baloo, ensures 1 VBoxDRMClient + clipboard,
# enables kwin-effects-glass OR safe native KWin blur+contrast fallback, never dual-hooked!)
if [[ -x /usr/local/bin/tahoe-perf-tune ]]; then
  /usr/local/bin/tahoe-perf-tune --session || true
fi

# Build filtered list of existing dock launchers in macOS Tahoe order
DOCK_CANDIDATES=(
  "org.kde.dolphin.desktop"
  "firefox.desktop"
  "org.kde.gwenview.desktop"
  "org.kde.kclock.desktop"
  "org.kde.kate.desktop"
  "org.kde.elisa.desktop"
  "org.kde.haruna.desktop"
  "org.kde.kweather.desktop"
  "tahoe-journal.desktop"
  "tahoe-shortcuts.desktop"
  "org.kde.kcalc.desktop"
  "org.kde.konsole.desktop"
  "systemsettings.desktop"
  "tahoe-about.desktop"
)

DOCK_LAUNCHERS_JS=""
for app in "${DOCK_CANDIDATES[@]}"; do
  if [[ -f "/usr/share/applications/${app}" || -f "${HOME}/.local/share/applications/${app}" ]]; then
    if [[ -n "${DOCK_LAUNCHERS_JS}" ]]; then
      DOCK_LAUNCHERS_JS+=", "
    fi
    DOCK_LAUNCHERS_JS+="\"applications:${app}\""
  fi
done

HAS_SPOTLIGHT="false"
[[ -f /usr/share/applications/tahoe-spotlight.desktop ]] && HAS_SPOTLIGHT="true"
HAS_CC="false"
[[ -f /usr/share/applications/tahoe-control-center.desktop ]] && HAS_CC="true"

WALLPAPER_URI=""
if [[ -n "${WALLPAPER_PATH}" ]]; then
  WALLPAPER_URI="file://${WALLPAPER_PATH}"
fi

js_esc() {
  printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'
}

MENU_ICON_JS="$(js_esc "${MENU_ICON}")"
ICON_SPOT_JS="$(js_esc "${ICON_SPOT}")"
ICON_CC_JS="$(js_esc "${ICON_CC}")"
WALLPAPER_URI_JS="$(js_esc "${WALLPAPER_URI}")"
HOME_JS="$(js_esc "${HOME}")"
PHOTOS_DIR_JS="$(js_esc "${PHOTOS_DIR}")"

# Configure authentic macOS Tahoe 26 top menu bar + seamless floating Dock + GLSL desktop widgets
# Adapted from macos-tahoe-liquid-kde/src/offline/layouts/mac-tahoe.js (GPL-3.0)
PLASMA_JS=$(cat <<JS
function hasWidget(id) {
    return typeof knownWidgetTypes !== "undefined" && knownWidgetTypes.includes(id);
}

var allPanels = panels();
for (var i = 0; i < allPanels.length; i++) {
    allPanels[i].remove();
}

// ── Top Menu Bar (flush, 30px, floatingApplets=1, panelOpacity=2, zero banding strip) ──
var bar = new Panel("org.kde.panel");
try {
    var barView = ConfigFile(ConfigFile("plasmashellrc", "PlasmaViews"), "Panel " + bar.id);
    barView.writeEntry("floatingApplets", 1);
    barView.writeEntry("panelOpacity", 2);
} catch (e) {}
bar.location = "top";
bar.lengthMode = "fill";
bar.floating = false;
bar.hiding = "none";
bar.height = 30;
try { bar.opacity = "translucent"; } catch (e) {}

// Panel Colorizer hides the continuous native panel background (eliminates grey/banded strip!)
if (hasWidget("luisbocanegra.panel.colorizer")) {
    var colorizer = bar.addWidget("luisbocanegra.panel.colorizer");
    if (colorizer) {
        colorizer.currentConfigGroup = ["General"];
        colorizer.writeConfig("configureFromAllWidgets", false);
        colorizer.writeConfig("globalSettings", JSON.stringify({
            "nativePanel": {
                "background": { "enabled": false, "opacity": 0, "shadow": false },
                "floatingDialogs": true
            }
        }));
        colorizer.writeConfig("hideWidget", true);
    }
}

// Left: Upstream Global Menu (includes crisp Apple emblem + File/Edit/View/Go/Window/Help!)
if (hasWidget("org.kde.mac.tahoe.liquid.globalmenu")) {
    var gm = bar.addWidget("org.kde.mac.tahoe.liquid.globalmenu");
    if (gm) {
        gm.currentConfigGroup = ["Appearance"];
        gm.writeConfig("menuIconPreset", "apple");
        gm.writeConfig("enableGenericMenu", true);
        gm.writeConfig("compactView", false);
    }
} else {
    var launcher = bar.addWidget("org.kde.plasma.kickoff");
    launcher.currentConfigGroup = ["General"];
    launcher.writeConfig("icon", "${MENU_ICON_JS}");
    launcher.writeConfig("favoritesPortedToKAstats", true);

    var appMenu = bar.addWidget("org.kde.plasma.appmenu");
    try {
        appMenu.currentConfigGroup = ["Appearance"];
        appMenu.writeConfig("containmentDisplayLimit", 1);
        appMenu.writeConfig("compactView", false);
    } catch (e) {}
}

bar.addWidget("org.kde.plasma.panelspacer");

// Keep only third-party status icons in systemtray (hide duplicates: Wi-Fi, BT, Battery, disc eject, etc.)
var tray = bar.addWidget("org.kde.plasma.systemtray");
tray.currentConfigGroup = ["General"];
tray.writeConfig("shownItems", "");
tray.writeConfig("extraItems", "");
tray.writeConfig("knownItems", "org.kde.plasma.notifications,org.kde.plasma.bluetooth,org.kde.plasma.brightness,org.kde.plasma.volume");
tray.writeConfig("hiddenItems", "org.kde.plasma.bluetooth,org.kde.plasma.brightness,org.kde.plasma.volume,org.kde.plasma.networkmanagement,org.kde.plasma.clipboard,org.kde.plasma.devicenotifier,org.kde.plasma.manage-inputmethod,org.kde.plasma.mediacontroller,org.kde.plasma.notifications,org.kde.plasma.keyboardindicator,org.kde.plasma.weather,org.kde.kscreen,org.kde.plasma.keyboardlayout,org.kde.plasma.printmanager,org.kde.plasma.cameraindicator,org.kde.plasma.vault,org.kde.kdeconnect,org.kde.plasma.battery,Arch-Update");
tray.writeConfig("iconSpacing", 3);

// Clean right-side macOS Tahoe 26 order: Wi-Fi · Bluetooth · Battery · Spotlight · Control Center · Clock
if (hasWidget("org.kde.mac-tahoe-liquid-kde.wifi")) {
    bar.addWidget("org.kde.mac-tahoe-liquid-kde.wifi");
}
if (hasWidget("org.kde.mac-tahoe-liquid-kde.bluetooth")) {
    bar.addWidget("org.kde.mac-tahoe-liquid-kde.bluetooth");
}
if (hasWidget("org.kde.mac-tahoe-liquid-kde.battery")) {
    bar.addWidget("org.kde.mac-tahoe-liquid-kde.battery");
}

// Upstream controlcenter already renders BOTH Spotlight magnifying glass and CC pills side-by-side!
if (hasWidget("org.kde.mac-tahoe-liquid-kde.controlcenter")) {
    var cc = bar.addWidget("org.kde.mac-tahoe-liquid-kde.controlcenter");
    if (cc) {
        cc.currentConfigGroup = ["General"];
        cc.writeConfig("statusOrderRevision", 3);
    }
} else {
    if (${HAS_SPOTLIGHT}) {
        var spotBtn = bar.addWidget("org.kde.plasma.icon");
        spotBtn.currentConfigGroup = ["General"];
        spotBtn.writeConfig("url", "file:///usr/share/applications/tahoe-spotlight.desktop");
        spotBtn.writeConfig("localPath", "/usr/share/applications/tahoe-spotlight.desktop");
        spotBtn.writeConfig("icon", "${ICON_SPOT_JS}");
    }
    if (${HAS_CC}) {
        var ccBtn = bar.addWidget("org.kde.plasma.icon");
        ccBtn.currentConfigGroup = ["General"];
        ccBtn.writeConfig("url", "file:///usr/share/applications/tahoe-control-center.desktop");
        ccBtn.writeConfig("localPath", "/usr/share/applications/tahoe-control-center.desktop");
        ccBtn.writeConfig("icon", "${ICON_CC_JS}");
    }
}

var statusGap = bar.addWidget("org.kde.plasma.panelspacer");
statusGap.currentConfigGroup = ["General"];
statusGap.writeConfig("expanding", "false");
statusGap.writeConfig("length", 2);

var clock = bar.addWidget("org.kde.plasma.digitalclock");
clock.currentConfigGroup = ["Appearance"];
clock.writeConfig("autoFontAndSize", "false");
clock.writeConfig("fontFamily", "Inter");
clock.writeConfig("fontSize", 10);
clock.writeConfig("fontWeight", 500);
clock.writeConfig("showDate", "true");
clock.writeConfig("dateDisplayFormat", "BesideTime");
clock.writeConfig("dateFormat", "custom");
clock.writeConfig("customDateFormat", "ddd MMM d");
clock.writeConfig("use24hFormat", 0);
clock.writeConfig("showSeconds", 0);

// Clean 12px right-edge breathing room so the clock never touches the screen border
var clockGap = bar.addWidget("org.kde.plasma.panelspacer");
clockGap.currentConfigGroup = ["General"];
clockGap.writeConfig("expanding", "false");
clockGap.writeConfig("length", 12);

// ── Bottom Floating Liquid Glass Dock (upstream mac-tahoe.js pattern — zero broken 9-slice seams!) ──
var scrWidth = 1280;
try {
    var geom = screenGeometry(0);
    if (geom && geom.width > 0) {
        scrWidth = geom.width;
    }
} catch (e) {}

var dock = new Panel("org.kde.panel");
// Set PanelView opacity/floating BEFORE assigning location (mac-tahoe.js best practice)
try {
    var dockView = ConfigFile(ConfigFile("plasmashellrc", "PlasmaViews"), "Panel " + dock.id);
    dockView.writeEntry("panelOpacity", 2);
    dockView.writeEntry("floating", 1);
} catch (e) {}
dock.location = "bottom";
dock.alignment = "center";
dock.lengthMode = "fit";
dock.floating = true;
dock.opacity = "translucent";
dock.hiding = "dodgewindows";
dock.height = (scrWidth < 1200) ? 58 : 68;

if (hasWidget("org.kde.mac-tahoe-liquid-kde.launcher")) {
    var dockApps = dock.addWidget("org.kde.mac-tahoe-liquid-kde.launcher");
    if (dockApps) {
        dockApps.currentConfigGroup = ["General"];
        dockApps.writeConfig("icon", "view-app-grid");
        dockApps.writeConfig("launcherPreset", 1);
    }
}

var tasksPlugin = hasWidget("org.kde.mac.tahoe.liquid.icontasks")
    ? "org.kde.mac.tahoe.liquid.icontasks"
    : "org.kde.plasma.icontasks";
var tasks = dock.addWidget(tasksPlugin);
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", [${DOCK_LAUNCHERS_JS}]);
tasks.writeConfig("showOnlyCurrentDesktop", false);
tasks.writeConfig("indicateAudioStreams", true);
tasks.writeConfig("groupingStrategy", 1);
if (tasksPlugin === "org.kde.mac.tahoe.liquid.icontasks") {
    tasks.writeConfig("macOSDockIcons", false);
}

if (hasWidget("org.kde.mac-tahoe-liquid-kde.dockseparator")) {
    dock.addWidget("org.kde.mac-tahoe-liquid-kde.dockseparator");
} else {
    dock.addWidget("org.kde.plasma.marginsseparator");
}

if (hasWidget("org.kde.mac-tahoe-liquid-kde.downloads")) {
    dock.addWidget("org.kde.mac-tahoe-liquid-kde.downloads");
} else {
    try {
        var downloads = dock.addWidget("org.kde.plasma.folder");
        downloads.currentConfigGroup = ["General"];
        downloads.writeConfig("url", "file://${HOME_JS}/Downloads");
        downloads.writeConfig("icon", "folder-download");
        downloads.writeConfig("labelMode", 0);
        downloads.writeConfig("viewMode", 0);
    } catch (e) {}
}

if (hasWidget("org.kde.mac-tahoe-liquid-kde.trashcan")) {
    var trash = dock.addWidget("org.kde.mac-tahoe-liquid-kde.trashcan");
    if (trash) {
        trash.currentConfigGroup = ["General"];
        trash.writeConfig("showSeparator", false);
    }
} else {
    dock.addWidget("org.kde.plasma.trash");
}

// ── Wallpaper + Real GLSL Liquid Glass Desktop Widgets (liquidglass-kde-widgets) ──
var wpUri = "${WALLPAPER_URI_JS}";
var allDesktops = desktops();
for (var d = 0; d < allDesktops.length; d++) {
    var desk = allDesktops[d];
    if (wpUri.length > 0) {
        desk.wallpaperPlugin = "org.kde.image";
        desk.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
        desk.writeConfig("Image", wpUri);
        desk.writeConfig("FillMode", 2);
    }

    // Place real GLSL Weather + Photos widgets cleanly on primary desktop (top-left below 30px bar)
    if (d === 0) {
        var existingWidgets = desk.widgets();
        var hasWeather = false;
        var hasPhotos = false;
        for (var ew = 0; ew < existingWidgets.length; ew++) {
            if (existingWidgets[ew].type === "com.jaxparrow07.macoswidgets.weather") hasWeather = true;
            if (existingWidgets[ew].type === "com.jaxparrow07.macoswidgets.photos") hasPhotos = true;
        }
        if (!hasWeather && hasWidget("com.jaxparrow07.macoswidgets.weather")) {
            try {
                var wWeather = desk.addWidget("com.jaxparrow07.macoswidgets.weather", 18, 46, 336, 168);
                if (wWeather) {
                    wWeather.currentConfigGroup = ["General"];
                    wWeather.writeConfig("location", "San Francisco");
                    wWeather.writeConfig("latitude", 37.7749);
                    wWeather.writeConfig("longitude", -122.4194);
                    wWeather.writeConfig("temperatureUnit", 0);
                    wWeather.writeConfig("realtimeRefraction", false);
                }
            } catch (e) {}
        }
        if (!hasPhotos && hasWidget("com.jaxparrow07.macoswidgets.photos")) {
            try {
                var wPhotos = desk.addWidget("com.jaxparrow07.macoswidgets.photos", 18, 228, 162, 162);
                if (wPhotos) {
                    wPhotos.currentConfigGroup = ["General"];
                    wPhotos.writeConfig("folder", "${PHOTOS_DIR_JS}");
                    wPhotos.writeConfig("realtimeRefraction", false);
                }
            } catch (e) {}
        }
    }
}
JS
)

"${QDBUS}" org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "${PLASMA_JS}" >/dev/null 2>&1 || true

# Apply wallpaper via Plasma CLI as belt-and-suspenders fallback
if [[ -n "${WALLPAPER_PATH}" ]] && command -v plasma-apply-wallpaperimage >/dev/null 2>&1; then
  plasma-apply-wallpaperimage "${WALLPAPER_PATH}" >/dev/null 2>&1 || true
fi

mkdir -p "$(dirname "${STAMP}")"
date -u +"%Y-%m-%dT%H:%M:%SZ" > "${STAMP}"
