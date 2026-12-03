# Local filament inventory export

Companion can write the last **complete, successfully fetched** Filament Manager snapshot to:

- `%LOCALAPPDATA%\BambuFilamentCompanion\exports\filament_inventory.json`
- `%LOCALAPPDATA%\BambuFilamentCompanion\exports\filament_inventory.csv`

The folder, automatic-export switch, and 15/30/60-minute interval are configurable in **Settings → Inventory export**. Export runs after the first successful sync at application startup, then at the selected interval. It also refreshes after a confirmed balance write/correction and can be run manually. Turning automatic export off does not disable accounting or cloud synchronization.

The exporter reads the spool snapshot already stored by Companion after a complete read-only cloud sync. It never sends cloud write requests. If the network, session, or response is unavailable/incomplete, the last complete inventory stays in place and is marked stale. JSON and CSV are each written through a temporary file and atomically replaced.

The **Update now** action performs a read-only synchronization and export. It does not run automatic balance writes for pending jobs.

The current bridge returns up to 200 spool records and may omit an explicit total. Companion rejects a response that reaches this cap, a mismatched reported total, or an empty response that would erase an existing non-empty cache. Below that cap, freshness means the bridge returned a successful snapshot; the upstream API does not provide a separate completeness proof in every response.

Sensitive-note detection also covers spool/cloud/slot IDs, AMS identifiers and RFID labels. If one is found, the complete note and parsed physical spool number are omitted.

## JSON format, version 1.0

Top-level fields:

- `format_version`: schema version, currently `1.0`.
- `generated_at`: export time in UTC (ISO 8601).
- `last_successful_sync_at`: time of the last successful complete inventory sync.
- `freshness`: `status` (`fresh` or `stale`) and `is_stale`; a failed later sync may also add a non-sensitive reason.
- `spools`: one object per physical spool. Identical spools are retained as separate rows.

Each spool object may include `name`, `manufacturer`, `material_type`, `material_variant`, `color` (`hex` and numeric `rgb`), `remaining_g`, `initial_weight_g`, `note`, `physical_spool_number`, and `profile`. Unknown values are JSON `null`. `note_redacted` is true when a note looked like it contained an email, credential, network address, serial/account/device identifier, or long numeric identifier; in that case the note and parsed spool number are omitted.

Raw cloud spool identifiers, printer identifiers/serial numbers, account data, credentials, profile IDs, job history, and event logs are not exported. Never add the generated files to a public issue, repository, or release.

## CSV format

The CSV is UTF-8 with a BOM for spreadsheet compatibility. It has one row per physical spool and the same inventory fields, plus the format version, export time, successful-sync time, and freshness status on each row. If the inventory is empty, a metadata-only row is written with spool columns blank.

## Synthetic JSON example

```json
{
  "format_version": "1.0",
  "generated_at": "2026-12-03T15:00:00+00:00",
  "last_successful_sync_at": "2026-12-03T14:59:52+00:00",
  "freshness": {"status": "fresh", "is_stale": false},
  "spools": [
    {
      "name": "PLA Basic",
      "manufacturer": "Example",
      "material_type": "PLA",
      "material_variant": "PLA Basic",
      "color": {"hex": "#FFFFFF", "rgb": {"r": 255, "g": 255, "b": 255}},
      "remaining_g": 735,
      "initial_weight_g": 1000,
      "note": "Spool #2",
      "physical_spool_number": 2,
      "profile": null,
      "note_redacted": false
    }
  ]
}
```

This example is synthetic and does not represent a user's inventory.

## Reading the files with ChatGPT, Work, or Codex

- **ChatGPT:** attach the JSON or CSV from the export folder to a conversation. A direct attachment sends its contents to ChatGPT under the account/workspace's file and data policies. The app does not upload these files.
- **ChatGPT Work on desktop:** where local-file access is available and allowed, open the export folder or attach the file in Work and ask it to use that inventory. Access depends on the desktop client, workspace policies, and permissions. Cloud Work on web/mobile does not automatically gain access to this PC's local folder.
- **Codex desktop:** open the export folder as a local working folder or attach the file to the task. Keep the folder outside the public source tree.
- **Private connected storage:** the folder picker can target a folder synchronized by a private storage app. The operating-system sync client will copy the inventory to that provider; a connected ChatGPT storage app can then read it if the plan and permissions support that action. This is optional and sends the inventory to the chosen provider. Companion does not configure it or share files automatically.
- A custom MCP integration could expose a read-only tool, but it is not built or enabled here. ChatGPT custom MCP connections require an allowed remote HTTPS endpoint or Secure MCP Tunnel and workspace/plan support; a local file is not directly reachable by cloud ChatGPT. See [OpenAI's custom MCP guidance](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) and [local Work guidance](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex).

If a chat only needs one-time analysis, attach the file manually rather than syncing the private inventory to an external service.
