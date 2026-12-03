# Building from source

This Windows-only Python/Tk application includes small MSVC helpers. They use the networking component already installed by Bambu Studio; that proprietary component is not part of this source distribution.

1. Install Python 3.12 x64 and Visual Studio 2022 C++ build tools.
2. From a Developer Command Prompt, run `Build-Bridge.cmd` and `Build-Telemetry.cmd`.
3. Create a temporary build environment and install the pinned packager: `python -m venv .build-venv`, then `.build-venv\\Scripts\\python.exe -m pip install pyinstaller==6.15.0`.
4. Run `Build-Application.cmd` to produce the portable one-folder build.
5. Run `python -m unittest discover -s . -p "test_*.py" -v`.

The UI version label is sourced from `version.py` (`APP_VERSION`). Update it for each release before building.

The `inventory_export.py` module uses only the Python standard library. It writes JSON and CSV to the selected local folder; exports and account data must never be added to a distribution.

Never put real account data, `BambuNetworkEngine.conf`, databases, printer identifiers, or logs in the build tree. Do not distribute Bambu Studio binaries or certificates. The output requires Bambu Studio installed and signed in.
