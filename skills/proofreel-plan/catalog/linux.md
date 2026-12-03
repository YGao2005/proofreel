# What breaks in production Linux desktop apps

## How to use this file
1. Skim the index below. Pick the sections that touch your feature (for example Wayland, Audio, Sandboxes).
2. Open only those sections. Items marked ★ are the ones coding agents miss most often.
3. Each item names a signal to watch and a cheap test. "(verify)" means the claim, or the link, comes from general knowledge and not from a page the author read: check it before you rely on it.

Index (section: items; total 129):
- Wayland and X11 (WL): 14
- Screen capture (CAP): 10
- Audio (AUD): 12
- Bluetooth (BT): 6
- Portals, Flatpak and Snap (BOX): 17
- Distros, glibc and AppImage (DIST): 12
- File system (FS): 10
- HiDPI and scaling (DPI): 6
- Desktop shell, tray and notifications (DE): 12
- Keyring (KEY): 5
- Sleep and resume (PWR): 7
- Network (NET): 6
- Locale and fonts (LOC): 6
- Accessibility (A11Y): 6

## Wayland and X11 (WL)
- ★ **LNX-WL-1** Wayland has no global keyboard hooks or global hotkeys for apps. Code using X11 `XGrabKey` or `XRecord` does nothing on Wayland. Use the GlobalShortcuts portal. *Signal:* shortcut never fires when the app is not focused. *Test:* log in to a Wayland session; press the key from another window. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.GlobalShortcuts.html
- ★ **LNX-WL-2** The GlobalShortcuts portal binds shortcuts once per session, the user may change or refuse the trigger, and fewer shortcuts than requested may be bound. Preferred triggers are only hints. *Signal:* `BindShortcuts` response list shorter than request. *Test:* refuse in the dialog. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.GlobalShortcuts.html
- **LNX-WL-3** The GlobalShortcuts portal is not available on every desktop or version (GNOME, KDE have it; others lag). *Signal:* interface missing on the bus. *Test:* `busctl --user introspect org.freedesktop.portal.Desktop /org/freedesktop/portal/desktop`. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.GlobalShortcuts.html (verify)
- ★ **LNX-WL-4** Apps cannot set their own window position or read other windows' positions on Wayland. `move()` calls are ignored; centered or remembered positions fail. *Signal:* window opens where the compositor wants. *Test:* run with `GDK_BACKEND=wayland` or `QT_QPA_PLATFORM=wayland`. *Source:* https://wayland.freedesktop.org/docs/html/ (verify)
- **LNX-WL-5** Always-on-top, "stay above" and overlay windows are not a client right on Wayland; only layer-shell compositors (wlroots) allow it. *Signal:* overlay hides behind windows. *Test:* GNOME Wayland. *Source:* https://wayland.app/protocols/wlr-layer-shell-unstable-v1 (verify)
- **LNX-WL-6** Click-through, input regions and transparent overlays differ between compositors. *Signal:* clicks blocked. *Test:* GNOME vs KDE vs Sway. *Source:* (verify)
- ★ **LNX-WL-7** Programs that inject keystrokes or mouse events (`xdotool`, `XTest`) do not work on native Wayland windows. Use the RemoteDesktop portal, libei, or `uinput` with permissions. *Signal:* typing automation silent. *Test:* run `xdotool type` in Wayland. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html (verify)
- **LNX-WL-8** Clipboard: on Wayland, only the focused app can read the clipboard in many compositors; background clipboard managers need protocols. *Signal:* empty paste from background. *Test:* read clipboard on a timer while unfocused. *Source:* (verify)
- **LNX-WL-9** X11 apps under XWayland see a different world: no other Wayland windows, scaling is blurry, and window properties differ. *Signal:* `XDG_SESSION_TYPE`. *Test:* `echo $XDG_SESSION_TYPE`. *Source:* (verify)
- **LNX-WL-10** Electron and Chromium choose X11 by default on some versions; Wayland needs `--ozone-platform=wayland`. Behavior (title bars, scaling, IME) differs. *Signal:* blurry text under fractional scaling. *Test:* run with both flags. *Source:* https://www.electronjs.org/docs/latest/api/command-line-switches (verify)
- **LNX-WL-11** Focus stealing: Wayland forbids apps raising themselves; use `xdg-activation` tokens (portal gives a token). *Signal:* window does not come to front on notification click. *Test:* click notification while unfocused. *Source:* https://wayland.app/protocols/xdg-activation-v1 (verify)
- **LNX-WL-12** Idle inhibit (keep screen awake) needs the Inhibit portal or `org.freedesktop.ScreenSaver`; X11 `xset` does nothing. *Signal:* screen blanks in a video. *Test:* wait for idle timeout. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Inhibit.html (verify)
- **LNX-WL-13** Drag and drop and window-title bar decorations: client-side vs server-side decorations; GNOME draws none for you. *Signal:* no title bar. *Test:* GNOME vs KDE. *Source:* (verify)
- **LNX-WL-14** Some users run X11 sessions on purpose (NVIDIA, accessibility tools); both must work. *Signal:* session type switch. *Test:* log in to both. *Source:* (verify)

