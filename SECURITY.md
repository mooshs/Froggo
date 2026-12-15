# Froggo security policy

## Scope

The 0.3.x releases and 0.4.0 through 0.5.0 development builds are experimental Windows x64 builds. No version has received an independent security audit. Do not rely on it for sensitive activity. The maintainer reviews issues against current development code. There is no guaranteed patch timetable or backport schedule.

## Reporting vulnerabilities

Use the [GitHub security advisories page](https://github.com/mooshs/Froggo/security/advisories) and select **Report a vulnerability** when available. If private reporting is unavailable, open an issue asking the maintainer for a private contact channel without including vulnerability details. Never post secrets, live attack links, private URLs, profile data or weaponized examples publicly.

In a private report include the Froggo version, build type, Windows and Qt versions, expected and observed behavior, impact and safe minimal reproduction steps with synthetic data. Please allow time for investigation and a coordinated fix. Do not test against other people or their data.

## Trust and limitations

- Use official downloads from [mooshs/Froggo](https://github.com/mooshs/Froggo/releases). Do not run as administrator. Keep Windows and Qt updated. The Windows package uses an embedded Python runtime. No PyInstaller or Windows Authenticode signature is included.
- Portable automatic installation is opt-in. It only considers newer stable GitHub releases. GitHub version metadata alone is insufficient to install. The updater requires a signed Froggo-update.json manifest with matching product, version, size and SHA-256. Windows CNG verifies an RSA-3072 PKCS#1 SHA-256 signature using the bundled public key. The package hash is checked when staged and again before extraction. This does not defend against tampering with the installed verifier, compromise of the initial download or loss of the signing account.
- Restart using Froggo.exe, Source/Start Froggo.bat or a shortcut created by this version. Updates install side by side in .froggo-updates and switch only after successful bootstrap. Close all profiles before switching. Source/Rollback.bat switches to the previous installed version. It does not undo profile migration or revert personal data. Turn automatic installation off if staying on an older release. Older engines may contain known vulnerabilities.
- First-run setup uses pinned hashes for Qt wheels from PyPI. A PyPI notification can precede an updated Froggo Windows bundle. Version comparisons cannot certify Chromium patch coverage. The original portable launcher and embedded bootstrap runtime remain in use across side-by-side upgrades. Periodically replace the complete distribution from a fresh verified release. Source checkouts require manual updates.
- Certificate errors are rejected. Leave Chromium sandboxing enabled. HTTPS-only mode covers main-frame navigation and does not guarantee every resource is safe. Known threat lists, heuristic warnings and download extension checks can miss malicious content or flag benign sites. The warnings do not replace Google Safe Browsing. Defender requests occur after a file is saved. A scan request does not guarantee completion or safety. No independent malware engine or general extension store is included.
- See [PRIVACY.md](PRIVACY.md) for data handling, Windows account boundaries and deletion limits.
