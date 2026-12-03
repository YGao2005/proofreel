# macOS: things that break in production apps

## How to use this file

1. Skim the index below and the section titles; pick the sections that touch your feature.
2. Open only those items. Each item has a signal to watch for and a cheap test.
3. Items marked ★ are the ones coding agents miss most often. Items with source "(verify)" come from general knowledge: confirm before you rely on them.

## Index

- Audio hardware and routes (MAC-AUDIO): 19 items
- Screen, camera and capture (MAC-CAP): 21 items
- Permissions and privacy (TCC) (MAC-TCC): 24 items
- Distribution, install and updates (MAC-DIST): 26 items
- App lifecycle and power (MAC-LIFE): 17 items
- Windows, displays and UI (MAC-WIN): 23 items
- Input (MAC-INPUT): 13 items
- Accessibility and localization (MAC-A11Y): 15 items
- Files and data (MAC-FILES): 27 items
- Networking (MAC-NET): 16 items
- Background work and notifications (MAC-BG): 11 items
- Webviews, Electron and Tauri (MAC-WEB): 16 items
- OS version differences (MAC-OS): 15 items

Total: 243 items.

## Audio hardware and routes

- ★ **MAC-AUDIO-1** The audio engine stops itself when the route or hardware format changes, and the graph keeps the old format. *Signal:* AVAudioEngineConfigurationChange notification; engine.isRunning false. *Test:* Plug or unplug headphones, or change the default device in Sound settings, during playback or recording. *Source:* https://developer.apple.com/documentation/avfaudio/avaudioengineconfigurationchangenotification ; https://developer.apple.com/forums/thread/745534
- ★ **MAC-AUDIO-2** A tap or connection made with a fixed format crashes or throws when the input device changes sample rate or channels. *Signal:* "Invalid input sample rate", format mismatch exception. *Test:* Install the tap with the hardware format read after each change; switch input to a Bluetooth headset mid-run. *Source:* https://developer.apple.com/forums/thread/705706 ; https://developer.apple.com/forums/thread/663162
- ★ **MAC-AUDIO-3** Turning on the AirPods microphone moves the headset to the HFP profile: input runs at 16 kHz and playback quality drops. *Signal:* Input device rate 16000, output rate falls; A2DP to HFP switch. *Test:* Connect AirPods, start capture, listen to playback, read both device rates. *Source:* https://supermegaultragroovy.com/2021/01/28/more-on-avaudioengine-airpods/
- **MAC-AUDIO-4** After the input source changes, the engine input node can keep the old source; reuse of the engine fails. *Signal:* inputNode format does not match the new device. *Test:* Change the input device while the engine runs; compare formats; rebuild the engine. *Source:* https://developer.apple.com/forums/thread/649788
- ★ **MAC-AUDIO-5** On Sequoia, a device stream format change (for example 48000 to 24000) arrives as a property notification that apps do not handle. *Signal:* kAudioDevicePropertyStreamFormat change. *Test:* Connect AirPods on Sequoia and log stream format listeners. *Source:* https://developer.apple.com/forums/thread/770232
- **MAC-AUDIO-6** Voice processing fails when the input and output devices differ (aggregate device channel mismatch). *Signal:* setVoiceProcessingEnabled error; engine start fails. *Test:* Use a USB mic with Bluetooth output and enable voice processing. *Source:* https://developer.apple.com/forums/thread/810129
- **MAC-AUDIO-7** Enabling voice processing right after engine start can crash. *Signal:* Crash in AUAudioUnit/voice processing. *Test:* Enable voice processing before start, then restart quickly in a loop. *Source:* https://developer.apple.com/forums/thread/730489
- **MAC-AUDIO-8** On macOS Tahoe, building an engine with input-to-output playthrough can fail to set up. *Signal:* Engine start error -10875 style. *Test:* Connect inputNode to outputNode on Tahoe with different devices. *Source:* https://developer.apple.com/forums/thread/803091
- **MAC-AUDIO-9** Core Audio process taps can return all-zero buffers while audio is audible, for example after Bluetooth sleep/wake with the same device UID. *Signal:* Buffers all zero, RMS 0. *Test:* Sleep AirPods case, wake, check tap RMS; add a watchdog. *Source:* https://developer.apple.com/forums/thread/825780
- ★ **MAC-AUDIO-10** All-zero PCM looks like real silence, so a missing-audio bug looks like a quiet room. *Signal:* Zero buffers for many seconds. *Test:* Log peak level per second; flag long exact zeros against a known playing source. *Source:* https://developer.apple.com/forums/thread/825780
- **MAC-AUDIO-11** Aggregate devices drift because sub-devices have different clocks. *Signal:* Crackle, growing latency. *Test:* Build an aggregate of two interfaces, play 30 min, measure drift; enable drift compensation. *Source:* (verify)
- **MAC-AUDIO-12** Virtual devices (loopback, meeting apps) show odd sample rates and channel counts; code that assumes stereo breaks. *Signal:* Channel count not 1 or 2. *Test:* Select a virtual device as default and run the feature. *Source:* (verify)
- **MAC-AUDIO-13** Input and output devices with different sample rates (44.1 vs 48 kHz) force conversion or failure. *Signal:* Format mismatch errors on connect. *Test:* Set the two devices to different rates in Audio MIDI Setup. *Source:* (verify)
- **MAC-AUDIO-14** A Bluetooth device appears in the list before it is ready; the first buffers are silent or the start fails. *Signal:* Device alive but zero input for 1-3 s. *Test:* Connect a headset and start capture at once; add start retry. *Source:* (verify)
- ★ **MAC-AUDIO-15** Wake from sleep re-enumerates devices; the engine stays stopped and device IDs change. *Signal:* NSWorkspace.didWakeNotification; stale AudioObjectID. *Test:* Sleep and wake with the feature active; rebuild the engine on wake. *Source:* (verify)
- **MAC-AUDIO-16** Real-time audio callbacks that lock, allocate or log cause dropouts under CPU load. *Signal:* Glitches, overload counts. *Test:* Run a CPU stress tool while recording; count dropouts. *Source:* (verify)
- **MAC-AUDIO-17** Without echo cancellation, speaker output feeds the mic and the assistant hears itself. *Signal:* Self-triggered turns. *Test:* Play speech on built-in speakers with the mic open; compare with and without voice processing. *Source:* (verify)
- **MAC-AUDIO-18** Default output change mid-playback: AVPlayer follows, a custom engine does not. *Signal:* Default device property listener. *Test:* Switch output device in Control Center during playback. *Source:* (verify)
- **MAC-AUDIO-19** Speech recognition (SFSpeechRecognizer) has its own permission, language and on-device limits; server mode has a length limit. *Signal:* SFSpeechRecognizer.supportsOnDeviceRecognition false; error 1110. *Test:* Run with an unsupported language and with Wi-Fi off. *Source:* (verify)

## Screen, camera and capture

