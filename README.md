# Froggo Browser 0.5.2

> [!WARNING]
> **Windows SmartScreen may display a warning.** Froggo Setup and the portable launcher are unsigned, so Windows may show Unknown publisher. Keep SmartScreen enabled. Download only from [official releases](https://github.com/mooshs/Froggo/releases) and compare the file's SHA-256 with its matching checksum before running it.

[Download the Windows x64 installer](https://github.com/mooshs/Froggo/releases/download/v0.5.2/Froggo-Setup-0.5.2-x64.exe) | [Portable ZIP and checksums](https://github.com/mooshs/Froggo/releases/tag/v0.5.2)

![Froggo in Modern Dark with a Work container, local search and customizable shortcuts](docs/froggo-home.png)

## Offline installer for Windows x64

The 0.5.2 setup build includes the launcher, Python, Qt WebEngine and browser source. Run Froggo-Setup-0.5.2-x64.exe and choose whether to add a desktop shortcut. Setup adds a Start menu entry and installs under %LOCALAPPDATA%\Programs\Froggo\0.5.2 for the current user. No separate Python installation or first-run Qt download is needed. Close Froggo before removing it from Windows Settings > Apps. Removal keeps browser profiles, separately downloaded updates and unrelated files. Existing portable copies stay in place. The installer is unsigned.

To build from a trusted local portable ZIP, run python portable/build_setup.py PATH_TO_MAKENSIS PATH_TO_ZIP EXPECTED_SHA256 with NSIS 3.13. The builder downloads and verifies pinned wheels during packaging. Use --test to redirect installation and Start shortcuts under the build folder and omit registry writes.

## Changes in 0.5.2

Froggo retries a confirmed mid-video YouTube playback failure once near the last sampled position even when experimental filtering is off. Ordinary filtering stays unchanged. If the video pauses after recovery, press Play. After another failure, open More tools > YouTube > Playback diagnostics for a manual retry when a safe timestamp is available. Media response counts exclude URLs and query parameters. Interruptions can still occur.

## Changes in 0.5.1

Froggo home is now the default for startup, Home and new tabs. Its search box uses your selected search engine or opens a web address. The bundled logo, icons and layout require no external requests. Choose Customize to change the wallpaper, hide shortcuts, or add the date, statistics and pet frog.

Existing Google home settings switch to Froggo once unless you turned off fast local tabs. Custom URLs, search provider home pages and saved sessions stay intact. To switch back, choose Settings > General > New tab / Home.

## Changes in 0.5.0

With the default Google homepage, **Ctrl+T** and **+** now open Froggo home locally and focus the address bar immediately. Startup and Home still use Google unless a saved session or custom home is configured. To use Google for every new tab, turn off **Fast local new tabs when Home is Google** in Settings > General. Custom URLs and search provider home pages keep their existing behavior.

Right-click **+** or press **Ctrl+Alt+N** to open a container. Choose Work, Gaming, Banking, Shopping, Social or create a name. Right-click a web tab to open a copy of its address in another container. The colored label beside the address identifies your container. Ordinary new tabs use Default.

Each container has a separate Qt profile for cookies, cache and web storage. Tabs with the same container share that data. Private containers live only in the private window. History, bookmarks, browser preferences, download records and the password vault are shared within a normal Froggo profile. Popups, workspace snapshots and restored tabs retain their container. Extensions run on Default tabs only. Compatible extensions can open their local options pages.

Press **Ctrl+K** to search commands.

- **Privacy and performance** controls automatic memory saving, hover previews, banner rejection and tracker sounds. Under memory pressure, eligible background tabs idle for a minute can freeze. Pinned, audible, loading and active tabs are excluded. Previews are optional in-memory snapshots. Recognized HTTPS cookie banners are checked for explicit refusal controls for about ten seconds. This cannot cover every banner.
- **Translate page** asks before sending a public HTTPS address to Google Translate. The address path is shared. Query and fragment are removed. Private or authenticated content may not translate.
- **Passwords** can generate a 24-character password or fill a selected saved login on request. The form must be a visible, same-origin HTTPS POST login in the main document. Froggo does not submit the form.
- **Export preferences and bookmarks** saves a Windows account encrypted DPAPI file with bookmarks and selected preferences. It excludes logins, sessions, extensions and history. There is no cross-device import wizard.
- **Annotate screenshot** adds rectangles, arrows, text and solid covers before saving a PNG. Undo with Ctrl+Z.
- **Home widgets** lets you enable the local date, statistics and a pet frog. Select Froggo home in that dialog to see the widgets. Feed, play with and rename the frog. Food and play levels drop over a day.
- **Startup sound** accepts a local PCM WAV up to ten seconds and 4 MiB. Optional scientist reactions to blocked cross-site pings respect in-page sound preferences and a 30-second cooldown.

## Changes in 0.4.0

Open **More tools > Extensions**, **Tools > Extensions** or type `froggo://extensions`. Choose a local ZIP or folder with manifest.json at its root. Review site access, content script matches and permissions. Installed extensions start disabled. Click **Enable** and reload affected tabs. Pin extensions with an action popup to the address toolbar. Disable or remove extensions from the same window.

Only compatible Manifest V3 extensions work. There is no Chrome Web Store integration, CRX installer, publisher verification or extension update service. Qt API support varies. Private windows exclude extensions. Installation copies up to 5,000 files and 64 MiB per extension. Changed extension files require manual review before re-enabling. Use only code you trust.

Open **More tools > Browser tools** or the classic **Tools** menu for these features.

- Search tab titles and URLs with Ctrl+Shift+A. Task manager shows per-renderer memory and lifecycle state and lets you close tabs. Shared processes may appear more than once.
- Save named workspace snapshots of web addresses. Opening a snapshot adds tabs. Private snapshots last for the window only.
- Split view moves the current tab to the right. Picture in picture floats it above the browser and focuses an eligible video in the main document. It falls back to the whole page for unsupported players. Close the panel to restore the tab. The main address bar controls the main pane.
- Save a full-page PNG. Keep the tab visible and still during capture. Fixed elements can repeat and dynamic content can change. The limit is 32 megapixels or 30,000 pixels per side.
- Manually save, view and delete HTTPS logins with Windows account encryption. No password import or sync.
- Edit colors per theme or assign actions to four right-drag gestures. Drag at least 60 pixels. Gestures are off by default.

The local Froggo home page has a hopping frog that respects reduced motion. Normal scientist reactions include failed loads when page reactions are enabled. Closing a tab retains its separate randomized scream.

An experimental, privacy-focused browser for Windows 10 and 11 x64, built with PySide6 and Qt WebEngine.

## [Download the 0.5.2 Windows build with source and EXE](https://github.com/mooshs/Froggo/releases/tag/v0.5.2)

Choose **Froggo-0.5.2-Windows-x64.zip**, use **Extract All**, then double-click **Froggo.exe**. Keep the Source folder beside it. Python is included. The first launch downloads about 259 MB of Qt packages from PyPI and verifies them against bundled SHA-256 hashes. Keep at least 1 GB free. No administrator access or PyInstaller is required.

Run Source/CreateShortcuts.bat for optional shortcuts. The browser is unsigned and experimental. Avoid sensitive browsing. Back up your profile before upgrading. Close older versions, extract each new Windows release into a fresh folder and recreate shortcuts. Removing the extracted folder leaves the browser profile intact.

## 0.3.3 compact menu

The hamburger menu groups commands into 11 main rows. Nested lists open in the same panel, with scrolling on short windows. Use Left or Backspace to go back and Escape to dismiss. In modern themes, More tools > All menus opens the classic commands. Modern Dark and Modern Light also remove the split gray border behind the tabs.

## 0.3.2 Windows launcher

The Windows ZIP contains the frog-icon launcher, a short guide and the Source folder. The launcher runs the included Python browser and displays first-launch setup progress. Source/portable/Launcher.cs contains the C# launcher code. The EXE requires the adjacent Source folder. The public build omits personal sound recordings. The compiled launcher is not Authenticode-signed. GitHub's automatic source archives do not include the EXE.

The build script uses the Windows .NET Framework 4.x x64 C# compiler. From a checkout on Windows, use the build command below with the official Python embedded ZIP. The Source folder in a downloaded build also contains the build script and inputs except for the original Python archive. Use Source/Start Froggo.bat as an alternative launcher.

## 0.3.1 branch fixes

These fixes are included in 0.3.2.

- Fixed active-site data deletion with PySide6 6.12, including nonstandard ports and internationalized addresses.
- Closed windows release their pages and stop writing session data while another window stays open.
- Portable startup offers recovery when version metadata is unreadable. A rollback checks that the previous installation is present. Automatic checks skip versions already installed.
- Run the regression suite from the source directory using the local virtual environment's Python for `-m unittest discover`, `smoke_privacy.py`, `smoke_power.py`, `smoke_windows.py` and `smoke_downloads.py`. The GUI checks use temporary profiles.

## 0.3.0 security and privacy preview

**Back up your profile before upgrading.** After confirmation, this version migrates settings and session files to Windows account encryption. Earlier releases cannot read them. Avoid switching the same profile between 0.2.x and 0.3.x.

Open **Privacy and security** from the hamburger menu for history retention, clear-on-exit choices, active-site storage controls, Standard and Strict tracking modes, Global Privacy Control, optional Phishing.Database and HaGeZi feeds, download warnings, Defender scanning and update settings. OpenPhish remains in Settings > Security. Enabling Strict mode can break embedded content.

Windows portable builds can opt into signed stable updates on restart. Rollback.bat restores the previous application after a successful side-by-side update. The 0.3.0 preview requires a manual download. Read [SECURITY.md](SECURITY.md) for verification and limitations, and [PRIVACY.md](PRIVACY.md) for storage and network behavior.

## Contributors

Created and maintained by [mooshs](https://github.com/mooshs) with development assistance from **OpenAI Codex (ChatGPT)**. See [contributors](CONTRIBUTORS.md).

## v0.2.10 - Windows distribution

The Windows ZIP includes the official [Python 3.15.2 x64 embedded runtime](https://www.python.org/downloads/release/python-3152/) and its license. A private packages folder keeps Qt separate from system Python. To build from source, download the Windows embeddable package (64-bit) from that release, then run `py -3 portable/build.py python-3.15.2-embed-amd64.zip Froggo-0.4.0-Windows-x64.zip`.

## Source checkout

The following setup steps apply only to a source checkout or GitHub's automatic source archives. Use 64-bit Python 3.11 or newer with the Windows py launcher.

**Public source edition** - Personal game sound recordings are excluded. The audio features accept your own compatible WAV files. See the clip names in scientist_sounds.py and ui_sounds.py. For a clone, run Install.bat from the repository folder and then Launch.bat. Tests use temporary silent fixtures when the optional audio pack is absent.

## Run
1. Extract the full ZIP to a regular directory.
2. Run Install.bat, then Launch.bat. Installation requires internet and Python with the Windows py launcher.
3. Close Froggo and run UpdateEngine.bat regularly to get newer Qt WebEngine versions available on PyPI. Uninstall.bat removes local Python libraries only; the profile remains in the Qt application-local data location (normally %LOCALAPPDATA%\Froggo\Froggo).

## v0.2.9 - Tab strip and playback recovery

- The plus button follows the last horizontal tab. When tabs overflow, it stays beside the scroll buttons.
- Modern Light and Modern Dark combine the navigation icons and address field into one row. The menu bar and classic toolbars return with your previous preferences in the other themes. Use the hamburger menu > All menus for classic menu commands.
- A foreground YouTube watch page with JavaScript enabled can now recover from a confirmed mid-video failure even with experimental filtering off. Two consecutive error probes trigger one retry per tab at the last sampled playback position minus two seconds, using YouTube's timestamp URL. The retry needs at least five seconds of recorded progress in this mode. No timed reload. The existing experimental fallback still bypasses the experimental script on failure. Ordinary blocking settings stay unchanged.
- This is a recovery attempt. The underlying cause of intermittent player failures is unconfirmed. Diagnostics include the last observed failure position and retry mode locally.

## v0.2.8 - Tabs, recovery and customization

Open Tools or the hamburger menu for the new controls.

- **Tabs and address bar** enables vertical tabs and optional idle freezing (0 is off, checked every 30 seconds). Qt must recommend freezing or discarding. Foreground, pinned, audible and loading tabs stay awake. Active downloads suspend automatic freezing. A frozen tab keeps its document in memory and may use less CPU. Select it to wake it. Memory savings are not guaranteed.
- Right-click a tab to pin, unpin, mute or unmute. Pinned tabs move to the front and require unpinning before closing. Mute and pin flags follow saved tabs. Pinning is subject to session restore and its 100-tab cap.
- Address suggestions search local bookmark and history titles and URLs. They are enabled by default and can be turned off. Private windows do not import normal browsing history or bookmarks.
- **Site permissions** lets an HTTPS origin request location, camera, microphone or notifications. All start blocked. Checking a box permits a prompt for that origin in the active tab. No permanent grant is saved. Combined camera and microphone requests require both boxes. Device access also depends on Qt and Windows. Changes apply to future requests.
- With session restore on, normal profiles keep a local rolling session-backup.json and previous-session.json. These contain URLs, groups, pin/mute flags and selection. After an unclean shutdown the browser uses the last valid snapshot. Open previous session adds tabs alongside current ones. Turning session restore off removes both backups. Clearing history alone leaves sessions intact. Private windows skip these files.
- **Customize buttons and shortcuts** allows dragging and hiding buttons within Standard Buttons and Links, and editing single keyboard combinations. The address row stays fixed.
- **Reader mode** (Ctrl+Shift+R) opens a plain-text view of the first article, main element or document body with adjustable text size. JavaScript must be available for extraction. Text is capped at 500,000 characters.
- **Customize Froggo home** offers four built-in gradient wallpapers plus the theme background and up to 12 HTTPS shortcuts. Empty lists show favorites. Check the Home option to replace the default Google homepage or visit froggo://home/ directly.
- View > Themes adds Vista Aero and Windows 7 styles. Both use Qt styling without native glass effects.
- Scientist reactions include interrupted downloads and abnormal page process exits. With session restore on, an unclean shutdown can trigger a reaction at next start. These follow sound settings and cooldown. Canceling a download does not trigger a failure reaction.
- Run the unit suite with `.venv\Scripts\python.exe -m unittest discover`. On Windows also run smoke_power.py, smoke_windows.py and smoke_downloads.py using the project Python. The power test simulates a crash marker with local pages and disposable settings.

## v0.2.7 - Downloads, session restore and favorites

- Downloads keeps the selected transfer when new entries arrive. Pause, resume, cancel and Show folder use the displayed entry. Closing the dialog stops the refresh timer. A previously paused transfer without a live job shows as interrupted.
- Session restore saves up to 100 eligible tabs. When the active eligible tab falls beyond the limit, Froggo saves the first 99 plus that tab and its group.
- Adding a favorite warns when the 10,000 entry list is full. HTML import reports the number actually added and counts capacity skips among the first 10,000 valid links parsed.
- Run `.venv\Scripts\python.exe smoke_downloads.py` to check the Qt download manager with simulated transfers.

## v0.2.6 - YouTube recovery diagnostics

After an automatic retry, open the hamburger menu and choose YouTube playback diagnostics. The last pre-reload snapshot for this tab appears above current playback details. It records a visible player error flag, media error category, readyState and networkState in memory only. The snapshot can refer to an earlier video in the same tab. Closing the tab discards it. A media error category alone cannot establish a codec problem. Current diagnostics include total and dropped frames where available. webGPUApiExposed reports only API presence and does not test adapter or context creation. Automatic retry timing and ad filtering are unchanged.

## v0.2.5 - Private window cleanup

- Closing a private window now stops its status and playback timers, releases its views and off-the-record profile, and removes the window from the opener's list. Canceling a close with active downloads leaves the window running.
- Updated the security feed and release check user agent to the current version.
- Run `.venv\Scripts\python.exe -m unittest discover` for the unit suite. Three JavaScript fixtures now fall back to Qt JS when Node is unavailable. The fallback supplies a catch variable for Qt syntax compatibility.
- Run `.venv\Scripts\python.exe smoke_windows.py` separately on a Windows desktop. This opens temporary private windows on the local home page, reports MediaSource support, switches themes, closes a tab and checks canceled and completed window closure. It does not test live video or audio output.

## v0.2.4 — Compact interface

- Modern Dark and Modern Light now use smaller toolbar margins, button padding, navigation icons (16 px), address fields and tabs. Retro theme styles and toolbar layout are preserved.
- Removed the permanent bottom status bar across all themes. The blocked count and connection/protection status remain available under Hamburger > Protection status and in the protection button tooltip. The blocked request inspector is accessible from the hamburger menu.
- Browser notices appear briefly near the address field; the latest notice is also available in Protection status. Known phishing navigation still shows an explicit warning. Routine page-loading progress no longer occupies space.
- YouTube filter and recovery modules are unchanged. Windows Qt GUI testing remains required.

## v0.2.3 — YouTube playback recovery

- Preserves the existing experimental YouTube filtering and all normal adblocking rules.
- When experimental filtering is enabled, two consecutive visible player errors on the active YouTube watch/shorts/live page trigger one reload with the experimental player script removed. Normal buffering alone does not trigger recovery. The fallback stays active for that tab until manually toggled back or the tab is closed. It may allow video ads.
- Use Hamburger menu > Toggle YouTube compatibility mode (this tab) for a manual retry or to restore experimental filtering. All other tabs and persistent preferences are unchanged.
- Diagnostics now show engine package version, fallback state, Opus support and MediaSource codec capabilities, even if no video element exists.
- Missing H.264/AAC in the installed Qt build cannot be fixed by a Python script or a Windows codec pack. Qt WebEngine supports proprietary codecs only when built with them: https://doc.qt.io/qtforpython-6/overviews/qtwebengine-features.html . No custom engine is bundled, no engine migration, no weakened browser security. Windows and real YouTube playback remain unverified.

## v0.2.2 — Modern themes

Choose **Modern Dark** or **Modern Light** via View → Themes, or Settings → Appearance → Theme. Both use a separate Firefox-inspired flat stylesheet, rounded floating tabs, address and search fields, menus, status bar, custom theme-colored SVG navigation icons, hamburger and plus buttons, and close icons. The seven previous themes remain available and retain their original palettes. Theme choices are saved per profile and inherited by newly opened private windows. Existing toolbar rows, visibility preferences, Google homepage, adblocking and scientist sounds are unchanged. The native Windows title bar and website contents are not themed. No new dependencies; Qt GUI rendering has not been tested here.

## v0.2.1 — Google homepage

Home and new tabs now default to https://www.google.com/. Settings → General → New tab / Home offers Google homepage, Search provider, Custom URL and Froggo home. The selected search engine is unchanged. On first normal-profile launch, the old Froggo home default and saved local home tabs are migrated to Google; other saved website tabs and explicit provider/custom settings remain. Session restoration remains enabled if previously enabled. Choosing Froggo home again is respected on future launches. Google receives ordinary navigation requests; existing adblocking and security settings remain unchanged.

## v0.2.0 — Browser menu, sound controls and YouTube
- Left-side hamburger button in the address toolbar: profile, tabs, history, bookmarks, downloads, zoom, settings, protection, diagnostics and developer tools. The classic menu is retained. A + button at the right end of the tab strip opens a new tab; website favicons are shown on tabs.
- Tools → Internet Options → Sounds: uncheck “React to webpage clicks, typing, scrolling and navigation” to suppress in-page reactions (including page loads) while retaining browser controls and tab-close screams. Also available in View → Themes → Scientist sounds. Applies to normal and extreme modes and is inherited by new private windows. The existing cooldown and volume settings still apply.
- 49 additional short PCM clips from the supplied scientist.zip; 82 total, including 25 distinct tab-close screams. Manual soundboard includes all clips. Browser action pools expanded. No additional dependencies.
- Targeted YouTube advertising endpoint filters and sponsored-element selectors; scoped exceptions for video media and player requests reduce potential false positives. Video ads use shared infrastructure; exceptions may let ads through too. These rules do not guarantee ad-free playback.
- Optional Tools → Adblocking filters → Experimental YouTube video-ad filtering (also in settings, OFF by default): a local, YouTube-only main-world script removes known ad-specific player JSON fields and clicks an available skip button. No forced seeks or blanket video CDN blocks. Respects site exceptions. Can break playback or stop working after YouTube updates; disable it and reload if necessary. Not full uBlock Origin/scriptlet support.
- Hamburger → YouTube playback diagnostics displays local media state, error and codec support. If playback fails, disable experimental filtering, reload, and if necessary temporarily disable blocking on YouTube to isolate the issue. UpdateEngine.bat updates Qt dependencies. No GPU flags, certificate validation, sandbox or other security controls were weakened. Qt codec support depends on the engine build. Actual cause of the reported player error is unconfirmed.
- 75 automated tests passed in this environment, including mocked Node tests for the optional JavaScript, rule scope, media exceptions, sound event filtering and WAV validation. No live Qt/Windows GUI, sound or YouTube test was possible. Existing profile settings retained. Close the old version before running the new one.

References: https://doc.qt.io/qtforpython-6/overviews/qtwebengine-features.html ; https://github.com/easylist/easylist/wiki/Youtube-Issues ; https://support.google.com/youtube/answer/14129599

## Search engine (new in 0.1.1)
Tools > Options > Search Engine lets you choose DuckDuckGo, Google, Bing, Brave Search, Startpage, Yahoo or Custom. A custom HTTPS URL must contain exactly one `{query}` placeholder in its path or query string, e.g. `https://example.com/search?q={query}`. Both the address-bar search and separate search box use the chosen provider. Home and newly opened tabs use Google by default in v0.2.1; choose Search provider in General to use the selected provider homepage (origin for custom providers). Existing tabs are not changed. Normal settings persist in the existing profile; new private windows inherit the selected provider, but private changes are temporary. Search terms are shared with the chosen provider, whose privacy practices may differ. No new dependencies.


## v0.1.9 — Browser usability and customization

Launch with `Install.bat` (fresh extraction), then `Launch.bat`. Run `CreateShortcuts.bat` to update desktop and Start menu shortcuts to this copy. No new packages, admin permissions, or PyInstaller build required. Default-profile settings and Chromium storage retain their existing AppLocalDataLocation paths. Close previous Froggo versions before opening the same profile. Back up that folder before updating.

- **Internet Options**: Tools → Internet Options, Ctrl+comma, or type `froggo://settings` in the address bar. Native tabbed settings for General, Security, Adblocking, Appearance, Sounds and Search; website scripts cannot invoke these native settings. Press OK to save checkbox/field changes. Manager/import/subscription buttons act immediately. Default new tab is now the local, theme-aware Froggo favorites page; choose the search provider or a custom HTTPS URL under General.
- **History**: Tools → Browsing history / Ctrl+H. Normal windows save up to 2,000 successful page loads locally, including URLs, titles and times. Search, reopen or clear records. Turning history off prevents future entries but does not erase previous ones. Private windows do not persist history.
- **Downloads**: Tools → Downloads / Ctrl+J. Track bytes, status, pause/resume/cancel active jobs, reveal containing folder and remove finished records. Downloads always ask for a location and never execute automatically. Previous-session jobs are not resumed; normal windows keep up to 200 recent records (plus active jobs), including local paths. Private window records are in memory only, but downloaded files remain on disk.
- **Sessions**: restore up to 100 normal tabs and their group names at startup, enabled by default. Disable under General to erase the saved session. Saved URLs may contain private information; they are not encrypted. Restoration does not preserve forms, scrolling, back/forward history or unsaved page content. Recently closed tabs are in-memory only (up to 30); Ctrl+Shift+T or File → Recently closed tabs.
- **Tab groups**: right-click a tab → Assign tab group. Named prefixes appear on tabs; View → Tab groups lets you switch, change and arrange tabs by group. No collapsible group containers yet.
- **Profiles**: File → User profiles. Select or type a name (letters, digits, hyphens, underscores, max 32 characters). Each profile runs as a separate process with distinct settings, history, bookmarks, filters, storage and cache. A per-profile lock prevents two v0.1.9 instances sharing the same data directory. Old versions do not honor this lock. Private browsing uses an off-the-record Qt profile. Profiles are not OS user accounts or a security boundary against other local programs.
- **Favorites**: Favorites → Manage / import favorites. Import Netscape HTML bookmark exports from Firefox/Chrome/other browsers, retaining nested folder paths. Move or remove entries; only HTTP(S) links are imported. No sync or password import.
- **Themes**: Windows XP (blue gradient chrome) and Portal (blue/orange chrome) join the original five. These are inspired palettes, not full game artwork or changes to webpages. Appearance settings show/hide optional toolbars and individual buttons. Address bar remains visible.
- **Sound packs**: Tools → Internet Options → Sounds → Import pack. Choose a folder containing `click.wav`, `menu.wav`, `tab.wav`, `select.wav` and/or `scientist/<clip>.wav` (existing clip names in `scientist_sounds.py`). 8/16-bit mono/stereo uncompressed PCM, 8–48 kHz, up to 10 seconds and 4 MiB per file. Only named WAV files are copied; missing files fall back to built-ins. Enable the checkbox after importing. Reimporting replaces matching names. No Portal audio included. Scientist frequency (0–100%) controls chance of normal reactions, subject to existing cooldowns; tab-close screams bypass frequency. Volume (0–100%) scales scientist WAV samples locally; zero mutes all scientist sounds. Normal UI sounds retain their original volume.
- **Upstream update checker**: enabled by default, checks PyPI over HTTPS at startup and approximately hourly; reports newer stable PySide6 releases in Security and in status bar. Close Froggo and run `UpdateEngine.bat` to install. No silent installs. This is a package-version check, not a CVE assessment or a guarantee that the installed Chromium security patch level is current. Review Qt advisories separately: https://www.qt.io/blog/tag/security .
- **Known phishing URL protection**: independent of adblocking. Import a plain text list of HTTP(S) phishing URLs (one per line) in Security. Optional OpenPhish Community Feed, disabled until you accept its terms (https://openphish.com/terms.html), refreshes at most every 12 hours automatically when enabled, or on manual check. Cached entries are matched locally on navigation and frame requests; no visited URLs are sent to the feed provider. Feed coverage is limited; exact path/query matching can miss variants and newly registered phishing sites. There is no Google Safe Browsing, reputation lookup or download malware scanning. Empty lists mean no effective phishing coverage; import or enable a feed first. Feed download failures retain the last cache; disable the feed to stop using it. Known matches are refused, with status message for main navigation. Do not use this experimental browser for sensitive accounts without independent verification.

### Validation

68 Python unit tests passed on Linux, including existing adblocking and sound tests, new bookmark parsing/escaping, profile path and session validation, sound pack import and PCM scaling, mock release/feed retrieval, and known phishing matching. Syntax and archive verification passed. Qt/PySide6 was unavailable in the test environment; no Windows UI, live Qt navigation, live feeds, downloads or audio playback were tested. See `test_browser_data.py` for new tests. The package is source, not a signed executable.

## Adblocking overhaul (0.1.8)

The existing 33 starter domains remain active immediately. The new indexed ABP-style network filter engine adds URL patterns, domain anchors, separator characters, up to two wildcards, resource types, first/third-party matching (using a bundled Public Suffix List snapshot), source-domain constraints, ordinary exceptions, and important block rules. It blocks subresources, not top-level navigation. This is a custom Python implementation, not Brave's engine or full ABP/uBlock compatibility.

### First launch / retest
1. Open Froggo and go to Tools > Adblocking filters > Filter status.
2. Wait for the initial automatic HTTPS downloads, or choose Update filters now. The selected subscriptions should report cached and the network rule count should be substantially larger than 33. If they fail, the dialog will show the failure. A fresh installation uses only starter/custom rules until at least one list downloads successfully.
3. Reload the test page and retest. Updates affect new network requests immediately; reload previously loaded pages for cosmetic and network changes.

All three built-in subscriptions are selected by default: EasyList, EasyPrivacy, AdGuard DNS. You can turn lists off individually. The updater checks at startup and hourly, fetching lists that are at least 24 hours old. Manual updates force a refresh. TLS certificates are validated, insecure redirects rejected, downloads bounded to 16 MiB/list, and files replaced atomically; failed updates retain existing caches. Downloads go directly to the listed publishers and disclose your IP and a Froggo updater user-agent, not your browsing history. Private windows use cached lists and inherit protection preferences from the normal window; they do not start subscription downloads. Disable automatic list updates if desired.

Cosmetic filtering applies plain CSS selectors on successful main-frame page loads, in an isolated JavaScript world, including domain scopes and matching #@# exceptions. It is not scriptlet execution, procedural filtering, or full iframe filtering. Sites can suppress the injected styles through CSP or page behavior. Disabled JavaScript also disables cosmetic filtering. Unsupported syntax is skipped and counted, including regex rules, redirect/removeparam rules, special document-level exceptions, extended selectors and scriptlets. The partial parser may therefore overblock some sites; disable blocking for the site or deselect a list if a site breaks. Do not expect reliable video ad blocking or a guaranteed benchmark score.

Tools > Adblocking filters contains subscription selection, automatic update toggle, manual update, cosmetic toggle, filter status, and a recent blocked request inspector (250 entries, memory only; logs destination host/type/matched filter, not full request URL). Existing custom rules and local list imports work with supported syntax. No custom remote subscription URLs, element picker, or scriptlets in this release. Browser engine updates remain manual.

List sources: https://easylist.to/ (EasyList / EasyPrivacy); https://github.com/AdguardTeam/AdGuardSDNSFilter (AdGuard DNS). Lists are fetched at runtime, not bundled. Public Suffix List snapshot extracted from the build environment's IO::Socket::SSL distribution; https://publicsuffix.org/list/ (MPL-2.0, bundled license PSL-LICENSE.txt). Snapshot freshness is not verified; update from the official source in a future release.

### Tests
53 automated tests passed (including 15 new filter/subscription tests); Python syntax checked. Network downloads could not be tested here because DNS/network access is unavailable, and Qt WebEngine is not installed in this environment. Windows runtime, actual subscription compatibility, live cosmetic filtering, and the adblock.turtlecute.org score remain unverified. No new pip dependencies.

## Security limitations
HTTPS-only mode upgrades main-frame HTTP navigation without automatic HTTP fallback. This does not independently enforce HTTPS for every subresource. Certificate errors are rejected; website permissions default to blocked, with optional per-origin prompts for four categories; script-initiated popups and insecure mixed content are disabled through Qt settings; downloads ask for a location and never auto-open. Private windows use off-the-record profiles, not anonymous browsing. No built-in phishing reputation service, malware scanning, fingerprinting resistance, full browser extension support, or independent security audit. The HTTPS status indicates the URL scheme, not a security assessment. Do not use for sensitive browsing until tested and audited. Do not run with sandbox-disabled options or as administrator. Updates are manual; this is not a security-equivalent replacement for Chrome or Firefox.

## Tests
`python -m unittest -v test_blocking test_search_engines` runs pure Python filtering tests. `python -m py_compile froggo.py blocking.py` verifies syntax. Native GUI, Chromium interception and Windows behavior have not been tested in the development environment.

## References
- Qt WebEngine overview: https://doc.qt.io/qtforpython-6/overviews/qtwebengine-overview.html
- Qt security considerations: https://doc.qt.io/qtforpython-6/overviews/qtwebengine-security.html
- Filter syntax background: https://help.adblockplus.org/adblock-plus-help-center/how-to-write-filters


## v0.1.2 UI refresh

- Reworked the browser chrome to look much closer to classic Internet Explorer.
- Added a separate classic menu bar, standard button row, address row, and links row.
- Switched the main color palette to a gray Windows-classic look.
- Kept the Chromium engine and existing adblocking features.

Known limitation: this is IE-inspired rather than a pixel-perfect clone. Qt widgets and modern Chromium content still make some parts look newer than real IE.

## v0.1.3 themes
View > Themes: Classic IE, Half-Life (olive/charcoal and orange), Black Mesa (industrial charcoal and amber), Midnight, and Windows 98. Changes apply immediately to browser chrome, not web pages or the native OS title bar. Normal window preferences persist; private windows inherit them and changes there are temporary. Optional UI sounds are off by default; enable them under View > Themes. Automatic sounds play only in Half-Life and Black Mesa themes, for browser controls (not page loads or website events). Preview sound plays a sample on demand. Four short WAV clips from the supplied archive are bundled; see sounds/README.txt. Windows playback uses the standard library winsound; no new dependencies. No auto-downloads or sound from remote sources.

Run `python -m unittest test_blocking test_search_engines test_themes` for all automated tests. GUI appearance and real Windows sound playback remain untested.


## v0.1.4 scientist sounds
View > Themes > Scientist sounds contains a separate enable switch, random playback, soundboard and Stop sound. Automatic reactions are off by default and work only in Half-Life and Black Mesa. They respond to startup, submitted navigation, closing tabs, and user changes to blocking. Automatic reactions have an eight-second cooldown and do not play screams. The manual soundboard and random playback include screams, which may be loud. Ordinary UI sounds do not interrupt scientist speech. Private windows inherit the preference and share the local sound player; changes to private settings are temporary. No website or remote audio triggers are added. 33 selected original WAV files are copied from the supplied archive; the names are used as soundboard labels, not verified transcriptions. No additional Python dependencies.

Run `python -m unittest discover -v` for all automated tests. Windows playback and GUI remain untested. Sound assets are from the user-supplied Half-Life archive; rights remain with their respective owners.


## v0.1.5 extreme scientist mode
View > Themes > Scientist sounds > Extreme scientist mode. This is independent of normal reactions and works in every theme, on every search provider. Normal reactions now use accepted main-frame navigation requests (including links, search submissions, reload and history navigation) and a two-second minimum cooldown. Extreme mode reacts to local clicks, key presses and scrolling, tab creation/switching, page load completion/failure and downloads; it uses a 350 ms minimum interval and waits for the current clip to finish. Includes occasional loud screams. Input is not consumed, logged or sent anywhere. Rapid actions while a clip is playing are skipped, not queued. Normal and extreme preferences persist; private windows inherit both. Turn extreme off to stop the current sound; normal reactions continue if enabled. Existing UI sounds, adblocking and security settings are unchanged. No Chromium warnings are suppressed or GPU/security flags changed. Windows audio and Qt event delivery remain untested; the WebGPU and video encoding warnings require separate GPU/engine diagnosis if features actually fail.


## v0.1.6 Windows icon fix

Froggo now sets an explicit Windows AppUserModelID before creating the Qt application, and sets the original frog artwork as a multi-resolution ICO on both QApplication and the browser windows. This is intended to stop Windows grouping the browser under Python.

After installing, optionally run `CreateShortcuts.bat` to create or update Froggo.lnk on your desktop and Start menu. The shortcuts use the same AppUserModelID, frog.ico, and the local pythonw.exe interpreter (no console). They are per-user and require no administrator privileges. Unpin any old taskbar shortcut and launch from the new shortcut before pinning again. If moving the source directory, recreate the shortcuts; remove them manually if no longer wanted. Launch.bat still works for console diagnostics. No new dependencies, executable packaging, or changes to browser settings.

The icon structure and Python code are tested locally; Windows taskbar grouping, shortcut creation and pinning require testing on Windows.

Reference: https://learn.microsoft.com/en-us/windows/win32/shell/appids

## v0.1.7 Tab-close screams

Closing any tab (including Ctrl+W or closing the last tab) plays a random scientist scream (`scream01`, `scream06`, `scream14`) when normal or extreme scientist reactions are enabled. Tab-close screams bypass the cooldown and interrupt current audio; rapid closes restart playback with another scream. If both scientist modes are disabled, closing tabs remains silent. Windows playback has not been tested in this environment.
