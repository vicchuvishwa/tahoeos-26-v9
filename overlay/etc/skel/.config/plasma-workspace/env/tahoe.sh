#!/bin/sh
# Session-scoped environment variables (loaded by Plasma BEFORE kwin_wayland starts, NOT SDDM!)
# Keeping QT_QPA_PLATFORMTHEME out of /etc/environment preserves the v4 SDDM fix.
export QT_QPA_PLATFORMTHEME=kde
export GTK_USE_PORTAL=1
export KDE_NO_GLOBAL_MENU=0

# Select cursor theme safely: verify MacTahoe-cursors has core X11/Wayland shapes,
# otherwise fall back to breeze_cursors so no click/hover state can turn invisible.
CURSOR_THEME="MacTahoe-cursors"
if [ -d /usr/share/icons/breeze_cursors ]; then
  if [ "${TAHOE_SAFE_CURSOR:-0}" = "1" ]; then
    CURSOR_THEME="breeze_cursors"
  else
    for shape in left_ptr default pointer hand2 text xterm arrow; do
      if [ ! -e "/usr/share/icons/MacTahoe-cursors/cursors/${shape}" ]; then
        CURSOR_THEME="breeze_cursors"
        break
      fi
    done
    # Guard against broken cursors_scalable dirs (metadata.json with missing .svg -> invisible cursor!)
    if [ "${CURSOR_THEME}" = "MacTahoe-cursors" ] && [ -d /usr/share/icons/MacTahoe-cursors/cursors_scalable ]; then
      for sdir in /usr/share/icons/MacTahoe-cursors/cursors_scalable/*; do
        [ -d "${sdir}" ] || continue
        sname="$(basename "${sdir}")"
        if [ -f "${sdir}/metadata.json" ] && [ ! -f "${sdir}/${sname}.svg" ]; then
          CURSOR_THEME="breeze_cursors"
          break
        fi
      done
    fi
  fi
fi
export XCURSOR_THEME="${CURSOR_THEME}"
export XCURSOR_SIZE=24

# Seed kglobalshortcutsrc BEFORE kwin_wayland initializes embedded kglobalaccel so
# Alt+Space launches Spotlight (NOT KRunner) on the very first live session.
SHORTCUTS_FILE="${HOME}/.config/kglobalshortcutsrc"
if [ -n "${HOME:-}" ] && { [ ! -f "${SHORTCUTS_FILE}" ] || ! grep -q 'tahoe-spotlight.desktop' "${SHORTCUTS_FILE}" 2>/dev/null; }; then
  mkdir -p "${HOME}/.config"
  cat > "${SHORTCUTS_FILE}" <<'EOF'
[krunner.desktop]
_k_friendly_name=KRunner
_launch=Alt+F2,Alt+F2,KRunner

[org.kde.krunner.desktop]
_k_friendly_name=KRunner
_launch=Alt+F2,Alt+F2,KRunner

[services][org.kde.krunner.desktop]
_launch=Alt+F2,Alt+F2,KRunner

[services][tahoe-spotlight.desktop]
_launch=Alt+Space,Alt+Space,Spotlight Search

[tahoe-spotlight.desktop]
_k_friendly_name=Spotlight Search
_launch=Alt+Space,none,Spotlight Search

[services][tahoe-control-center.desktop]
_launch=Meta+Shift+C,Meta+Shift+C,Control Center

[tahoe-control-center.desktop]
_k_friendly_name=Control Center
_launch=Meta+Shift+C,none,Control Center

[services][tahoe-live-activity.desktop]
_launch=Meta+Shift+L,Meta+Shift+L,Live Activities

[tahoe-live-activity.desktop]
_k_friendly_name=Live Activities
_launch=Meta+Shift+L,none,Live Activities

[services][tahoe-game-overlay.desktop]
_launch=Meta+G,Meta+G,Game Overlay

[tahoe-game-overlay.desktop]
_k_friendly_name=Game Overlay
_launch=Meta+G,none,Game Overlay
EOF
fi

# VirtualBox 7.2 / VM hypervisor stability & cursor-visibility guardrails
if command -v systemd-detect-virt >/dev/null 2>&1; then
  VIRT="$(systemd-detect-virt 2>/dev/null || echo none)"
  case "${VIRT}" in
    oracle|vmware|qemu|kvm|virtualbox|bochs|microsoft|xen)
      # Proven VirtualBox VMSVGA black-screen & disappearing-cursor fixes
      export KWIN_FORCE_SW_CURSOR=1
      export KWIN_DRM_NO_AMS=1
      export KWIN_DRM_USE_MODIFIERS=0
      export KWIN_DRM_NO_DIRECT_SCANOUT=1
      export WLR_NO_HARDWARE_CURSORS=1
      export KWIN_NO_VRR=1

      # Do NOT unconditionally force LIBGL_ALWAYS_SOFTWARE=1 when 3D acceleration
      # provides a working DRI render node (keeps VMSVGA 3D fast and smooth!).
      if [ "${TAHOE_FORCE_SW_RENDER:-0}" = "1" ]; then
        export LIBGL_ALWAYS_SOFTWARE=1
        export QSG_RENDER_LOOP=basic
      elif ! ls /dev/dri/renderD* >/dev/null 2>&1; then
        export QSG_RENDER_LOOP=basic
      fi

      # Ensure systemd --user / plasma-kwin_wayland.service ALWAYS inherits cursor/DRM
      # vars on Arch Plasma 6.8 (where kwin_wayland is launched via systemd --user).
      if command -v dbus-update-activation-environment >/dev/null 2>&1; then
        dbus-update-activation-environment --systemd \
          KWIN_FORCE_SW_CURSOR KWIN_DRM_NO_AMS KWIN_DRM_USE_MODIFIERS \
          KWIN_DRM_NO_DIRECT_SCANOUT KWIN_NO_VRR WLR_NO_HARDWARE_CURSORS \
          XCURSOR_THEME XCURSOR_SIZE >/dev/null 2>&1 || true
      elif command -v systemctl >/dev/null 2>&1; then
        systemctl --user set-environment \
          KWIN_FORCE_SW_CURSOR=1 KWIN_DRM_NO_AMS=1 KWIN_DRM_USE_MODIFIERS=0 \
          KWIN_DRM_NO_DIRECT_SCANOUT=1 KWIN_NO_VRR=1 WLR_NO_HARDWARE_CURSORS=1 \
          "XCURSOR_THEME=${XCURSOR_THEME}" "XCURSOR_SIZE=${XCURSOR_SIZE}" >/dev/null 2>&1 || true
      fi
      ;;
  esac
fi