- ★ **MAC-CAP-1** Sequoia asks users to re-approve Screen Recording about monthly; capture stops until approved. *Signal:* Permission alert; CGPreflightScreenCaptureAccess false. *Test:* Move the clock forward, or reset with tccutil reset ScreenCapture, and check the app recovers. *Source:* https://www.macrumors.com/2024/08/15/macos-sequoia-screen-recording-app-permissions/ ; https://developer.apple.com/forums/thread/761443
- **MAC-CAP-2** Sequoia 15.1 lowered the prompt rate for apps in regular use, but the rate still depends on use. *Signal:* Same alert, fewer times. *Test:* Test both a daily-used and a rarely used build. *Source:* https://macrumors.com/2024/10/07/apple-screen-recording-popup-update
- ★ **MAC-CAP-3** ScreenCaptureKit streams can stop after 10-15 minutes with no error. *Signal:* Frame callbacks end; no didStopWithError. *Test:* Run a 30 min capture; add a frame-gap watchdog that restarts the stream. *Source:* https://developer.apple.com/forums/thread/822432
- **MAC-CAP-4** Recording with captureMicrophone true can produce corrupt output. *Signal:* Bad file from SCRecordingOutput. *Test:* Record 1 min with mic on, play back. *Source:* https://developer.apple.com/forums/thread/805892
- **MAC-CAP-5** System audio capture can crash with EXC_BAD_ACCESS after a few minutes. *Signal:* Crash in SCStream audio handler. *Test:* Run system audio capture 10 min with audio playing. *Source:* https://developer.apple.com/forums/thread/775307
- **MAC-CAP-6** SCStream audio can be all zero for some call apps (VoIP audio) while other audio works. *Signal:* Zero PCM from Zoom or Teams audio. *Test:* Capture a call app and a music app side by side. *Source:* https://developer.apple.com/forums/thread/848245
- **MAC-CAP-7** SCStream audio is not delivered on some macOS 13.x builds. *Signal:* No audio buffers, no error. *Test:* Run the sample on the minimum OS version you support. *Source:* https://developer.apple.com/forums/thread/727709
- **MAC-CAP-8** Core Audio process taps are an alternative to ScreenCaptureKit when only system audio is needed; Apple staff suggest it. *Signal:* AudioHardwareCreateProcessTap. *Test:* Compare both on a 30 min run. *Source:* https://developer.apple.com/forums/thread/822432
- **MAC-CAP-9** Screen capture access can change at runtime; apps must call preflight, not assume. *Signal:* CGPreflightScreenCaptureAccess, CGRequestScreenCaptureAccess. *Test:* Revoke in Settings while running. *Source:* https://developer.apple.com/documentation/screencapturekit/capturing-screen-content-in-macos
- **MAC-CAP-10** Minimized windows, other Spaces and some full-screen windows are missing from window capture. *Signal:* SCShareableContent.windows lacks the window. *Test:* Capture a minimized window and a window on another Space. *Source:* (verify)
- **MAC-CAP-11** DRM-protected video (streaming services) is captured black or silent. *Signal:* Black frames for one window only. *Test:* Capture a protected streaming player. *Source:* (verify)
- **MAC-CAP-12** Capture sizes are in points; Retina displays need pixel scaling or output is blurry or half size. *Signal:* SCStreamConfiguration width/height. *Test:* Capture on a Retina and a 1x external display. *Source:* (verify)
- **MAC-CAP-13** Display hot-plug or sleep during capture invalidates the content filter. *Signal:* didStopWithError; display ID gone. *Test:* Unplug the captured display while recording. *Source:* (verify)
- **MAC-CAP-14** macOS shows system recording indicators and a content-sharing picker; custom pickers can confuse users. *Signal:* SCContentSharingPicker (macOS 14+). *Test:* Open the picker, cancel, and check the app state. *Source:* (verify)
- **MAC-CAP-15** CGWindowListCreateImage is deprecated and obsolete in newer SDKs; old screenshot code returns nothing. *Signal:* Null image. *Test:* Run the screenshot path on the newest OS. *Source:* (verify)
- **MAC-CAP-16** A window with NSWindow.sharingType .none is black in captures and screen shares. *Signal:* Black window in recording. *Test:* Share the screen while your overlay shows. *Source:* (verify)
- **MAC-CAP-17** Another app may already use the camera; Continuity Camera iPhones appear and vanish from the device list. *Signal:* AVCaptureDevice.DiscoverySession KVO, device connected/disconnected. *Test:* Bring an iPhone near the Mac, then lock it. *Source:* (verify)
- **MAC-CAP-18** The system can pick Continuity Camera as the default camera without the user asking. *Signal:* AVCaptureDevice.userPreferredCamera. *Test:* Wake a nearby iPhone and start the camera feature. *Source:* (verify)
- **MAC-CAP-19** Camera effects (Center Stage, Portrait, Studio Light, Reactions) change format or add system UI. *Signal:* AVCaptureDevice.isCenterStageEnabled; activeFormat change. *Test:* Toggle effects in Control Center during capture. *Source:* (verify)
- **MAC-CAP-20** Closed lid on a laptop means no built-in camera; the device list changes. *Signal:* Device removed notification. *Test:* Close the lid with an external display. *Source:* (verify)
- **MAC-CAP-21** Camera authorization denied or restricted gives an empty or failing session, not a clear error. *Signal:* AVCaptureDevice.authorizationStatus. *Test:* Deny, then start the camera feature. *Source:* (verify)

## Permissions and privacy (TCC)