## Screen capture (CAP)
- ★ **LNX-CAP-1** On Wayland, screen capture works only through the ScreenCast portal with a user dialog and PipeWire. X11 grab calls return black or fail. *Signal:* black frames. *Test:* run capture in Wayland. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html (verify)
- ★ **LNX-CAP-2** Every capture session needs a user choice. `persist_mode` plus a `restore_token` can skip the dialog next time, but the token is consumed on use and you must store the new token each time. *Signal:* dialog every launch. *Test:* start, quit, start twice. *Source:* https://github.com/emersion/xdg-desktop-portal-wlr/wiki/Screencast-Compatibility (verify)
- **LNX-CAP-3** Portal version 4+ is needed for persistent tokens; older portals ignore the option. *Signal:* no token in response. *Test:* check portal version on an LTS distro. *Source:* https://bugs.webkit.org/show_bug.cgi?id=240207
- **LNX-CAP-4** A missing or mismatched portal backend (for example no `xdg-desktop-portal-gnome`, `-kde` or `-wlr`, or the wrong one running) means no capture, with a vague error. *Signal:* `org.freedesktop.portal.Error.NotFound`. *Test:* `systemctl --user status xdg-desktop-portal*`. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/ (verify)
- **LNX-CAP-5** Capturing a single window or monitor: window IDs are not stable; the user picks again. *Signal:* stream node changes. *Test:* restart compositor. *Source:* (verify)
- **LNX-CAP-6** Signal Desktop and other Electron apps had no Wayland screen sharing for a long time. Check the app version and flags. *Signal:* black share. *Test:* start share on Wayland. *Source:* https://github.com/signalapp/Signal-Desktop/issues/5350 (verify)
- **LNX-CAP-7** Frames arrive as DMA-BUF or shared memory with different formats (modifiers); decoders need to handle both. *Signal:* green or garbled frames on NVIDIA. *Test:* test on Intel, AMD, NVIDIA. *Source:* (verify)
- **LNX-CAP-8** The screenshot portal returns a file URI; the app cannot read arbitrary paths from a sandbox. *Signal:* file not found. *Test:* run under Flatpak. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Screenshot.html (verify)
- **LNX-CAP-9** The compositor shows its own screen-sharing indicator; the cursor may be hidden or embedded by option. *Signal:* missing cursor. *Test:* `cursor_mode` options. *Source:* (verify)
- **LNX-CAP-10** Password fields and secure surfaces: some compositors blank them. *Signal:* black region. *Test:* capture a lock dialog. *Source:* (verify)

