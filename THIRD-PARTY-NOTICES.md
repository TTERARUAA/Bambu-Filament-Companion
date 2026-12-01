# Third-party notices

## Project source

This project is derived from [IATolk/Bambu-Filament-Companion](https://github.com/IATolk/Bambu-Filament-Companion), licensed under GNU AGPL v3.0. The project's `LICENSE` file contains the full license text.

## Bundled Python packages

The source bundle includes these unmodified third-party packages under `vendor/`:

- Pillow 11.3.0 — MIT-CMU License. Text: `docs/licenses/PILLOW-MIT-CMU.txt`.
- pystray 0.19.5 — GNU Lesser General Public License v3. Text: `docs/licenses/PYSTRAY-LGPL-3.txt` and accompanying notices.
- six 1.17.0 — MIT License. Text: `docs/licenses/SIX-MIT.txt`.

The portable Windows build also contains the Python 3.12.10 runtime, Tcl/Tk, and the PyInstaller bootloader. Their license texts are included in `docs/licenses/`:

- Python — PSF license and notices: `docs/licenses/PYTHON-PSF.txt`.
- Tcl/Tk — license terms: `docs/licenses/TCL-TK-license.terms`.
- PyInstaller bootloader — GPLv2-or-later with the PyInstaller bootloader exception: `docs/licenses/PYINSTALLER-COPYING.txt`.

The Windows C++ bridge and telemetry helper are built from the source files in this repository. The separately installed Bambu Studio networking component, certificates, and other Bambu Lab files are not included or redistributed.