- ★ **MAC-TCC-1** A new build with a different code signature or designated requirement loses all granted permissions. *Signal:* TCC prompt again after update; csreq mismatch. *Test:* Install build A, grant, install build B signed with another identity. *Source:* https://developer.apple.com/forums/thread/785384 ; https://developer.apple.com/forums/thread/795739
- ★ **MAC-TCC-2** Ad hoc signed or debug builds get a new identity each build, so Screen Recording or Accessibility reset every build. *Signal:* Same app, new prompt after rebuild. *Test:* Rebuild twice with ad hoc signing and compare. *Source:* https://developer.apple.com/forums/thread/795739
- **MAC-TCC-3** Adding files to the bundle after signing breaks the seal; privacy subsystems stop tracking the app. *Signal:* codesign --verify fails. *Test:* Run codesign --verify --deep --strict after packaging. *Source:* https://developer.apple.com/forums/thread/795739
- ★ **MAC-TCC-4** With hardened runtime but without the audio-input entitlement, the microphone prompt never appears and access fails. *Signal:* No prompt; AVAudioApplication record permission denied. *Test:* Run the notarized build on a clean user account. *Source:* https://developer.apple.com/forums/thread/741303
- **MAC-TCC-5** A missing NSMicrophoneUsageDescription or NSCameraUsageDescription terminates the app on first access. *Signal:* Crash log: privacy-sensitive data without usage description. *Test:* Check Info.plist keys for each permission used. *Source:* (verify)
- ★ **MAC-TCC-6** Reports on 26.x of a notarized app getting "rejected" with no prompt shown. *Signal:* Permission request returns denied instantly. *Test:* Reset with tccutil reset Microphone <bundle id> and retry on the newest OS. *Source:* https://developer.apple.com/forums/thread/835256
- **MAC-TCC-7** Accessibility is granted, yet AX APIs sporadically return no data; a broken signature is one cause. *Signal:* AXError.cannotComplete, empty attributes. *Test:* Query a focused window title in a loop; verify signature. *Source:* https://developer.apple.com/forums/thread/703188
- ★ **MAC-TCC-8** Screen Recording, Input Monitoring and Accessibility changes often only work after the app relaunches. *Signal:* Permission shows on but API still denies. *Test:* Grant while running; check without relaunch. *Source:* (verify)
- **MAC-TCC-9** tccutil reset lets tests re-trigger prompts; the Local Network permission is not covered. *Signal:* tccutil reset <Service> <bundle id>. *Test:* Run reset in the test setup and rerun the first-run flow. *Source:* https://mjtsai.com/blog/2023/02/09/resetting-tcc
- **MAC-TCC-10** After reinstalling, a stale toggle in Settings can look on while the app has no access. *Signal:* Toggle on, API denied. *Test:* Remove the entry with minus, add again. *Source:* (verify)
- **MAC-TCC-11** A command-line tool or child process uses the permission of its "responsible" parent app (Terminal, IDE), so tests pass locally but fail for users. *Signal:* Works in Terminal, fails in Finder launch. *Test:* Launch via open and via the app icon, not from a shell. *Source:* (verify)
- **MAC-TCC-12** Helpers and XPC services that call protected APIs need their own signature and sometimes their own grant. *Signal:* Prompt names the helper. *Test:* Run the feature that the helper performs on a clean account. *Source:* (verify)
- **MAC-TCC-13** Full Disk Access has no request API; apps probe a protected path and send the user to Settings. *Signal:* open() on a protected file fails EPERM. *Test:* Remove FDA and run the feature. *Source:* (verify)
- **MAC-TCC-14** Automation (Apple Events) needs NSAppleEventsUsageDescription and the apple-events entitlement; denial returns -1743. *Signal:* errAEEventNotPermitted. *Test:* Deny automation of Finder or Mail and run the action. *Source:* (verify)
- ★ **MAC-TCC-15** Prompts show once; after "Don't Allow" the app must send the user to Settings instead of asking again. *Signal:* Status denied, no prompt. *Test:* Deny once, relaunch, tap the feature again. *Source:* (verify)
- **MAC-TCC-16** Calendar and Reminders use full or write-only access with separate request methods in macOS 14+. *Signal:* EKEventStore.requestFullAccessToEvents. *Test:* Grant write-only and read events. *Source:* (verify)
- **MAC-TCC-17** Location needs a run loop and authorization callbacks; with Wi-Fi off or on a desktop Mac, fixes fail. *Signal:* CLLocationManager didFailWithError. *Test:* Turn Wi-Fi off and request location. *Source:* (verify)
- **MAC-TCC-18** Bluetooth needs NSBluetoothAlwaysUsageDescription; denied state returns an unauthorized manager. *Signal:* CBManager.authorization. *Test:* Deny and scan. *Source:* (verify)
- **MAC-TCC-19** MDM PPPC profiles cannot silently grant camera, mic or screen recording; at most allow standard users to approve. *Signal:* Managed Mac shows prompt or error. *Test:* Test on a managed Mac or read the PPPC docs. *Source:* (verify)
- **MAC-TCC-20** Event taps: listen-only needs Input Monitoring, modifying needs Accessibility; macOS disables a slow tap. *Signal:* kCGEventTapDisabledByTimeout. *Test:* Block the tap callback 1 s and check the tap recovers. *Source:* (verify)
- **MAC-TCC-21** Access to Desktop, Documents, Downloads and removable volumes prompts even for non-sandboxed apps. *Signal:* Prompt on first listing. *Test:* Read ~/Documents on a clean account. *Source:* (verify)
- **MAC-TCC-22** App Management permission blocks one app from modifying or deleting another app's bundle (updaters, uninstallers). *Signal:* Operation not permitted on /Applications/Other.app. *Test:* Run updater against a second app on Ventura+. *Source:* (verify)
- **MAC-TCC-23** Permissions are per user account; a second account starts with none. *Signal:* Prompts again for each user. *Test:* Test with a new standard user. *Source:* (verify)
- **MAC-TCC-24** The orange or green privacy dot and Control Center entries show which app uses mic or camera; a hidden mic use looks like spying. *Signal:* Indicator in the menu bar. *Test:* Check the dot appears only when you record. *Source:* (verify)

## Distribution, install and updates

- ★ **MAC-DIST-1** An app run from Downloads or a mounted DMG is translocated: random read-only path, relative resources fail. *Signal:* Bundle path contains AppTranslocation. *Test:* Unzip, double-click from Downloads and print Bundle.main.bundlePath. *Source:* https://eclecticlight.co/2024/05/14/lost-in-translocation/ ; https://eclecticlight.co/2022/09/06/dont-run-that-app-where-it-landed-how-translocation-can-cause-crashes/
- **MAC-DIST-2** A translocated app cannot update itself; Sparkle shows an error. *Signal:* "can't be updated if running from location it was downloaded to". *Test:* Run an old build from Downloads and press Check for Updates. *Source:* https://developer.apple.com/forums/thread/857511 ; https://developer.apple.com/forums/thread/724969
- **MAC-DIST-3** You can detect translocation and ask the user to move the app to Applications. *Signal:* Path check, SecTranslocateIsTranslocatedURL. *Test:* Run from Downloads; show the move prompt. *Source:* https://eclecticlight.co/2025/10/16/check-if-an-app-is-stuck-in-translocation/
- **MAC-DIST-4** A sandboxed updater needs mach-lookup exceptions for Sparkle services, or the updater fails. *Signal:* "Sandbox: deny mach-lookup ...-spks". *Test:* Run the sandboxed build and update. *Source:* https://github.com/sparkle-project/Sparkle/discussions/2290
- **MAC-DIST-5** Update can fail with "Operation not permitted" when ditto cannot replace the bundle. *Signal:* Updater error log. *Test:* Update an app installed by another user or in a protected folder. *Source:* https://developer.apple.com/forums/thread/761433
- ★ **MAC-DIST-6** Notarization fails on missing hardened runtime, missing secure timestamp, or unsigned nested binaries. *Signal:* notarytool log issues. *Test:* Run notarytool submit with log on every release candidate. *Source:* https://developer.apple.com/documentation/security/resolving-common-notarization-issues
- **MAC-DIST-7** The get-task-allow debug entitlement in a release build makes notarization reject the app. *Signal:* notarytool log: entitlement. *Test:* Run codesign -d --entitlements - on the release app. *Source:* https://developer.apple.com/documentation/security/resolving-common-notarization-issues
- **MAC-DIST-8** An unstapled app needs the network on first launch for the Gatekeeper check; offline first run is slow or fails. *Signal:* stapler validate fails. *Test:* First run with Wi-Fi off after a download. *Source:* https://developer.apple.com/documentation/xcode/packaging-mac-software-for-distribution
- **MAC-DIST-9** Gatekeeper may keep the quarantine flag even on notarized apps; test on a machine where the file was downloaded, not copied. *Signal:* xattr com.apple.quarantine. *Test:* Download the DMG through a browser to a clean VM. *Source:* https://developer.apple.com/forums/thread/732370
- ★ **MAC-DIST-10** Local builds that never had quarantine hide Gatekeeper problems; always test the downloaded release artifact. *Signal:* spctl --assess rejects. *Test:* Run spctl --assess -vv on the downloaded app. *Source:* (verify)
- **MAC-DIST-11** On Sequoia the Control-click Open bypass is gone; users must use Privacy & Security to open blocked apps. *Signal:* Gatekeeper dialog without Open button. *Test:* Test an unnotarized build on Sequoia or later. *Source:* (verify)
- **MAC-DIST-12** Hardened runtime blocks JIT, unsigned plugins and library injection unless entitlements are set. *Signal:* allow-jit, disable-library-validation missing; crash at dlopen. *Test:* Launch the release build with plugins or a JS runtime. *Source:* (verify)
- **MAC-DIST-13** Helper apps inside bundles (Electron, XPC) each need correct signature and inherited entitlements. *Signal:* Helper crashes at launch. *Test:* Run codesign --verify on every nested helper. *Source:* (verify)
- ★ **MAC-DIST-14** SMAppService register can succeed while status is requiresApproval; the helper does not run until the user allows it. *Signal:* SMAppService.status == .requiresApproval. *Test:* Register, do not approve, check the app flow. *Source:* https://developer.apple.com/documentation/servicemanagement/smappservice
- **MAC-DIST-15** Users can switch a login item off in Settings; apps must read status at each launch. *Signal:* SMAppService.status .notRegistered. *Test:* Disable the item in Login Items, relaunch. *Source:* https://developer.apple.com/documentation/servicemanagement/smappservice
- **MAC-DIST-16** Login item and launch agent registration fails for a bad plist path or invalid signature. *Signal:* register() throws. *Test:* Run register on a build from the final bundle layout. *Source:* https://developer.apple.com/documentation/servicemanagement/smappservice
- **MAC-DIST-17** Login items launched at login start with no UI and a different environment. *Signal:* Launch reason, NSApp.isActive false. *Test:* Log out and in; verify the app stays quiet. *Source:* (verify)
- **MAC-DIST-18** The old SMJobBless path is deprecated; privileged helpers need SMAppService daemons on newer macOS. *Signal:* SMJobBless deprecation. *Test:* Install the privileged helper on a clean Mac. *Source:* (verify)
- **MAC-DIST-19** Intel-only plugins or helpers fail in an arm64 app and the reverse; Rosetta may not be installed. *Signal:* "Bad CPU type in executable". *Test:* lipo -archs on every bundled binary. *Source:* (verify)
- **MAC-DIST-20** Code can detect Rosetta translation; performance and SIMD availability differ. *Signal:* sysctl.proc_translated. *Test:* Run the Intel slice under arch -x86_64. *Source:* (verify)
- **MAC-DIST-21** Bundled third-party libraries are often thin; a universal app then crashes on one CPU type. *Signal:* dlopen fails. *Test:* lipo -archs for each dylib. *Source:* (verify)
- ★ **MAC-DIST-22** Using an API newer than LSMinimumSystemVersion crashes at launch on older macOS (missing symbols). *Signal:* dyld Symbol not found. *Test:* Run on the oldest supported OS in a VM. *Source:* (verify)
- **MAC-DIST-23** Binaries linked with an old SDK see macOS 11+ as 10.16 in version checks. *Signal:* ProcessInfo.operatingSystemVersion 10.16. *Test:* Never parse version strings; use #available. *Source:* (verify)
- **MAC-DIST-24** Mac App Store apps run in a sandbox; missing network, mic or camera entitlements fail silently. *Signal:* com.apple.security.network.client missing. *Test:* Check sandbox denials in Console for "deny". *Source:* (verify)
- **MAC-DIST-25** Restricted entitlements need a provisioning profile; without it the system kills the app at launch. *Signal:* taskgated / AMFI "code signature invalid". *Test:* Run spctl and codesign on the final package. *Source:* (verify)
- **MAC-DIST-26** Replacing the app bundle while it runs can crash it when it lazy-loads resources. *Signal:* Crash after update. *Test:* Update while the app is running and use features not yet loaded. *Source:* (verify)

