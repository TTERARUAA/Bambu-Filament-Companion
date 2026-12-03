# Changelog

## v0.1.0-beta.5 — local filament inventory export

- Added privacy-filtered JSON and CSV inventory exports from the last complete Companion spool snapshot.
- Added automatic startup/interval export, refresh after confirmed balance changes, manual refresh, folder selection/opening, and freshness status.
- Export refresh is read-only and cannot trigger a pending automatic balance write.
- Each output file is replaced atomically; a failed or incomplete sync keeps the previous snapshot and marks it stale.
- Added sensitive-note redaction and excluded cloud spool IDs, printer/account identifiers, and print history.
- Rejects truncated or contradictory spool snapshots so a partial cloud response cannot replace the last trusted inventory.
- Keeps the Settings export controls visible in a standard window and applies the Windows dark-caption attribute before its legacy fallback.
- Installer falls back to a per-user Startup shortcut if Windows denies scheduled-task registration, and uninstall removes that fallback.
- Added export documentation in English and Russian.

## v0.1.0-beta.4 — interface polish

- Removed the secondary “Unofficial companion” caption from the application header.
- Restyled the language selector so its border and focus state match the selected dark or light theme.
- Added a localized version label to the bottom-left of the sidebar, sourced from `version.py` for future release updates.

## v0.1.0-beta.3 — spool-list startup fix

- Fixed a startup crash when rendering cached spool colors after first-run setup.
- Added regression coverage for valid, missing, malformed, and alpha-suffixed spool colors.

## v0.1.0-beta.2 — language and appearance settings

- Added a first-run language chooser and a separate Settings page.
- Redesigned first-run setup as one compact window with language and theme selection.
- Added Russian, English, Spanish, French, and Simplified Chinese interface options, with saved preferences.
- Added Automatic (follows Windows), Dark, and Light themes, with live switching and saved preferences.
- Localized the main navigation, spool/job screens, status labels, tray menu, and common confirmations.
- Added regression tests for locale selection, translated controls, and preservation of cloud-supplied spool names.

## v0.1.0-beta.1 — first public beta

- Initial Windows beta with the Companion UI, spool/job review, SQLite ledger, correction flow, and duplicate-operation protections.
- Uses the networking component installed with Bambu Studio and its current user session.
- Manual choice is required when the physical EXT spool is ambiguous or cloud mapping is stale.
- Independent Bambu Cloud login and reliable automatic EXT selection are not included.
- Interrupted-job use may be estimated or require manual reconciliation.
- Synthetic tests only; broad printer and AMS compatibility is not claimed.