## Audio (AUD)
- ★ **LNX-AUD-1** Distros differ: PipeWire (Fedora, Ubuntu 22.10+, Debian 12+), PulseAudio (older), ALSA only (minimal). Apps that talk to one server break on another. *Signal:* `pactl info` "Server Name". *Test:* test on PipeWire and on PulseAudio. *Source:* https://docs.pipewire.org/ (verify)
- **LNX-AUD-2** PipeWire provides a PulseAudio compatibility layer (`pipewire-pulse`); if missing, Pulse clients cannot connect. *Signal:* "Connection refused". *Test:* stop `pipewire-pulse`. *Source:* https://docs.pipewire.org/page_pulse_module_protocol_native.html (verify)
- ★ **LNX-AUD-3** Default device changes (hotplug USB, Bluetooth connect) while running: streams may follow or stay, depending on policy. Apps that open a device by name at start miss the change. *Signal:* subscribe events (`pa_context_subscribe`). *Test:* plug a headset during playback. *Source:* https://www.freedesktop.org/wiki/Software/PulseAudio/Documentation/Developer/Clients/ (verify)
- **LNX-AUD-4** Device names are not stable across reboots and ports; store by description or let the user choose again. *Signal:* wrong device after reboot. *Test:* reboot with two USB devices. *Source:* (verify)
- **LNX-AUD-5** Sample rate and buffer: PipeWire quantum varies (1024 default), xruns on slow machines. *Signal:* crackles. *Test:* `pw-top`. *Source:* https://docs.pipewire.org/page_config.html (verify)
- **LNX-AUD-6** Exclusive ALSA `hw:` access blocks other apps and fails when the sound server holds the device. *Signal:* "Device or resource busy". *Test:* play while a browser plays. *Source:* (verify)
- **LNX-AUD-7** The microphone permission is a portal feature in sandboxes; no dialog means silence in Flatpak without `--device=all` or PipeWire socket. *Signal:* silent capture. *Test:* run in Flatpak. *Source:* https://docs.flatpak.org/en/latest/sandbox-permissions.html
- **LNX-AUD-8** Echo cancel and noise suppression modules are not loaded by default on PipeWire; no AEC means feedback in calls. *Signal:* echo. *Test:* call on speakers. *Source:* https://docs.pipewire.org/page_module_echo_cancel.html (verify)
- **LNX-AUD-9** Muted default source (laptop mic switch) gives zero data without an error. *Signal:* all-zero buffers. *Test:* mute in sound settings. *Source:* (verify)
- **LNX-AUD-10** Sleep/resume can drop the audio node; streams stall until restarted. *Signal:* stream state "error". *Test:* suspend and resume. *Source:* (verify)
- **LNX-AUD-11** JACK clients and `pipewire-jack` change latency expectations. *Signal:* wrong buffer size. *Test:* run with `pw-jack`. *Source:* (verify)
- **LNX-AUD-12** HDMI and DisplayPort audio appear and disappear with monitors. *Signal:* default sink moves. *Test:* unplug a monitor. *Source:* (verify)

## Bluetooth (BT)
- ★ **LNX-BT-1** Bluetooth headsets switch profile between A2DP (music) and HSP/HFP (call) when a stream opens the mic; audio quality and device name change, and old stacks do not switch back. *Signal:* card profile change event. *Test:* open mic with a Bluetooth headset. *Source:* https://docs.pipewire.org/page_man_pipewire-pulse-module-bluetooth-policy_7.html (verify)
- **LNX-BT-2** WirePlumber (not the older `media-session`) manages profiles; auto-switch can be off. *Signal:* no switch. *Test:* check `wpctl status`. *Source:* https://pipewire.pages.freedesktop.org/wireplumber/ (verify)
- **LNX-BT-3** Codec support (LDAC, aptX, mSBC) depends on distro packaging; wideband speech may be off. *Signal:* 8 kHz mic. *Test:* `pactl list cards`. *Source:* (verify)
- **LNX-BT-4** BlueZ service not running or adapter blocked by rfkill in minimal installs. *Signal:* `org.bluez` missing. *Test:* `rfkill list`. *Source:* (verify)
- **LNX-BT-5** BLE: BlueZ D-Bus API limits, pairing agent needed, scanning permission by polkit. *Signal:* `org.bluez.Error.AuthenticationFailed`. *Test:* pair with a headset. *Source:* https://git.kernel.org/pub/scm/bluetooth/bluez.git/tree/doc (verify)
- **LNX-BT-6** Sandboxes cannot see BlueZ unless granted; Flatpak needs `--system-talk-name=org.bluez`. *Signal:* no devices. *Test:* run in Flatpak. *Source:* https://docs.flatpak.org/en/latest/sandbox-permissions.html