## App lifecycle and power

- ★ **MAC-LIFE-1** Sleep and wake kill timers, sockets and streams; the app must reconnect and rescan devices. *Signal:* NSWorkspace.willSleep / didWake. *Test:* pmset sleepnow, then wake and use the feature. *Source:* (verify)
- **MAC-LIFE-2** Closing the lid sleeps the Mac unless an external display and power are attached (clamshell). *Signal:* Display config change; sleep. *Test:* Close lid with and without an external display. *Source:* (verify)
- **MAC-LIFE-3** Long jobs need a power assertion or the Mac idles to sleep mid-task. *Signal:* IOPMAssertionCreateWithName; pmset -g assertions. *Test:* Run the job with display off; check pmset -g assertions. *Source:* (verify)
- ★ **MAC-LIFE-4** App Nap slows timers and I/O of hidden apps and menu bar apps. *Signal:* NSProcessInfo.beginActivity; timers late. *Test:* Hide the app for 5 min, then measure timer jitter. *Source:* (verify)
- **MAC-LIFE-5** Low Power Mode lowers CPU and network speed and delays background work. *Signal:* ProcessInfo.isLowPowerModeEnabled; NSProcessInfoPowerStateDidChange. *Test:* Turn on Low Power Mode and run the heavy path. *Source:* (verify)
- **MAC-LIFE-6** High thermal state slows the CPU and can throttle capture or inference. *Signal:* ProcessInfo.thermalState .serious. *Test:* Stress the CPU and watch frame rate. *Source:* (verify)
- ★ **MAC-LIFE-7** Cmd-Q, logout, restart and OS update all terminate the app; unsaved work and in-flight uploads must flush quickly. *Signal:* applicationShouldTerminate; SIGTERM. *Test:* Send Cmd-Q and logout during a write. *Source:* (verify)
- **MAC-LIFE-8** If the app delays termination too long, logout or shutdown asks the user or kills the app. *Signal:* terminateLater, system timeout. *Test:* Delay quit by 30 s and log out. *Source:* (verify)
- **MAC-LIFE-9** Sudden termination can end the process without callbacks. *Signal:* NSSupportsSuddenTermination. *Test:* Kill -9 during a write and reopen. *Source:* (verify)
- **MAC-LIFE-10** After a crash, the system offers to reopen windows; restored state may point to deleted data. *Signal:* Saved application state; "Reopen windows". *Test:* Crash the app on purpose, reopen with state. *Source:* (verify)
- **MAC-LIFE-11** Automatic termination can quit idle apps without windows. *Signal:* NSSupportsAutomaticTermination. *Test:* Leave a windowless app idle. *Source:* (verify)
- ★ **MAC-LIFE-12** Launch at login must not steal focus or open windows; a user-opened launch should. *Signal:* Launch reason; NSApp.isActive. *Test:* Log in and compare with a Dock launch. *Source:* (verify)
- **MAC-LIFE-13** Users can open a second copy of the app; two instances fight over the database, mic or ports. *Signal:* LSMultipleInstancesProhibited; lock file. *Test:* Duplicate the app and run both. *Source:* (verify)
- **MAC-LIFE-14** Fast user switching leaves the app running in a background session without screen, mic or camera access. *Signal:* NSWorkspace.sessionDidResignActive. *Test:* Switch users with the feature active. *Source:* (verify)
- ★ **MAC-LIFE-15** Screen lock and screen saver change capture and input; screen capture can return black. *Signal:* com.apple.screenIsLocked distributed notification. *Test:* Lock screen with Ctrl-Cmd-Q while capturing. *Source:* (verify)
- **MAC-LIFE-16** Wall-clock time jumps after wake or network time sync; timers based on Date break. *Signal:* Date vs ProcessInfo.systemUptime. *Test:* Change system time during a timer. *Source:* (verify)
- **MAC-LIFE-17** Clicking the Dock icon of a windowless app should reopen a window. *Signal:* applicationShouldHandleReopen. *Test:* Close all windows, click Dock icon. *Source:* (verify)

## Windows, displays and UI

