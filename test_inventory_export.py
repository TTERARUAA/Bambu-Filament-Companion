import csv
import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone
from pathlib import Path

import inventory_export as export
from i18n import LANGUAGES, translate


class InventoryExportTests(unittest.TestCase):
    def setUp(self):
        self.spools = [
            {"id": "private-id-1", "filamentName": "PETG Basic", "filamentVendor": "НН", "filamentType": "PETG",
             "color": "000000", "netWeight": 484, "totalNetWeight": 1000, "note": "Катушка № 7", "devId": "private-printer"},
            {"id": "private-id-2", "filamentName": "PETG Basic", "filamentVendor": "НН", "filamentType": "PETG",
             "color": "000000", "netWeight": 484, "totalNetWeight": 1000, "note": "Катушка № 8", "devId": "private-printer"},
        ]
        self.sync = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def test_duplicate_physical_spools_are_preserved_without_ids(self):
        rows = export.build_inventory(self.spools, self.sync, "ok", "2026-12-03T12:01:00+00:00")["spools"]
        self.assertEqual(len(rows), 2)
        self.assertEqual([r["physical_spool_number"] for r in rows], [7, 8])
        self.assertNotIn("id", rows[0])
        self.assertNotIn("devId", rows[0])

    def test_color_weights_and_missing_values(self):
        r = export.spool_record(self.spools[0])
        self.assertEqual(r["color"], {"hex": "#000000", "rgb": {"r": 0, "g": 0, "b": 0}})
        self.assertEqual(r["remaining_g"], 484.0)
        self.assertIsNone(export.spool_record({})["remaining_g"])
        self.assertIsNone(export.spool_record({})["initial_weight_g"])

    def test_variant_and_profile_only_use_named_fields(self):
        row = export.spool_record({"filamentName":"PLA Basic", "filamentSubBrand":"Basic", "filamentProfileName":"Generic PLA",
                                   "filamentProfileId":"do-not-export", "spoolId":"private-id"})
        self.assertEqual(row["material_variant"], "Basic")
        self.assertEqual(row["profile"], "Generic PLA")
        self.assertNotIn("filamentProfileId", row)
        self.assertNotIn("spoolId", row)

    def test_sensitive_notes_redacted_without_leaking_identifier(self):
        r = export.spool_record({"note": "Contact alex@example.com; spool 12"})
        self.assertIsNone(r["note"])
        self.assertTrue(r["note_redacted"])
        self.assertIsNone(r["physical_spool_number"])
        r = export.spool_record({"note": "serial number ABC123456789"})
        self.assertIsNone(r["note"])
        r = export.spool_record({"note": "spool_id=cloud-123; RFID: ABCD"})
        self.assertIsNone(r["note"])
        self.assertIsNone(r["physical_spool_number"])

    def test_incomplete_or_failed_cloud_snapshot_rejected(self):
        for spools, state in ((None, "ok"), ([{}], "error")):
            with self.assertRaises(ValueError):
                export.build_inventory(spools, self.sync, state)

    def test_atomic_export_csv_and_json_and_stale_preservation(self):
        with tempfile.TemporaryDirectory() as d:
            result = export.export_snapshot(self.spools, self.sync, "ok", d, datetime.now(timezone.utc).isoformat(timespec="seconds"))
            original = json.loads(result["json"].read_text(encoding="utf-8"))
            self.assertEqual(len(original["spools"]), 2)
            self.assertNotIn("private-id", result["json"].read_text(encoding="utf-8"))
            with result["csv"].open(encoding="utf-8-sig", newline="") as f:
                self.assertEqual(len(list(csv.DictReader(f))), 2)
            self.assertTrue(export.mark_stale(d))
            stale = json.loads(result["json"].read_text(encoding="utf-8"))
            self.assertEqual(stale["spools"], original["spools"])
            self.assertTrue(stale["freshness"]["is_stale"])
            self.assertEqual(stale["last_successful_sync_at"], self.sync)
            with result["csv"].open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(row["freshness"] == "stale" for row in rows))
            for path in Path(d).iterdir():
                self.assertFalse(path.name.endswith(".tmp"))

    def test_no_cloud_or_printer_identity_in_exported_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            result = export.export_snapshot(self.spools, self.sync, "ok", d)
            for path in (result["json"], result["csv"]):
                content = path.read_text(encoding="utf-8-sig")
                self.assertNotIn("private-id", content)
                self.assertNotIn("private-printer", content)

    def test_export_ui_text_exists_in_all_five_languages(self):
        keys = ("Экспорт библиотеки", "Автоэкспорт включён", "Автоэкспорт выключен", "Интервал обновления, минут",
                "Выбрать папку", "Обновить сейчас", "Открыть папку", "Данные актуальны", "Экспорт ещё не выполнялся")
        for language in LANGUAGES:
            for key in keys:
                translated = translate(language, key)
                self.assertTrue(translated, (language, key))
                if language != "ru":self.assertNotEqual(translated, key, (language, key))

    def test_export_refresh_path_cannot_trigger_accounting_writes(self):
        source = Path(__file__).with_name("app.pyw").read_text(encoding="utf-8")
        self.assertIn("if manual_export:allow_auto_write=False", source)
        self.assertIn("if allow_auto_write and o.meta(db,'auto_enabled')", source)
        self.assertIn("manual_export=True", source)

    def test_empty_library_keeps_metadata_in_csv(self):
        with tempfile.TemporaryDirectory() as d:
            result = export.export_snapshot([], self.sync, "ok", d, datetime.now(timezone.utc).isoformat(timespec="seconds"))
            with result["csv"].open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["format_version"], "1.0")
            self.assertEqual(rows[0]["freshness"], "fresh")


if __name__ == "__main__":
    unittest.main()