## Portals, Flatpak and Snap (BOX)
- ★ **LNX-BOX-1** Flatpak apps have no network by default; the app must request `--share=network`. *Signal:* all requests fail. *Test:* run in Flatpak without the flag. *Source:* https://docs.flatpak.org/en/latest/sandbox-permissions.html
- ★ **LNX-BOX-2** Flatpak apps cannot see most of the home directory; use the FileChooser portal. Hard-coded `~/Documents` paths fail. *Signal:* file not found. *Test:* run in Flatpak. *Source:* https://docs.flatpak.org/en/latest/sandbox-permissions.html
- **LNX-BOX-3** Hard-coded `~/.config/app` and similar paths lose data on exit unless `--persist` is used; use XDG env vars (`XDG_CONFIG_HOME`). *Signal:* settings reset. *Test:* restart in Flatpak. *Source:* https://docs.flatpak.org/en/latest/sandbox-permissions.html
- **LNX-BOX-4** Lock files in `$TMPDIR` may break. *Signal:* stale lock. *Test:* run two instances. *Source:* https://docs.flatpak.org/en/latest/sandbox-permissions.html
- **LNX-BOX-5** `/dev/kvm`, webcams and other devices are blocked without `--device=...`; USB listing may be limited to the portal. *Signal:* permission denied. *Test:* open the camera. *Source:* https://docs.flatpak.org/en/latest/sandbox-permissions.html
- **LNX-BOX-6** Host services (X11, system D-Bus, PulseAudio) are unavailable unless sockets are granted; D-Bus is filtered, so your app can only own its own names. *Signal:* name denied. *Test:* call another service. *Source:* https://docs.flatpak.org/en/latest/sandbox-permissions.html
- **LNX-BOX-7** `ptrace` on other processes and odd socket types are blocked by seccomp. *Signal:* EPERM. *Test:* run a debugger or `strace`. *Source:* https://docs.flatpak.org/en/latest/sandbox-permissions.html
- **LNX-BOX-8** External drives under `/media`, `/run/media`, `/mnt` are not visible unless granted. *Signal:* path missing. *Test:* mount a USB disk. *Source:* https://docs.flatpak.org/en/latest/sandbox-permissions.html
- **LNX-BOX-9** Static permission flags: variable expansion in `--filesystem` and `--env` does not work. *Signal:* wrong path. *Test:* read manifest. *Source:* https://docs.flatpak.org/en/latest/sandbox-permissions.html
- **LNX-BOX-10** Older Flatpak versions ignore or fail on new permission flags (`input`, `usb`, conditional flags). *Signal:* "unknown option". *Test:* test on Ubuntu LTS Flatpak. *Source:* https://docs.flatpak.org/en/latest/sandbox-permissions.html
- ★ **LNX-BOX-11** Under Flatpak or Snap, launching host programs (xdg-open, `subprocess` of a CLI) does not work. Use `flatpak-spawn --host` (needs permission) or portals (OpenURI). *Signal:* "command not found". *Test:* run `which` in the sandbox. *Source:* https://docs.flatpak.org/en/latest/sandbox-permissions.html (verify)
- **LNX-BOX-12** Portal responses are asynchronous (Request/Response signals on D-Bus); apps that assume a synchronous return hang. *Signal:* no `Response`. *Test:* cancel the dialog. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/ (verify)
- **LNX-BOX-13** Portals also work outside sandboxes if `xdg-desktop-portal` runs; code paths for "sandbox" vs "host" both need tests. *Signal:* `/.flatpak-info` exists in sandbox. *Test:* run both. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/ (verify)
- **LNX-BOX-14** Snap confinement uses interfaces (network, audio-record, camera, home); missing plugs deny silently; `home` excludes dotfiles. *Signal:* AppArmor denial in `journalctl`. *Test:* `snap connections <name>`. *Source:* https://snapcraft.io/docs/supported-interfaces (verify)
- **LNX-BOX-15** Snap and Flatpak start slower on first run and their runtimes pin library versions (themes and fonts differ from the host). *Signal:* different look. *Test:* compare with native. *Source:* (verify)
- **LNX-BOX-16** Autostart in sandboxes needs the Background portal; writing `~/.config/autostart` has no effect. *Signal:* no autostart. *Test:* reboot. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Background.html (verify)
- **LNX-BOX-17** Portal permission store caches the user's choices; no UI to re-ask except settings or `flatpak permission-reset`. *Signal:* permanent deny. *Test:* deny once. *Source:* https://docs.flatpak.org/en/latest/flatpak-command-reference.html (verify)