- ★ **MAC-WIN-1** Status items can be hidden behind the notch or in overflow when the menu bar is full. *Signal:* NSStatusItem.button.window frame off-screen. *Test:* Fill the menu bar on a notched MacBook and check the icon. *Source:* https://engineered.at/articles/mac-menu-bar-chaos
- ★ **MAC-WIN-2** On macOS 26 users can switch each app's menu bar item off in "Allow in the Menu Bar"; the item then disappears. *Signal:* Settings list; item missing. *Test:* Turn the toggle off and check the app still has a way in. *Source:* https://developer.apple.com/forums/thread/794920
- **MAC-WIN-3** On macOS 26 third-party status item windows belong to Control Center, so apps cannot read their own item window. *Signal:* Window owner PID. *Test:* Do not rely on the item's window frame; test with a menu bar manager. *Source:* https://engineered.at/articles/mac-menu-bar-chaos
- ★ **MAC-WIN-4** Windows and panels under the notch or in the safe area are clipped on notched MacBooks. *Signal:* NSScreen.safeAreaInsets, auxiliaryTopLeftArea. *Test:* Place a top-center overlay on a notched Mac or a notch-simulated screen. *Source:* (verify)
- ★ **MAC-WIN-5** Unplugging a display moves or hides windows; saved frames can lie off-screen. *Signal:* NSApplication.didChangeScreenParameters. *Test:* Disconnect an external display, relaunch. *Source:* (verify)
- **MAC-WIN-6** With "Displays have separate Spaces," a panel shows on one display and full-screen apps hide it on others. *Signal:* NSWindow.collectionBehavior. *Test:* Test with two displays and a full-screen app. *Source:* (verify)
- ★ **MAC-WIN-7** Floating panels over full-screen apps need canJoinAllSpaces plus fullScreenAuxiliary and the right level. *Signal:* collectionBehavior, window level. *Test:* Open the app over a full-screen browser. *Source:* (verify)
- **MAC-WIN-8** Mission Control or Expose can hide or reorder panels unless they have stationary or transient behavior. *Signal:* collectionBehavior .stationary. *Test:* Trigger Mission Control with the panel open. *Source:* (verify)
- ★ **MAC-WIN-9** NSApp.activate(ignoringOtherApps:) is deprecated since macOS 14; focus stealing is limited and apps must cooperate. *Signal:* NSApplication.yieldActivation. *Test:* Trigger the window from a background event with another app focused. *Source:* (verify)
- **MAC-WIN-10** A non-activating panel cannot take keyboard input unless it can become key. *Signal:* canBecomeKey, .nonactivatingPanel. *Test:* Type into a text field in the panel. *Source:* (verify)
- **MAC-WIN-11** Popovers with transient behavior close when the app loses focus. *Signal:* NSPopover.behavior. *Test:* Click another app while the popover is open. *Source:* (verify)
- **MAC-WIN-12** The key window and the main window differ; menu commands and shortcuts go to the key window's responder chain. *Signal:* NSApp.keyWindow vs mainWindow. *Test:* Use a shortcut while a panel is key. *Source:* (verify)
- **MAC-WIN-13** Stage Manager groups and moves windows; fixed window positions are unreliable. *Signal:* Window frame changes. *Test:* Enable Stage Manager and open the feature. *Source:* (verify)
- **MAC-WIN-14** Moving between displays with different scale (1x/2x) changes backingScaleFactor; fixed-pixel layers look wrong. *Signal:* viewDidChangeBackingProperties. *Test:* Drag the window between Retina and non-Retina displays. *Source:* (verify)
- **MAC-WIN-15** Switching dark/light changes appearance live; cached colors and images go stale. *Signal:* NSApp.effectiveAppearance KVO. *Test:* Toggle appearance while the window is open. *Source:* (verify)
- ★ **MAC-WIN-16** Liquid Glass changes toolbars, sidebars and controls on macOS 26; legacy sidebar materials and custom chrome look wrong. *Signal:* Visual diff on macOS 26. *Test:* Screenshot each window on 15 and 26. *Source:* https://developer.apple.com/videos/play/wwdc2025/310/
- **MAC-WIN-17** The larger window corner radius on macOS 26 puts much of the corner resize hit area outside the window. *Signal:* Hard to grab corners. *Test:* Try to resize from each corner. *Source:* https://9to5mac.com/2026/01/13/macos-26-windows-are-hard-to-resize-because-they-arent-really-rounded/
- **MAC-WIN-18** Custom NSWindow style masks behaved erratically (unresizable or unresponsive) in macOS 26.3 RC. *Signal:* styleMask changes. *Test:* Test borderless/custom windows on each 26.x point release. *Source:* https://developer.apple.com/forums/thread/814798
- **MAC-WIN-19** NSScrollView under an NSToolbar gets an automatic blur effect on macOS 26 that can clash with custom views. *Signal:* Scroll edge effect. *Test:* Compare scrolling content under the toolbar. *Source:* https://developer.apple.com/forums/thread/837011
- **MAC-WIN-20** Window resizing can be slow under Liquid Glass; Catalyst apps used UIDesignRequiresCompatibility as a workaround. *Signal:* Resize FPS drops. *Test:* Resize a complex window and record frame time. *Source:* https://developer.apple.com/forums/thread/807970
- **MAC-WIN-21** Reduce Transparency changes menu bar and glass surfaces; layering becomes hard to read. *Signal:* NSWorkspace.accessibilityDisplayShouldReduceTransparency. *Test:* Turn it on and review each surface. *Source:* https://discussions.apple.com/thread/256145254
- **MAC-WIN-22** Custom app icons not built for Tahoe appear in a gray container; dark, clear and tinted variants are needed. *Signal:* Icon Composer asset. *Test:* View the app in the Dock in each icon style. *Source:* (verify)
- **MAC-WIN-23** A window saved on a disconnected display opens off-screen. *Signal:* Saved frame outside all screens. *Test:* Clamp frames to NSScreen.visibleFrame. *Source:* (verify)

## Input

- ★ **MAC-INPUT-1** RegisterEventHotKey works without permissions; CGEventTap-based shortcuts need Input Monitoring or Accessibility. *Signal:* Tap creation returns nil. *Test:* Remove Input Monitoring and create the tap. *Source:* (verify)
- ★ **MAC-INPUT-2** Secure Event Input (password fields, Terminal Secure Keyboard Entry) blocks global key taps. *Signal:* IsSecureEventInputEnabled. *Test:* Focus a password field and press the global shortcut. *Source:* (verify)
- ★ **MAC-INPUT-3** A hot key already used by the system or another app fails to register. *Signal:* eventHotKeyExistsErr. *Test:* Bind to Cmd-Space and handle the error. *Source:* (verify)
- **MAC-INPUT-4** Shortcuts defined by key code are wrong on non-US layouts (AZERTY, Dvorak, Cyrillic). *Signal:* NSEvent.keyCode vs characters. *Test:* Switch layout in the menu bar and press the shortcut. *Source:* (verify)
- ★ **MAC-INPUT-5** IME composition (marked text): Return confirms the composition, it should not send the message. *Signal:* NSTextInputClient.hasMarkedText. *Test:* Type Japanese or Chinese with Pinyin and press Return. *Source:* (verify)
- **MAC-INPUT-6** Dead keys (Option-E, then a letter) produce no characters at first press. *Signal:* NSEvent.characters empty. *Test:* Type an accent with US Extended. *Source:* (verify)
- **MAC-INPUT-7** Press-and-hold shows the accent menu and stops key repeat in text fields. *Signal:* ApplePressAndHoldEnabled. *Test:* Hold a vowel key in the field. *Source:* (verify)
- **MAC-INPUT-8** Mouse wheels and trackpads send different scroll events; precise deltas and momentum differ. *Signal:* hasPreciseScrollingDeltas, phase. *Test:* Scroll with a wheel and a trackpad; flip natural scrolling. *Source:* (verify)
- ★ **MAC-INPUT-9** With Full Keyboard Access on, every control must take Tab focus and show a focus ring; custom views often do not. *Signal:* acceptsFirstResponder, focus ring. *Test:* Turn on Full Keyboard Access and tab through the window. *Source:* (verify)
- **MAC-INPUT-10** Modifier-only shortcuts (hold a key) need flagsChanged handling and are missed without a tap when another app is active. *Signal:* flagsChanged. *Test:* Hold the modifier with another app focused. *Source:* (verify)
- **MAC-INPUT-11** A slow event tap callback is disabled by the system and must be re-enabled. *Signal:* kCGEventTapDisabledByUserInput. *Test:* Block the callback and check recovery. *Source:* (verify)
- **MAC-INPUT-12** Users remap Caps Lock or modifier keys in Settings or with tools; shortcuts differ. *Signal:* Modifier mapping. *Test:* Remap Caps Lock to Control and test. *Source:* (verify)
- **MAC-INPUT-13** Web views can take Cmd shortcuts before app menus. *Signal:* WKWebView key handling. *Test:* Press Cmd-W and Cmd-Q in a web view. *Source:* (verify)

