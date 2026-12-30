# TahoeOS 26 v9.0 — Real Upstream Open-Source Liquid Glass Edition

An isolated **Archiso** build project (`vicchuvishwa/tahoeos-26-v9`, keeping `v6.1`, `v7.1`, and `v8.1` repos untouched) integrating **real upstream KDE Plasma 6.8 open-source Liquid Glass projects**:

- **`lestercorderomurillo/macos-tahoe-liquid-kde`** (GPL-3.0) — `luisbocanegra.panel.colorizer` seamless QML glass Dock & transparent top menu bar, Control Center, global menu, launcher, Wi-Fi, Bluetooth, Battery, Notifications, Dock Separator, Downloads, and Trashcan plasmoids
- **`jaxparrow07/liquidglass-kde-widgets`** (see upstream `LICENSE` in `/usr/share/doc/tahoe-os/licenses/`) — GLSL Liquid Glass Weather, Photos, Clock, Music, Calendar, and Date widgets
- **`4v3ngR/kwin-effects-glass`** — KWin 6.8 Snell's Law Liquid Glass refraction shader (compiled from source in CI)
- **`vinceliuice/MacTahoe-kde`**, **`MacTahoe-icon-theme`**, **`MacTahoe-gtk-theme`** — matching desktop, icon, cursor, GTK3/4, and Safari Firefox themes

All upstream licenses and attribution files are preserved inside the ISO at `/usr/share/doc/tahoe-os/licenses/`.

> **Important honesty note:** This is a Linux OS styled to look and behave like macOS Tahoe 26—not a literal binary clone of Apple's proprietary XNU kernel, AppKit, or Metal frameworks. It runs Linux/ELF apps (plus Flatpak) and includes `archinstall` for installing to disk.

## What's Included

- **Base OS:** Arch Linux (`releng` Archiso base, UEFI + BIOS bootable, fast `zstd` squashfs)
- **Desktop:** KDE Plasma 6 (Wayland) with SDDM auto-login (`tahoe` / password `tahoe`)
- **Visual Stack (custom Tahoe 26 assets + upstream GitHub themes):**
  - Pre-generated high-res **Tahoe 26 Light/Azure & Dark satin wave** wallpapers (`3840x2160` + `1920x1080` fast VM variant), alpine mountain photo widget asset, emblems, and glossy glass icon/folder SVGs in `/usr/share/tahoe-assets/`
  - `vinceliuice/MacTahoe-kde` (Plasma style, color schemes, Aurorae window decorations, Kvantum `MacTahoeLight` / `MacTahoeDark`, SDDM 6.0 theme with Tahoe wave background)
  - `vinceliuice/MacTahoe-icon-theme` (icons + tint variants + `MacTahoe-cursors` / `MacTahoe-dark-cursors`)
  - `vinceliuice/MacTahoe-gtk-theme` (matching Light/Dark GTK3/GTK4/Libadwaita theme with blur support + Safari-style Firefox theme)
- **macOS Tahoe 26 UX & Shell Suite:**
  - Left-side traffic-light window controls (`XIA`), crisp Inter + JetBrains Mono Nerd Font typography, `AnimationDurationFactor=0.45`
  - Slim translucent top menu bar (Tahoe emblem + global app menu + user switcher, Live Activities, tray, Spotlight, Control Center, 12h clock)
  - Centered floating capsule bottom dock (`dodgewindows` — visible at boot) with Downloads stack & Trash
  - Floating Weather (58° San Francisco), AI Quick Actions & Mountain Photo desktop widgets (`tahoe-widgets`)
  - Floating translucent Control Center (`tahoe-control-center`) with customization drawer & hover specular glints, Spotlight (`tahoe-spotlight`), Live Activities (`tahoe-live-activity`), Game Overlay (`tahoe-game-overlay`), Folder Customizer (`tahoe-folder-style`), Journal (`tahoe-journal`), Shortcuts (`tahoe-shortcuts`), and About & Optical Liquid Glass Studio (`tahoe-about` with live `Refraction`, `Clarity`, `Dispersion` controls)
  - Cached vectorized `numpy` + `Pillow` SDF Snell's Law refraction engine (`tahoe_ui.py`) for 0-CPU repaint / silky 60fps VirtualBox smoothness
  - VirtualBox 7.2 VMSVGA smoothness & reliability guards (`tahoe-perf-tune`, `zram-generator`, `KWIN_FORCE_SW_CURSOR=1`, disabled `baloo` indexing, `*-wait-online.service` & `systemd-time-wait-sync.service` masked)
  - TahoeOS 26 `/etc/os-release`, boot menu labels, and `zsh` + Starship + `fastfetch` branding

## How to Build the `.iso` File

Because building a bootable Linux ISO requires Linux kernel tools (`mkarchiso`, `xorriso`, `mksquashfs`), you have three ways to compile it:

### Option 1 — GitHub Actions Cloud Build (No local Linux required)
1. Push this `tahoe-os/` folder to a new GitHub repository.
2. Open the **Actions** tab → **Build TahoeOS 26 ISO** → **Run workflow**.
3. Wait ~10–15 minutes, then download the **`tahoeos-26-iso`** artifact containing `tahoeos-26-<date>-x86_64.iso`.

### Option 2 — Docker Desktop on Windows
With Docker Desktop running (Linux containers, WSL2 backend):
```powershell
cd c:\startup\tahoe-os
.\build-with-docker.ps1
```
Output ISO appears in `c:\startup\tahoe-os\out\`.

### Option 3 — Native Arch Linux / WSL2 Arch
```bash
sudo ./build.sh
```
Output ISO appears in `./out/`.

## Testing the ISO
Flash the `.iso` to a USB stick with **Rufus** / **balenaEtcher**, or boot it in **VirtualBox**, **VMware**, or **QEMU**.

### Recommended Oracle VirtualBox Settings (Smooth 60fps & Zero Paging)
- **RAM:** `3072–4096 MiB` (avoid `8+ GB` allocation on Windows laptops with `<= 8 GB` free RAM — host paging causes freezes!)
- **CPUs:** `2–4` vCPUs, **Graphics:** `VMSVGA`, `128–256 MB` VRAM, 3D acceleration ON (optional fallback: OFF if your host GPU flickers)
- **Display / Window fit:** `1280x720` or `1280x800` (fits cleanly inside `1536x864` scaled Windows displays without cropping the top menu bar!)
- **Performance tip (Windows):** If `VBox.log` reports `NEM` / `Snail execution mode is active`, disabling Hyper-V / Virtual Machine Platform (WSL2) enables full native VT-x hardware virtualization.

## Post-Boot Notes
- **Live credentials:** user `tahoe`, password `tahoe` (passwordless `sudo` enabled).
- **Install to disk:** open Konsole and run `sudo archinstall`.
- **Enhanced Liquid Glass refraction (optional):** after installing to disk, you can install `kwin-effects-forceblur` or `better-blur` from AUR for extra refraction/force-blur on third-party GTK/Electron windows.