## Distros, glibc and AppImage (DIST)
- ★ **LNX-DIST-1** A binary built on a new distro needs a newer glibc than old ones provide ("version `GLIBC_2.xx' not found"). Build on the oldest supported distro. *Signal:* loader error at start. *Test:* run on an older container, `objdump -T | grep GLIBC`. *Source:* https://github.com/AppImage/AppImageKit/wiki/Creating-AppImages (verify)
- ★ **LNX-DIST-2** AppImages need FUSE 2 (`libfuse.so.2`). Ubuntu 22.04+ does not install it; on 24.04 the package is `libfuse2t64`. *Signal:* `dlopen(): error loading libfuse.so.2`. *Test:* run on a fresh Ubuntu. *Source:* https://github.com/AppImage/AppImageKit/wiki/FUSE
- **LNX-DIST-3** Do not install the `fuse` package on Ubuntu 22.04 to fix AppImage; install only `libfuse2`. Or use `--appimage-extract-and-run`. *Signal:* broken system after wrong fix. *Test:* read the wiki. *Source:* https://github.com/AppImage/AppImageKit/wiki/FUSE
- **LNX-DIST-4** Missing shared libraries (`libnss3`, `libgtk-3`, `libxss1`, `libasound2`, `libappindicator`) on minimal installs. *Signal:* `error while loading shared libraries`. *Test:* `ldd` in a minimal container. *Source:* (verify)
- **LNX-DIST-5** `libasound2` renamed to `libasound2t64` on Ubuntu 24.04 and Debian 13; `.deb` dependencies can fail. *Signal:* unmet dependency. *Test:* install `.deb` on 24.04. *Source:* https://wiki.debian.org/ReleaseGoals/64bit-time (verify)
- **LNX-DIST-6** Ubuntu 23.10+ restricts unprivileged user namespaces with AppArmor; Electron/Chromium sandbox fails ("setuid sandbox"). *Signal:* chrome-sandbox error. *Test:* run on Ubuntu 24.04. *Source:* https://ubuntu.com/blog/ubuntu-23-10-restricted-unprivileged-user-namespaces (verify)
- **LNX-DIST-7** `chrome-sandbox` needs setuid root in `.deb` and tar installs. *Signal:* "SUID sandbox helper binary was found, but is not configured correctly". *Test:* run from a tarball. *Source:* (verify)
- **LNX-DIST-8** Python, OpenSSL and libstdc++ versions differ; bundling shared libraries can clash with system Mesa/GL drivers. *Signal:* GL crash. *Test:* run bundled app on NVIDIA. *Source:* (verify)
- **LNX-DIST-9** musl-based distros (Alpine) cannot run glibc binaries. *Signal:* "not found" for the binary. *Test:* Alpine container. *Source:* (verify)
- **LNX-DIST-10** Packaging: `.deb`, `.rpm`, AppImage, Flatpak, Snap each differ in update path and permissions; auto-update logic must match the format. *Signal:* update fails on read-only AppImage in system dir. *Test:* update each type. *Source:* (verify)
- **LNX-DIST-11** Architecture: aarch64 desktops (Asahi, ARM laptops); x86-only native modules fail. *Signal:* "Exec format error". *Test:* arm64 VM. *Source:* (verify)
- **LNX-DIST-12** Immutable distros (Fedora Silverblue, SteamOS, NixOS): no writes to `/usr`, no FHS; non-Nix paths fail. *Signal:* "No such file or directory" for the interpreter on NixOS. *Test:* NixOS VM. *Source:* (verify)

## File system (FS)
- ★ **LNX-FS-1** Paths are case-sensitive on most Linux file systems; `Config.json` vs `config.json` work on macOS or Windows and fail here. *Signal:* ENOENT. *Test:* run on ext4. *Source:* (verify)
- **LNX-FS-2** Config and data locations come from XDG variables (`XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_CACHE_HOME`, `XDG_RUNTIME_DIR`); hard-coded paths break non-default setups. *Signal:* files in wrong place. *Test:* set the variables to other paths. *Source:* https://specifications.freedesktop.org/basedir-spec/latest/ (verify)
- **LNX-FS-3** `XDG_RUNTIME_DIR` may be unset (su, cron, SSH) or tmpfs; sockets there vanish at logout. *Signal:* ENOENT. *Test:* run via `ssh`. *Source:* https://specifications.freedesktop.org/basedir-spec/latest/ (verify)
- **LNX-FS-4** Home on NFS or network file systems: file locking and inotify do not work. *Signal:* lock hang; no events. *Test:* mount NFS. *Source:* (verify)
- **LNX-FS-5** inotify watch limit (`fs.inotify.max_user_watches`, default 8192 on older kernels) makes file watchers fail on big trees. *Signal:* `ENOSPC` from `inotify_add_watch`. *Test:* watch many directories. *Source:* https://man7.org/linux/man-pages/man7/inotify.7.html (verify)
- **LNX-FS-6** Open files limit (`ulimit -n` 1024 soft) is hit by apps with many sockets or files. *Signal:* `EMFILE`. *Test:* open 2000 files. *Source:* (verify)
- **LNX-FS-7** File permissions and umask: files created 0644 or 0600 differ; secrets in config files must be 0600. *Signal:* warnings from ssh-like tools. *Test:* `stat`. *Source:* (verify)
- **LNX-FS-8** Symlinks, bind mounts and `/home` on other partitions; moving files across devices fails (`EXDEV`) with `rename`. *Signal:* `EXDEV`. *Test:* temp on tmpfs, target on disk. *Source:* https://man7.org/linux/man-pages/man2/rename.2.html (verify)
- **LNX-FS-9** Trash: moving to trash needs the FreeDesktop trash spec and works per mount; plain delete is permanent. *Signal:* file gone. *Test:* delete on USB disk. *Source:* https://specifications.freedesktop.org/trash-spec/latest/ (verify)
- **LNX-FS-10** File names are bytes, not UTF-8; invalid names crash decoders. *Signal:* decode error. *Test:* create a file with latin-1 bytes. *Source:* (verify)