## Accessibility and localization

- ★ **MAC-A11Y-1** VoiceOver cannot read custom-drawn views without roles and labels. *Signal:* NSAccessibility role and label empty. *Test:* Cmd-F5 and move through each control. *Source:* (verify)
- **MAC-A11Y-2** Icon-only buttons have no accessible name. *Signal:* accessibilityLabel nil. *Test:* Run Accessibility Inspector audit. *Source:* (verify)
- ★ **MAC-A11Y-3** Animations must respect Reduce Motion. *Signal:* accessibilityDisplayShouldReduceMotion. *Test:* Turn on Reduce Motion and watch transitions. *Source:* (verify)
- **MAC-A11Y-4** Increase Contrast and Differentiate Without Color change borders and status colors. *Signal:* accessibilityDisplayShouldIncreaseContrast. *Test:* Turn each on and review status UI. *Source:* (verify)
- **MAC-A11Y-5** Voice Control needs visible labels that match accessibility names. *Signal:* "Show numbers" missing items. *Test:* Say "show names". *Source:* (verify)
- **MAC-A11Y-6** macOS has no system text-size slider like iOS Dynamic Type for most apps; users use display scaling or Zoom, so fixed small text must scale with the window. *Signal:* Display scale change. *Test:* Test the largest and smallest display scale. *Source:* (verify)
- **MAC-A11Y-7** Right-to-left languages mirror layout; hard-coded left/right breaks. *Signal:* userInterfaceLayoutDirection. *Test:* Launch with -AppleLanguages "(ar)" -NSForceRightToLeftWritingDirection YES. *Source:* (verify)
- ★ **MAC-A11Y-8** Translated strings are much longer (German, Finnish) and clip fixed-width buttons. *Signal:* Truncated text. *Test:* Use the Xcode double-length pseudolanguage. *Source:* (verify)
- **MAC-A11Y-9** String formatting with printf-style specifiers ignores locale; decimals use comma in many regions. *Signal:* Number formatting. *Test:* Run with Region set to Germany or France. *Source:* (verify)
- **MAC-A11Y-10** Date parsing and fixed format strings break with 12/24-hour or non-Gregorian calendars. *Signal:* DateFormatter.dateFormat, Calendar.current. *Test:* Set Region and calendar to Buddhist or Japanese and 12 h. *Source:* (verify)
- ★ **MAC-A11Y-11** Dates stored without time zone shift on travel or DST; time zone changes while the app runs. *Signal:* NSSystemTimeZoneDidChange. *Test:* Change time zone in Settings during a countdown. *Source:* (verify)
- **MAC-A11Y-12** Per-app language in System Settings uses the bundle's localizations; missing ones fall back. *Signal:* Bundle.preferredLocalizations. *Test:* Set app language to a missing one. *Source:* (verify)
- **MAC-A11Y-13** String.count, UTF-16 length and byte length differ for emoji and combining marks; truncation and limits break. *Signal:* Character vs utf16. *Test:* Paste a family emoji and an accent. *Source:* (verify)
- **MAC-A11Y-14** File names sort differently by locale; plain compare gives odd order. *Signal:* localizedStandardCompare. *Test:* Sort "file 2" and "file 10". *Source:* (verify)
- **MAC-A11Y-15** Dynamic content (new message, error) needs an accessibility announcement, or VoiceOver users miss it. *Signal:* NSAccessibility.post(.announcementRequested). *Test:* Trigger a result with VoiceOver on. *Source:* (verify)

## Files and data

- ★ **MAC-FILES-1** iCloud Drive files can be dataless (evicted); reads trigger a network fetch and can block or fail. *Signal:* stat shows size, read stalls. *Test:* Evict a file from Finder, read it from the app with Wi-Fi off. *Source:* https://eclecticlight.co/2023/11/21/icloud-drive-in-sonoma-fileprovider-and-eviction/ ; https://developer.apple.com/videos/play/wwdc2021/10182
- **MAC-FILES-2** Read errors on not-yet-synced iCloud files can get cached, so retries fail. *Signal:* EIO, repeat failures. *Test:* Read before sync completes, retry. *Source:* https://developer.apple.com/forums/thread/795716
- **MAC-FILES-3** If materializing a file fails once, later attempts can keep failing. *Signal:* Provider error. *Test:* Interrupt a download and retry. *Source:* https://developer.apple.com/forums/thread/802063
- **MAC-FILES-4** Code can check iCloud download state before reading. *Signal:* URLResourceKey.ubiquitousItemDownloadingStatusKey. *Test:* Check status on an evicted file. *Source:* (verify)
- ★ **MAC-FILES-5** Default APFS is case-insensitive; names like README and readme collide, and cross-platform paths break. *Signal:* File exists error. *Test:* Create two names that differ in case. *Source:* (verify)
- **MAC-FILES-6** Names with accents can be NFC or NFD; equal-looking names fail comparison. *Signal:* String equality fails. *Test:* Create the same name with both forms. *Source:* (verify)
- **MAC-FILES-7** Extended attributes (quarantine, provenance) are lost or added when copying through zip, scp or cloud. *Signal:* xattr -l. *Test:* Compare xattr before and after copy. *Source:* (verify)
- **MAC-FILES-8** /tmp, /var and /etc are links into /private; path comparison fails without resolving. *Signal:* resolvingSymlinksInPath. *Test:* Compare /tmp/x and /private/tmp/x. *Source:* (verify)
- **MAC-FILES-9** Path limit is 1024 bytes and a name limit is 255 UTF-8 bytes. *Signal:* ENAMETOOLONG. *Test:* Create a long name with emoji. *Source:* (verify)
- ★ **MAC-FILES-10** A full disk makes writes fail; SQLite returns SQLITE_FULL and apps lose data. *Signal:* ENOSPC. *Test:* Mount a tiny disk image and fill it. *Source:* (verify)
- **MAC-FILES-11** Files on external or network volumes vanish when ejected or disconnected. *Signal:* NSWorkspace.didUnmountNotification. *Test:* Eject the volume while reading. *Source:* (verify)
- **MAC-FILES-12** stat or listing on a slow SMB volume blocks the main thread. *Signal:* Spinning beach ball. *Test:* Open a path on a throttled network share. *Source:* (verify)
- **MAC-FILES-13** Security-scoped bookmarks go stale and need re-creation; start and stop access must pair. *Signal:* bookmarkDataIsStale. *Test:* Move the file, relaunch, resolve. *Source:* (verify)
- **MAC-FILES-14** Sandboxed apps see a container as home; NSHomeDirectory differs from the real home. *Signal:* Paths under Library/Containers. *Test:* Print the home path in a sandboxed build. *Source:* (verify)
- ★ **MAC-FILES-15** SQLite databases in iCloud Drive or synced folders can corrupt (WAL and journal files sync separately). *Signal:* "database disk image is malformed". *Test:* Keep data in Application Support, not synced folders. *Source:* (verify)
- **MAC-FILES-16** Several processes on one SQLite file need a busy timeout. *Signal:* SQLITE_BUSY. *Test:* Open the DB from the app and a helper at the same time. *Source:* (verify)
- **MAC-FILES-17** Core Data migration failure after an update blocks launch. *Signal:* NSPersistentStoreCoordinator error 134110. *Test:* Open a store from the previous app version. *Source:* (verify)
- **MAC-FILES-18** The user can delete the database while the app runs. *Signal:* SQLITE_READONLY_DBMOVED. *Test:* Delete the DB file during use. *Source:* (verify)
- ★ **MAC-FILES-19** Keychain calls fail in daemons, XPC and background sessions that cannot show UI. *Signal:* errSecInteractionNotAllowed (-25308). *Test:* Call SecItemCopyMatching from a launchd agent before login. *Source:* https://developer.apple.com/forums/thread/670702 ; https://developer.apple.com/forums/thread/794151
- **MAC-FILES-20** Launch daemons cannot reach the user's login keychain. *Signal:* Keychain not found. *Test:* Run from launchd daemon context. *Source:* https://developer.apple.com/forums/thread/685967
- **MAC-FILES-21** Re-signed or changed binaries lose access to old keychain items (ACL tied to the app). *Signal:* Keychain prompt "always allow" again. *Test:* Store a secret, update with a new signature, read it. *Source:* https://developer.apple.com/forums/thread/705017
- **MAC-FILES-22** The login keychain can be locked after sleep or a password change, so reads prompt or fail. *Signal:* errSecInteractionNotAllowed, errSecAuthFailed. *Test:* Lock the keychain with security lock-keychain. *Source:* https://support.apple.com/en-hk/guide/mac-help/kychn002/mac
- **MAC-FILES-23** The data protection keychain avoids the file-based keychain's ACL prompts; the two behave differently. *Signal:* kSecUseDataProtectionKeychain. *Test:* Compare item sharing between app and helper. *Source:* https://developer.apple.com/forums/thread/746205
- **MAC-FILES-24** UserDefaults values changed by defaults write or another process may not appear until cfprefsd syncs. *Signal:* killall cfprefsd. *Test:* Change a value externally and read. *Source:* (verify)
- **MAC-FILES-25** Documents shared with iCloud or other apps need file coordination. *Signal:* NSFileCoordinator. *Test:* Write while another app has it open. *Source:* (verify)
- **MAC-FILES-26** FSEvents can coalesce or drop events and ask for a rescan. *Signal:* kFSEventStreamEventFlagMustScanSubDirs. *Test:* Create 10k files quickly and compare. *Source:* (verify)
- **MAC-FILES-27** When Desktop and Documents sync to iCloud, those files are File Provider managed and may be dataless. *Signal:* Evicted Desktop files. *Test:* Enable the setting and list Desktop. *Source:* https://eclecticlight.co/2023/10/25/macos-sonoma-has-changed-icloud-drive-radically/

