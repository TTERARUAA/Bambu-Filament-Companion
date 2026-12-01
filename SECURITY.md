# Security policy

## Reporting

Do not post account data, printer serials, spool IDs, cloud responses, databases, or private logs in public issues. For suspected vulnerabilities, use GitHub's private vulnerability reporting for this repository if enabled. Otherwise contact the maintainer through the GitHub profile without attaching secrets.

## Sensitive data

Companion stores local job history and spool identifiers and can update balances in the user's Bambu Cloud account through the Bambu Studio networking component. Treat its data directory and Studio session files as sensitive. Independent Bambu Cloud login is not supported. Never share `BambuNetworkEngine.conf`, `%LOCALAPPDATA%\BambuFilamentCompanion`, SQLite files, logs, screenshots containing inventory, or credentials.

## Supported versions

Security fixes are best effort for the latest public beta and supported Windows versions. Bambu Cloud and Studio interfaces may change without notice.