## HiDPI and scaling (DPI)
- ★ **LNX-DPI-1** Fractional scaling (125%, 150%) on Wayland is done by the compositor; X11 apps through XWayland look blurry, and Qt/GTK/Electron vary in support. *Signal:* blurry text. *Test:* set 150% on GNOME or KDE Wayland. *Source:* (verify)
- **LNX-DPI-2** X11 has one global DPI (`Xft.dpi`); mixed-DPI monitors look wrong on X11. *Signal:* wrong sizes on the second monitor. *Test:* two monitors with different scale. *Source:* (verify)
- **LNX-DPI-3** `GDK_SCALE`, `QT_SCALE_FACTOR`, `QT_AUTO_SCREEN_SCALE_FACTOR` and `--force-device-scale-factor` interact; double scaling is common. *Signal:* UI twice as large. *Test:* set variables. *Source:* https://doc.qt.io/qt-6/highdpi.html (verify)
- **LNX-DPI-4** Windows move between monitors with different scale; images and canvas must re-render on `scaleFactorChanged`. *Signal:* blurry after move. *Test:* drag across monitors. *Source:* (verify)
- **LNX-DPI-5** Screenshot or capture pixel sizes differ from logical sizes; coordinates must be scaled. *Signal:* off-by-scale clicks. *Test:* 200% scale. *Source:* (verify)
- **LNX-DPI-6** Cursor size and theme differ per compositor and XWayland; custom cursors look wrong. *Signal:* tiny cursor. *Test:* HiDPI. *Source:* (verify)

## Desktop shell, tray and notifications (DE)
- ★ **LNX-DE-1** GNOME Shell has no system tray. Tray icons need the AppIndicator/KStatusNotifierItem extension, shipped by default only on some distros (Ubuntu, Fedora variants). Apps that live only in the tray become unreachable. *Signal:* no icon. *Test:* vanilla GNOME. *Source:* https://bugzilla.redhat.com/show_bug.cgi?id=1709401
- **LNX-DE-2** Electron 8+ supports only StatusNotifier/AppIndicator for tray icons, not the old XEmbed. *Signal:* missing icon on older shells. *Test:* GNOME with and without extension. *Source:* https://bugs.archlinux.org/task/65483
- **LNX-DE-3** Tray icons need the D-Bus name `org.kde.StatusNotifierWatcher`; if the host is not running at launch, icons may stay missing. *Signal:* Qt tray not shown at start-up. *Test:* start the app before the panel. *Source:* https://bugs.launchpad.net/bugs/1905370
- **LNX-DE-4** Tray click and menu behavior differ (left click, scroll, DBusMenu); left-click-to-open does not work everywhere. *Signal:* click does nothing. *Test:* KDE vs GNOME. *Source:* (verify)
- ★ **LNX-DE-5** Always provide a way to open and quit the app without the tray (window, launcher, CLI). *Signal:* hidden app after closing the window. *Test:* disable tray support. *Source:* (verify)
- **LNX-DE-6** Notifications use `org.freedesktop.Notifications`; actions, markup, images and persistence are optional per server (`GetCapabilities`). *Signal:* buttons missing. *Test:* check capabilities on GNOME, KDE, dunst. *Source:* https://specifications.freedesktop.org/notification-spec/latest/ (verify)
- **LNX-DE-7** Notification clicks need activation tokens to focus your window on Wayland. *Signal:* click does not raise the window. *Test:* click while unfocused. *Source:* https://specifications.freedesktop.org/notification-spec/latest/ (verify)
- **LNX-DE-8** Do Not Disturb (GNOME and KDE) hides banners; no API to detect it everywhere. *Signal:* notification missing. *Test:* enable DND. *Source:* (verify)
- **LNX-DE-9** `.desktop` files and app ID must match the window class/app_id, or the dock shows a generic icon and groups wrong. *Signal:* wrong icon. *Test:* compare `app_id` with the desktop file name. *Source:* https://specifications.freedesktop.org/desktop-entry-spec/latest/ (verify)
- **LNX-DE-10** Autostart via `~/.config/autostart/*.desktop` works on host installs; GNOME Wayland sessions run it after login but with minimal env. *Signal:* missing env vars. *Test:* reboot. *Source:* https://specifications.freedesktop.org/autostart-spec/latest/ (verify)
- **LNX-DE-11** Default apps and URL handlers (`xdg-open`, `x-scheme-handler`) are per desktop; custom URL schemes need a `MimeType` entry and `update-desktop-database`. *Signal:* link does nothing. *Test:* `xdg-open myapp://x`. *Source:* https://specifications.freedesktop.org/mime-apps-spec/latest/ (verify)
- **LNX-DE-12** Dark mode: read `org.freedesktop.appearance color-scheme` from the Settings portal; GTK and Qt themes differ. *Signal:* light app in dark desktop. *Test:* toggle the setting. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Settings.html (verify)