## Networking

- ★ **MAC-NET-1** Local Network privacy is not TCC; it is a network packet filter tied to the main executable UUID. *Signal:* Local network prompt; TN3179. *Test:* Test on a new user account (no reset tool). *Source:* https://eclecticlight.co/2026/10/22/local-network-privacy-is-getting-better/ ; https://developer.apple.com/forums/thread/766270
- **MAC-NET-2** Local Network permission can look ignored after a reboot even though it is on. *Signal:* Connection to LAN fails. *Test:* Reboot, test again; toggle off and on. *Source:* https://developer.apple.com/forums/thread/769037 ; https://developer.apple.com/forums/thread/792459
- **MAC-NET-3** Some apps do not get the local network prompt on Sequoia and Tahoe. *Signal:* No alert. *Test:* Connect to a LAN address in a clean account. *Source:* https://developer.apple.com/forums/thread/814226
- **MAC-NET-4** Unix domain sockets can trigger the local network prompt. *Signal:* Prompt on UDS use. *Test:* Connect to a UDS on Sequoia. *Source:* https://developer.apple.com/forums/thread/784301
- **MAC-NET-5** A daemon cannot show the local network prompt. *Signal:* Daemon blocked silently. *Test:* Test LAN access from a launch daemon. *Source:* https://developer.apple.com/forums/thread/763753
- ★ **MAC-NET-6** NWPathMonitor flips status on wake and VPN change; treating "unsatisfied" as offline cancels good work. *Signal:* NWPath.status. *Test:* Toggle Wi-Fi and VPN while a request runs. *Source:* (verify)
- ★ **MAC-NET-7** VPNs change routes and DNS mid-request; split tunnels hide LAN or internal hosts. *Signal:* Connection reset, host not found. *Test:* Connect and disconnect a VPN during a call. *Source:* (verify)
- **MAC-NET-8** iCloud Private Relay changes the IP and can break geo or allow-lists. *Signal:* Private Relay on. *Test:* Turn it on and call your server. *Source:* (verify)
- **MAC-NET-9** Firewalls (Little Snitch, LuLu) hold first connections for a user prompt; requests time out. *Signal:* Timeouts on first run. *Test:* Install one and block your domain. *Source:* (verify)
- **MAC-NET-10** System proxy and PAC settings are honored by URLSession but not by raw sockets or some libraries. *Signal:* CFNetworkCopySystemProxySettings. *Test:* Set a proxy and test every network path. *Source:* (verify)
- **MAC-NET-11** Captive portals return a login page with HTTP 200 instead of the API reply. *Signal:* Unexpected HTML. *Test:* Join a captive network or mock one. *Source:* (verify)
- **MAC-NET-12** IPv6-only networks with NAT64 reject hard-coded IPv4 addresses. *Signal:* Network unreachable. *Test:* Use Internet Sharing with NAT64. *Source:* (verify)
- **MAC-NET-13** App Transport Security blocks plain HTTP and old TLS unless excepted. *Signal:* NSURLErrorAppTransportSecurityRequiresSecureConnection. *Test:* Call an http URL. *Source:* (verify)
- **MAC-NET-14** Switching Wi-Fi networks resets connections (-1005); retry or wait for connectivity. *Signal:* URLSession waitsForConnectivity. *Test:* Toggle Wi-Fi mid-upload. *Source:* (verify)
- **MAC-NET-15** Corporate TLS inspection needs the company CA in the system keychain; pinned certificates fail. *Signal:* TLS trust error. *Test:* Test behind an inspecting proxy. *Source:* (verify)
- **MAC-NET-16** Sleep silently drops long-lived connections (WebSocket, SSE). *Signal:* Connection dead after wake. *Test:* Sleep for 5 min and send. *Source:* (verify)

## Background work and notifications

- ★ **MAC-BG-1** An XPC connection can be interrupted or invalidated when the service crashes; clients must reconnect. *Signal:* interruptionHandler, invalidationHandler. *Test:* Kill the XPC service and call again. *Source:* (verify)
- **MAC-BG-2** launchd throttles agents that crash or exit fast (about 10 s between restarts). *Signal:* launchctl print. *Test:* Make the agent crash on start. *Source:* (verify)
- **MAC-BG-3** Timers are coalesced; a short interval is not exact without tolerance 0 and an activity. *Signal:* Timer.tolerance. *Test:* Measure jitter while hidden. *Source:* (verify)
- **MAC-BG-4** NSBackgroundActivityScheduler jobs may run late in Low Power Mode or on battery. *Signal:* Scheduled job delayed. *Test:* Run unplugged. *Source:* (verify)
- ★ **MAC-BG-5** UNUserNotificationCenter needs authorization; denied or unrequested notifications disappear silently. *Signal:* getNotificationSettings. *Test:* Deny the permission and trigger an alert. *Source:* (verify)
- **MAC-BG-6** Focus modes can silence notifications; only time-sensitive or critical levels break through. *Signal:* UNNotificationInterruptionLevel. *Test:* Turn on Do Not Disturb and send. *Source:* (verify)
- **MAC-BG-7** Notifications from unsigned or non-bundled processes do not show. *Signal:* No banner. *Test:* Send from a debug binary outside a bundle. *Source:* (verify)
- **MAC-BG-8** Clicking a notification when the app is not running launches it with the response; code must handle cold start. *Signal:* didReceive response. *Test:* Quit and click an old notification. *Source:* (verify)
- **MAC-BG-9** Blocking the main thread freezes the UI; macOS shows the spinning beach ball. *Signal:* Hang report. *Test:* Add a sleep on the main thread and see the hang. *Source:* (verify)
- **MAC-BG-10** Since Ventura the system tells users when apps add background items; unexplained helpers get disabled. *Signal:* Background Items Added alert. *Test:* Install a clean build and watch the alert. *Source:* (verify)
- **MAC-BG-11** Child processes do not quit with the parent unless you watch the parent. *Signal:* Orphan helper. *Test:* Kill the parent with -9. *Source:* (verify)

