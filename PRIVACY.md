# Froggo privacy policy

Applies to the 0.3.x Windows releases and 0.4.0 through 0.5.0 development builds. Froggo is an experimental browser maintained by [mooshs](https://github.com/mooshs). It has no Froggo-operated telemetry, account sync or remote history service. It is not an anonymity tool.

## New in 0.5.0

Container web data is stored in separate Qt profiles under containers in the current profile directory. Container names are not an access control. Browser preferences, browsing history, bookmarks, downloads and manually saved logins are shared in a normal profile. Private containers use off-the-record profiles. Clear site data acts on the selected container. Closing tabs does not delete persistent container data.

Translation shares a page address, including its path, with Google only after confirmation. Never send confidential addresses. Optional previews hold page images in memory. Optional banner rejection clicks known refusal controls on supported sites. Requested login filling exposes the selected credentials to scripts on that page. Encrypted exports use Windows account protection. A selected startup WAV is copied to the profile. Pet state is saved in browser preferences.

## New in 0.4.0

Optional extensions can read or change sites, store data and make network requests. Review each manifest and trust the source before enabling. Qt stores installed files and extension data under the normal browser profile. Private windows do not load these extensions.

Named workspace addresses and extension preferences are stored in encrypted settings. Manually saved passwords are stored separately in passwords.dpapi. Windows account encryption does not protect against other software running as you. Anyone using the unlocked browser can reveal saved passwords. Clearing history does not delete workspaces or saved logins. Delete them using their respective tools. Screenshots are unencrypted PNG files at the location you choose, even in private windows.

## Local records

Normal profiles use the Windows local application data folder for Froggo. Named profiles use subdirectories. Settings, bookmark URLs, download paths, site rules, saved history and session snapshots are encrypted using Windows [DPAPI](https://learn.microsoft.com/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) under your Windows login. This does not isolate you from programs running under the same account. If the Windows account or its keys are lost, encrypted records may be unrecoverable.

On upgrade Froggo asks before converting legacy profile files. It checks the encrypted copies before removing the originals. Removal does not securely erase disk blocks, previous backups or unrelated temporary files. Keep an independent backup protected. Older versions cannot read the encrypted records. Do not open the migrated profile in older versions. Separate plaintext and encrypted records with conflicting contents prevent startup until you resolve the conflict.

Chromium manages cookies, visited links, cache, site storage, permissions and related engine data separately. Froggo does not extend DPAPI protection to these directories. Downloaded files, imported sound packs, custom phishing lists, downloaded filters and the installation folder are separate. The optional custom phishing list retains matching URLs in plain text. Windows or third-party software may maintain additional logs.

History is enabled by default, limited to 2,000 entries. Download history normally keeps 200 records. Restored sessions can contain up to 100 addresses, group names and tab flags. The previous session and current crash recovery copy are distinct from history. Recently closed tabs, the blocked request inspector and playback diagnostics are held in memory. Autocomplete searches local bookmarks and history. A normal tab may save a full visited URL including query parameters.

Private browsing uses a Qt off-the-record profile and skips normal profile records. It can read cached lists and inherited preferences. Downloads you save remain on disk. Neither private mode nor clearing history hides activity from sites, your network, your employer or other software on the device.

## Network connections

- Websites and embedded providers receive normal web requests, including IP address, browser information and applicable cookies. The default Google homepage connects to Google. Search queries go to your chosen search provider.
- With automatic lists enabled, EasyList, EasyPrivacy and AdGuard DNS filters are downloaded from the providers configured in subscriptions.py. Filtering runs locally.
- Automatic version checks query PyPI for PySide6 and the GitHub API for mooshs/Froggo stable releases. These are enabled by default in normal windows. Windows first-run setup downloads pinned Qt wheels from files.pythonhosted.org. Optional update staging uses GitHub release assets and its download infrastructure.
- Optional threat feeds fetch whole lists from [OpenPhish](https://openphish.com/terms.html), [Phishing.Database](https://github.com/Phishing-Database/Phishing.Database) via GitHub and [HaGeZi](https://github.com/hagezi/dns-blocklists) via jsDelivr. These services receive connection metadata. Froggo does not submit the URL you are visiting for reputation checks. Review providers' terms before enabling.
- Microsoft Defender scans are off by default. When enabled, Froggo passes completed local file paths to Windows Defender. Windows security policies, including cloud protection, sample submission and quarantine, may apply.
- GPC sends Sec-GPC: 1 and sets the page preference on newly loaded documents. A site may ignore it. No opt-out result is guaranteed.

## Controls and deletion

Open the hamburger menu > Privacy and security. History expiry is optional and runs on startup, periodically and when applied. You can separately request clearing history, download records, session snapshots, cookies and HTTP cache on normal window close. Exit cleanup cannot run after a crash. Cookie and cache operations are asynchronous and may not finish on shutdown. Clearing records does not delete downloaded files.

The active-site control requests deletion of known matching cookies, including shared parent cookies, and clears localStorage and sessionStorage for the open origin when available. IndexedDB, service workers and other site data may remain. Strict mode restricts third-party storage and blocks cross-site ping requests. It may interfere with sign-in or embedded content. Standard mode retains the configured ad filter lists.

To remove all profile data, close Froggo and remove only the intended Froggo profile folder after backing up anything you want to keep. Removing the application alone leaves profile data. For privacy questions use the project issue tracker without posting personal data. See SECURITY.md for sensitive reports.
