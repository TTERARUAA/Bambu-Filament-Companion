# Bambu Filament Companion: filament tracker for Bambu Lab A1

**По-русски:** учёт расхода филамента Bambu Lab A1 с внешней катушки и экспорт остатков катушек в JSON и CSV. [Инструкция на русском](README.ru.md).

**[Download for Windows x64](https://github.com/TTERARUAA/Bambu-Filament-Companion/releases/download/v0.1.0-beta.5/BambuFilamentCompanion-v0.1.0-beta.5-win-x64.zip)** · [Beta 5 release notes](https://github.com/TTERARUAA/Bambu-Filament-Companion/releases/tag/v0.1.0-beta.5) · [SHA-256](https://github.com/TTERARUAA/Bambu-Filament-Companion/releases/download/v0.1.0-beta.5/BambuFilamentCompanion-v0.1.0-beta.5-win-x64.sha256.txt) · [Русский](README.ru.md)

**Who it’s for:** A1 users printing from an external spool who want to track grams used per print without doing the subtraction manually. Requires an existing Bambu Studio sign-in. AMS and other printers are not validated.

An unofficial Windows companion that records filament use from Bambu Lab print jobs and updates spool balances in the Bambu Studio Filament Manager.

> This community project is independent and is not affiliated with or endorsed by Bambu Lab.

![Companion window with synthetic demonstration spools](docs/screenshots/synthetic-preview.png)

The screenshot contains synthetic inventory and was captured in preview mode; it is not connected to a Bambu account.

![Language and theme settings in preview mode](docs/screenshots/language-theme-settings.png)

This settings screenshot is also synthetic and shows the Automatic, Dark, and Light theme choices.

## How to export the Bambu filament inventory

On Windows, open **Settings → Inventory export** and enable JSON or CSV export. Companion writes the last complete spool inventory it has fetched through the signed-in Bambu Studio integration. Export itself does not change spool balances. [See the format and freshness fields](docs/filament-inventory-export.md).

## Available features

- Reads print-job and spool data through the networking component installed with Bambu Studio and its existing signed-in session.
- Keeps a local SQLite operation ledger and binds a job to the selected physical spool when first observed.
- Protects against replay of processed jobs; ambiguous spool mappings remain pending for review.
- Estimates interrupted-job consumption only when sufficient progress/job data exists. Estimates are labeled and may require review.
- Includes a compact desktop interface in Russian, English, Spanish, French, or Simplified Chinese; choose language and theme on first launch and change them later in Settings. Themes are Automatic (follows Windows), Dark, or Light. Includes system-tray controls, spool selection, history, correction workflow, and mouse-wheel scrolling.
- Can export the last complete spool-library snapshot to local JSON and CSV files for other tools. Exports run at startup, on a configurable interval, and after confirmed balance changes; identifiers, printer/account data, and print history are excluded. See [the export format](docs/filament-inventory-export.md).
- Synthetic tests use mocked cloud responses and do not write to a real Bambu account.

## Requirements and supported setup

- Windows 10 or 11, x64.
- Bambu Studio installed and signed in to the account that owns the printer and filament library.
- A Bambu Studio networking component compatible with the bridge. Compatibility is not guaranteed across future Studio versions.
- The tested setup is a Bambu Lab A1 with an external spool (EXT). AMS, other printer models, and other Studio versions need separate validation.

Companion currently reuses the local Bambu Studio integration. Independent Bambu Cloud authorization for third-party applications is **not confirmed**. Physical EXT spool selection remains manual; automatic physical-spool detection is experimental and disabled.

Some standalone authorization/telemetry research modules are present only as clearly marked experimental source and tests; they are not imported by the public application build. See [EXPERIMENTAL.md](EXPERIMENTAL.md).

## Download and installation

Download the ZIP from [Releases](https://github.com/TTERARUAA/Bambu-Filament-Companion/releases), verify the SHA-256 shown on the release page, then follow [INSTALL.md](INSTALL.md). The package does not contain Bambu Studio files, its networking DLL, credentials, or printer data. Source builds are described in [BUILDING.md](BUILDING.md).

Never copy `%LOCALAPPDATA%\\BambuFilamentCompanion`, `BambuNetworkEngine.conf`, databases, logs, printer identifiers, or backups into the source tree or a public issue.

## First run

1. Confirm spool balances in the official Filament Manager.
2. Start Companion, choose a language on first launch, and let it load the inventory and job list.
3. Select the physical EXT spool manually before a print when needed; color/material matching cannot distinguish duplicate spools.
4. Keep automatic accounting disabled until a proposed operation has been reviewed and the first real update has been verified in Bambu Studio/Handy.
5. Review uncertain and interrupted jobs. Do not treat an estimate as a measured value.

Use **Settings** to change the interface language or choose Automatic (follows Windows), Dark, or Light. Preferences are stored locally on this computer.

In **Settings → Inventory export**, automatic export can be enabled or disabled, its interval and folder can be changed, and the snapshot can be refreshed manually. Export reads the inventory Companion has already fetched and performs no cloud writes.

## Data and privacy

The ledger, settings, and logs are stored locally under `%LOCALAPPDATA%\\BambuFilamentCompanion`. Cloud operations affect the user's Filament Manager. The bridge uses the installed Studio networking component; it does not include that proprietary component. Never share credentials, session files, printer identifiers, spool IDs, local databases, cloud responses, or logs containing personal data.

## Testing

Run `python -m unittest discover -s . -p "test_*.py" -v`. The development snapshot contains 163 automated tests with synthetic data and mocked cloud responses. This is not a substitute for end-to-end testing against a separate test account or a real print.

## Known limitations

- Requires Bambu Studio and its existing account session.
- No supported independent login/OAuth flow for Bambu Cloud.
- EXT physical-spool changes made in Bambu Handy are not reliably identifiable from available sources; choose the spool manually.
- Interrupted-job consumption can be estimated only when sufficient data exists. Otherwise the job stays for manual review.
- Cloud balance updates are not an atomic compare-and-swap. Companion reads before and verifies after a write, but the cloud API's concurrency limit remains.
- Only the A1 external-spool setup above has been exercised; AMS and other printers are not claimed as supported.

## Help and contributions

- Report defects using [Issues](https://github.com/TTERARUAA/Bambu-Filament-Companion/issues/new/choose).
- Read [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md), and [README.ru.md](README.ru.md).

## Roadmap (planned)

- Officially supported independent Bambu Cloud authorization, if Bambu provides an allowed integration route.
- Reliable automatic EXT spool identification from confirmed cloud changes.
- More validated interrupted-print data sources.
- Separate validation for additional printers and AMS.

## License and attribution

Licensed under GNU AGPL v3.0 and derived from the AGPL-licensed IATolk/Bambu-Filament-Companion project. See [LICENSE](LICENSE) and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). Bambu Lab and Bambu Studio belong to their respective owners; no Bambu Studio binaries or proprietary assets are redistributed.