## Webviews, Electron and Tauri

- ★ **MAC-WEB-1** WKWebView asks for camera or mic access repeatedly unless the app handles media capture permission. *Signal:* WKUIDelegate requestMediaCapturePermissionFor. *Test:* Call getUserMedia twice and relaunch. *Source:* https://bugs.webkit.org/show_bug.cgi?id=233315
- **MAC-WEB-2** Tauri on macOS 14 showed two prompts for getUserMedia (app and webview). *Signal:* Double alert. *Test:* Call getUserMedia in a Tauri build. *Source:* https://github.com/tauri-apps/wry/issues/1195
- **MAC-WEB-3** WKWebView getUserMedia can show no prompt at all if the entitlement or usage key is missing. *Signal:* Silent denial. *Test:* Run getUserMedia with each key removed. *Source:* https://developer.apple.com/forums/thread/734363
- **MAC-WEB-4** WKWebView microphone gets muted when the app goes to background. *Signal:* Track muted. *Test:* Hide the app during capture. *Source:* https://developer.apple.com/forums/thread/689182
- ★ **MAC-WEB-5** The WKWebView content process can die and leave a blank page. *Signal:* webViewWebContentProcessDidTerminate. *Test:* Kill the WebContent process in Activity Monitor. *Source:* (verify)
- **MAC-WEB-6** Opening some sites in WKWebView triggered system permission prompts on macOS 12. *Signal:* Unexpected TCC prompt. *Test:* Load a site that probes media devices. *Source:* https://bugs.webkit.org/show_bug.cgi?id=227036
- **MAC-WEB-7** The web view's Safari engine version depends on the macOS version; newer JS or CSS may be missing on old macOS. *Signal:* Feature detection fails. *Test:* Run the web UI on the oldest macOS. *Source:* (verify)
- **MAC-WEB-8** Without an Edit menu, Cmd-C, Cmd-V and Cmd-A do not work in web views. *Signal:* Missing menu items. *Test:* Press Cmd-V in a custom menu app. *Source:* (verify)
- ★ **MAC-WEB-9** Electron apps that quit on window-all-closed behave wrong on macOS; Mac apps stay alive and reopen on activate. *Signal:* app.on window-all-closed / activate. *Test:* Close the last window and click the Dock icon. *Source:* https://electronjs.org/docs/latest/tutorial/macos-dock
- **MAC-WEB-10** Cmd-Q skips window-all-closed and fires will-quit. *Signal:* will-quit. *Test:* Press Cmd-Q with the tray on. *Source:* https://electronjs.org/docs/latest/api/app
- **MAC-WEB-11** app.dock.hide() can be dropped when it races an activation. *Signal:* Dock icon reappears. *Test:* Hide the dock while dialogs open. *Source:* https://github.com/gitify-app/gitify/issues/3100
- **MAC-WEB-12** Electron crashed on macOS when a dialog showed after window-all-closed; fixed in a patch. *Signal:* Crash. *Test:* Update Electron and test dialogs on close. *Source:* https://releases.electronjs.org/pr/46952
- **MAC-WEB-13** Some Electron versions had system-wide slowdowns on macOS 26. *Signal:* WindowServer CPU. *Test:* Run the exact Electron version on macOS 26. *Source:* (verify)
- **MAC-WEB-14** Electron needs camera and mic entitlements on the main app and helpers, plus usage strings. *Signal:* No prompt. *Test:* Run signed build on a clean account. *Source:* (verify)
- **MAC-WEB-15** Electron auto-update (Squirrel.Mac) needs a signed app in a writable folder. *Signal:* Update error. *Test:* Run from a DMG and update. *Source:* (verify)
- **MAC-WEB-16** Tauri uses the system WebKit, so web features differ by macOS version. *Signal:* Rendering differences. *Test:* Test on oldest and newest macOS. *Source:* (verify)

## OS version differences

- ★ **MAC-OS-1** Sequoia added Local Network privacy for all apps. *Signal:* Local network alert. *Test:* Run LAN code on Sequoia. *Source:* https://developer.apple.com/forums/thread/760964
- **MAC-OS-2** Sequoia removed the Control-click override in Gatekeeper. *Signal:* Dialog. *Test:* Test unnotarized builds. *Source:* (verify)
- **MAC-OS-3** Sonoma moved iCloud Drive to File Provider and dataless files. *Signal:* Evicted files. *Test:* Test iCloud paths. *Source:* https://eclecticlight.co/2023/10/25/macos-sonoma-has-changed-icloud-drive-radically/
- **MAC-OS-4** Sonoma 14 deprecated activate(ignoringOtherApps:) and added cooperative activation. *Signal:* Deprecation warning. *Test:* Build with the macOS 14 SDK. *Source:* (verify)
- **MAC-OS-5** Sonoma added the system content sharing picker for ScreenCaptureKit. *Signal:* SCContentSharingPicker. *Test:* Test picker flow. *Source:* (verify)
- **MAC-OS-6** Ventura added SMAppService and App Management protection. *Signal:* Login item API. *Test:* Test on Ventura. *Source:* (verify)
- **MAC-OS-7** Monterey 12.3 added ScreenCaptureKit; older versions need another capture path. *Signal:* SCStream unavailable. *Test:* Check on 12.0 to 12.2. *Source:* https://developer.apple.com/documentation/screencapturekit/capturing-screen-content-in-macos
- **MAC-OS-8** ScreenCaptureKit system audio needs macOS 13 or later. *Signal:* capturesAudio. *Test:* Check the minimum OS. *Source:* https://developer.apple.com/documentation/screencapturekit/capturing-screen-content-in-macos
- ★ **MAC-OS-9** macOS 26 is the last release for Intel Macs; later releases are Apple Silicon only. *Signal:* Hardware support. *Test:* Keep one Intel test device until you drop it. *Source:* (verify)
- **MAC-OS-10** Liquid Glass arrives with macOS 26; apps built with the new SDK adopt it automatically. *Signal:* Visual changes. *Test:* Rebuild with the 26 SDK and diff screenshots. *Source:* https://developer.apple.com/videos/play/wwdc2025/310/
- **MAC-OS-11** macOS 27 reports of status item changes and Local Network settings changes in 27.2. *Signal:* Settings UI. *Test:* Test betas early. *Source:* https://developer.apple.com/forums/thread/836113 ; https://eclecticlight.co/2026/10/22/local-network-privacy-is-getting-better/
- ★ **MAC-OS-12** Version checks by string fail; use availability checks, as old-SDK binaries see 10.16. *Signal:* #available. *Test:* Never parse osVersion text. *Source:* (verify)
- **MAC-OS-13** Apple Intelligence and on-device model features depend on hardware, region, language and user setting. *Signal:* SystemLanguageModel.availability. *Test:* Test with it off and on unsupported hardware. *Source:* (verify)
- **MAC-OS-14** WebKit updates come with the OS (and Safari updates), so web-view bugs differ by user. *Signal:* Safari version. *Test:* Test on the oldest supported OS. *Source:* (verify)
- **MAC-OS-15** Beta and RC releases regress often; keep a matrix and recheck on each point release. *Signal:* Regression. *Test:* Run smoke tests on each beta. *Source:* (verify)