## Keyring (KEY)
- ★ **LNX-KEY-1** Secrets use the Secret Service API (`org.freedesktop.secrets`: GNOME Keyring, KWallet, KeePassXC). If none runs (minimal WMs, SSH, headless), storing a token fails. *Signal:* libsecret error "org.freedesktop.secrets not provided". *Test:* run without a keyring daemon. *Source:* https://specifications.freedesktop.org/secret-service-spec/latest/ (verify)
- **LNX-KEY-2** The keyring may be locked at start (autologin, fingerprint login) and prompts for a password at odd times. *Signal:* prompt on first use. *Test:* enable autologin. *Source:* (verify)
- **LNX-KEY-3** Electron `safeStorage` falls back to a hard-coded key (`basic_text`) if no keyring is found. Check `getSelectedStorageBackend`. *Signal:* backend "basic_text". *Test:* run without keyring. *Source:* https://www.electronjs.org/docs/latest/api/safe-storage (verify)
- **LNX-KEY-4** Sandboxes reach the keyring through the Secret portal or a granted D-Bus name. *Signal:* `AccessDenied`. *Test:* run in Flatpak. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Secret.html (verify)
- **LNX-KEY-5** KDE (KWallet) and GNOME keyrings do not share items; migrating desktop loses secrets. *Signal:* logged out after switching DE. *Test:* two DEs. *Source:* (verify)

## Sleep and resume (PWR)
- ★ **LNX-PWR-1** On suspend, network, audio and sockets die; after resume, connections are stale. Listen to logind `PrepareForSleep` and reconnect. *Signal:* D-Bus signal `PrepareForSleep(false)`. *Test:* `systemctl suspend`. *Source:* https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html (verify)
- **LNX-PWR-2** Monotonic timers stop during suspend (`CLOCK_MONOTONIC`); use `CLOCK_BOOTTIME` or wall clock for elapsed time. *Signal:* timers late after resume. *Test:* suspend 1 minute. *Source:* https://man7.org/linux/man-pages/man2/clock_gettime.2.html (verify)
- **LNX-PWR-3** Inhibitor locks (`systemd-inhibit`, delay type) allow short cleanup before sleep (about 5 s); long work is cut. *Signal:* `InhibitDelayMaxSec`. *Test:* hold a delay lock. *Source:* https://www.freedesktop.org/software/systemd/man/latest/systemd-inhibit.html (verify)
- **LNX-PWR-4** Lid close, screen lock and idle: screen lock does not suspend; apps should not assume a locked session is suspended. *Signal:* `LockedHint`. *Test:* lock screen. *Source:* https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html (verify)
- **LNX-PWR-5** User services stop at logout unless lingering is on (`loginctl enable-linger`). *Signal:* daemon gone. *Test:* log out. *Source:* https://www.freedesktop.org/software/systemd/man/latest/loginctl.html (verify)
- **LNX-PWR-6** Power profiles daemon, TLP and laptop battery saver throttle CPU and Wi-Fi power-save adds latency. *Signal:* jitter. *Test:* battery-saver mode. *Source:* (verify)
- **LNX-PWR-7** Session lock and switch user: another user's session can be active, and your app is in an inactive session (no GPU, no capture). *Signal:* `Active` false. *Test:* switch user. *Source:* (verify)

