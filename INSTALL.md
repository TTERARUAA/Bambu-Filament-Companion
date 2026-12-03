# Installation (English)

1. Install Bambu Studio from Bambu Lab and sign in. Confirm the Filament Manager inventory is correct.
2. Download and unpack the release ZIP.
3. Run `Install-Companion.cmd` from the extracted folder. It uses the current Windows PowerShell policy as-is and does not request elevation or change security settings.
4. Launch Companion from its desktop shortcut. It starts at the next Windows sign-in and can minimize to the tray.
5. Keep real cloud writes disabled until the first proposed operation has been reviewed and verified.

On first launch, choose the interface language and theme. Later, open **Settings** to choose Automatic (follows Windows), Dark, or Light. Changes apply immediately and are saved locally.

By default, Companion exports the cached spool inventory to `%LOCALAPPDATA%\BambuFilamentCompanion\exports\filament_inventory.json` and `filament_inventory.csv`. Use **Settings → Inventory export** to choose another folder, change the interval, turn automation off, or refresh now. The export uses a successfully fetched inventory snapshot and makes no cloud balance writes. If sync fails, the last valid files are retained and marked stale. See [the format guide](docs/filament-inventory-export.md).

The installer preserves `%LOCALAPPDATA%\BambuFilamentCompanion\data`, SQLite, settings, and logs. Run `Uninstall-Companion.cmd` to remove startup and program files; it intentionally preserves that data folder. Bambu Studio remains required for cloud access. If Windows policy blocks the script, do not disable or bypass that policy; ask the device administrator for an approved installation route.

If Windows denies scheduled-task registration, the installer uses a per-user Startup shortcut that launches Companion hidden in the background. Uninstall removes either autostart entry.