## Network (NET)
- **LNX-NET-1** NetworkManager, systemd-networkd, netplan or `connman` differ; use `NetworkManager` D-Bus state or the `NetworkMonitor` of GIO instead of parsing `ifconfig`. *Signal:* `ifconfig` missing. *Test:* minimal distro. *Source:* https://networkmanager.dev/docs/api/latest/ (verify)
- **LNX-NET-2** DNS: `systemd-resolved` stub at 127.0.0.53 breaks apps that read `/etc/resolv.conf` inside containers or VPNs. *Signal:* DNS failure in a container. *Test:* run in Docker. *Source:* https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html (verify)
- **LNX-NET-3** Captive portals and VPN (split DNS) change reachability; `NM` connectivity state "limited" or "portal". *Signal:* NM state. *Test:* captive portal. *Source:* https://networkmanager.dev/docs/api/latest/nm-dbus-types.html (verify)
- **LNX-NET-4** Firewalls (`ufw`, `firewalld`) block inbound LAN ports and mDNS (Avahi); LAN discovery fails. *Signal:* no peers. *Test:* enable `ufw`. *Source:* (verify)
- **LNX-NET-5** IPv6-only, proxies (`http_proxy` env vs GNOME proxy settings) differ per toolkit. *Signal:* app ignores proxy. *Test:* set proxy in system settings. *Source:* (verify)
- **LNX-NET-6** Wi-Fi roaming and MAC randomization change IP and drop sockets. *Signal:* connection reset. *Test:* switch access point. *Source:* (verify)

## Locale and fonts (LOC)
- **LNX-LOC-1** Locale variables (`LANG`, `LC_ALL`) can be unset or `C`/`POSIX` in services and containers; Python and others then use ASCII for files and output. *Signal:* `UnicodeEncodeError`. *Test:* `LC_ALL=C`. *Source:* (verify)
- **LNX-LOC-2** Fonts: no CJK, emoji or Arabic fonts on minimal installs; text shows boxes. *Signal:* tofu glyphs. *Test:* minimal container. *Source:* https://www.freedesktop.org/wiki/Software/fontconfig/ (verify)
- **LNX-LOC-3** Font fallback and rendering (hinting, subpixel) differ per desktop settings; pixel-based screenshot tests are flaky. *Signal:* diffs in snapshots. *Test:* run tests on one pinned container. *Source:* (verify)
- **LNX-LOC-4** Input methods (IBus, Fcitx5) need `GTK_IM_MODULE`/`QT_IM_MODULE` or Wayland text-input protocols; CJK input fails in some apps. *Signal:* no candidate window. *Test:* Pinyin with Fcitx on Wayland. *Source:* https://fcitx-im.org/wiki/Using_Fcitx_5_on_Wayland (verify)
- **LNX-LOC-5** Keyboard layouts: key names and shortcuts depend on layout (AZERTY, Dvorak); use key codes for physical shortcuts. *Signal:* shortcut wrong. *Test:* switch layout. *Source:* (verify)
- **LNX-LOC-6** Time zone from `/etc/localtime`, containers default to UTC. *Signal:* wrong times. *Test:* `TZ` variable. *Source:* (verify)

## Accessibility (A11Y)
- ★ **LNX-A11Y-1** Screen readers (Orca) use AT-SPI over D-Bus; custom-drawn canvases (games, Electron without accessibility, Skia UIs) expose nothing. *Signal:* Orca silent. *Test:* run Orca (`orca`), tab through. *Source:* https://gitlab.gnome.org/GNOME/orca (verify)
- **LNX-A11Y-2** Chromium and Electron turn on accessibility only when an AT is detected; `--force-renderer-accessibility` may be needed. *Signal:* tree empty. *Test:* `accerciser`. *Source:* https://www.electronjs.org/docs/latest/tutorial/accessibility (verify)
- **LNX-A11Y-3** GTK4 and Qt expose roles via AT-SPI; incomplete labels on icon buttons. *Signal:* "unlabelled". *Test:* Accerciser. *Source:* https://docs.gtk.org/gtk4/section-accessibility.html (verify)
- **LNX-A11Y-4** High contrast, large text and reduced motion settings are in the Settings portal; many apps ignore them. *Signal:* ignored setting. *Test:* toggle `contrast`. *Source:* https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Settings.html (verify)
- **LNX-A11Y-5** On Wayland, assistive tools (on-screen keyboards, sticky keys, switch devices) rely on compositor support; `xdotool`-style helpers do not work. *Signal:* helper has no effect. *Test:* use an OSK on Wayland. *Source:* (verify)
- **LNX-A11Y-6** Keyboard navigation: focus order, visible focus ring and Escape/Enter behavior vary by toolkit. *Signal:* focus lost. *Test:* use only the keyboard. *Source:* (verify)
