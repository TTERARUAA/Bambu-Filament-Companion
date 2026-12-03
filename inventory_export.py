"""Privacy-filtered, atomic exports of the last complete local spool snapshot."""
from __future__ import annotations

import csv
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

FORMAT_VERSION = "1.0"
DEFAULT_INTERVAL_MINUTES = 30

_EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
_SECRET = re.compile(r"(?i)\b(password|passwd|token|secret|authorization|bearer|session|api[_ -]?key)\b")
_SERIAL = re.compile(r"(?i)\b(serial(?:\s*(?:number|no\.?))?|printer\s*(?:id|sn)|dev(?:ice)?[_ -]?id|account[_ -]?id)\b")
_SENSITIVE_ID = re.compile(r"(?i)\b(?:spool|cloud|slot)[_ -]?(?:id|identifier)\b|\bams[_ -]?(?:sn|id|serial)\b|\brfid\b")
_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_LONG_NUMBER = re.compile(r"(?<!\d)\d{10,}(?!\d)")
_SPOOL_NUMBER = re.compile(r"(?i)(?:катушк\w*|spool)\s*(?:№|#|no\.?|number)?\s*(\d{1,4})\b")
_HEX = re.compile(r"^#?([0-9a-fA-F]{6})(?:[0-9a-fA-F]{2})?$")


def default_export_dir(local_app_data: str | os.PathLike | None = None) -> Path:
    base = Path(local_app_data or os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    return base / "BambuFilamentCompanion" / "exports"


def _safe_text(value):
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value or len(value) > 300:
        return None
    if any(p.search(value) for p in (_EMAIL, _SECRET, _SERIAL, _SENSITIVE_ID, _IPV4, _LONG_NUMBER)):
        return None
    return value


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if value >= 0 else None


def _color(value):
    if not isinstance(value, str):
        return {"hex": None, "rgb": None}
    match = _HEX.fullmatch(value.strip())
    if not match:
        return {"hex": None, "rgb": None}
    hex_value = "#" + match.group(1).upper()
    return {"hex": hex_value, "rgb": {"r": int(hex_value[1:3], 16), "g": int(hex_value[3:5], 16), "b": int(hex_value[5:7], 16)}}


def spool_record(spool: dict) -> dict:
    """Select public inventory fields; never serialize raw cloud objects or IDs."""
    note_source = spool.get("note")
    note = _safe_text(note_source)
    number = None
    if note:
        match = _SPOOL_NUMBER.search(note)
        if match:
            number = int(match.group(1))
    profile = None
    for key in ("filamentProfileName", "profileName", "settingName", "printProfileName"):
        profile = _safe_text(spool.get(key))
        if profile:
            break
    variant = None
    for key in ("filamentSubBrand", "subBrand", "filamentVariant", "variant"):
        variant = _safe_text(spool.get(key))
        if variant:
            break
    filament_name = _safe_text(spool.get("filamentName"))
    return {
        "name": filament_name or _safe_text(spool.get("name")) or _safe_text(spool.get("filamentType")),
        "manufacturer": _safe_text(spool.get("filamentVendor")),
        "material_type": _safe_text(spool.get("filamentType")),
        "material_variant": variant or filament_name,
        "color": _color(spool.get("color")),
        "remaining_g": _number(spool.get("netWeight")),
        "initial_weight_g": _number(spool.get("totalNetWeight")),
        "note": note,
        "physical_spool_number": number,
        "profile": profile,
        "note_redacted": bool(note_source and note is None),
    }


def build_inventory(spools, last_sync: str, cloud_state: str, generated_at: str | None = None, interval_minutes: int = DEFAULT_INTERVAL_MINUTES) -> dict:
    if not isinstance(spools, (list, tuple)) or any(not isinstance(s, dict) for s in spools):
        raise ValueError("Invalid spool snapshot")
    if not last_sync or cloud_state != "ok":
        raise ValueError("A complete successful cloud snapshot is required")
    timestamp = generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        synced = datetime.fromisoformat(last_sync.replace("Z", "+00:00"))
        age = (datetime.now(timezone.utc) - synced.astimezone(timezone.utc)).total_seconds()
    except (TypeError, ValueError):
        age = float("inf")
    fresh = 0 <= age <= max(1, int(interval_minutes)) * 60
    return {
        "format_version": FORMAT_VERSION,
        "generated_at": timestamp,
        "last_successful_sync_at": last_sync,
        "freshness": {"status": "fresh" if fresh else "stale", "is_stale": not fresh},
        "spools": [spool_record(s) for s in spools],
    }


CSV_FIELDS = [
    "format_version", "generated_at", "last_successful_sync_at", "freshness",
    "name", "manufacturer", "material_type", "material_variant", "color_hex",
    "color_r", "color_g", "color_b", "remaining_g", "initial_weight_g", "note",
    "physical_spool_number", "profile", "note_redacted",
]


def _atomic_write(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    finally:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass


def export_snapshot(spools, last_sync: str, cloud_state: str, folder: str | os.PathLike, generated_at: str | None = None, interval_minutes: int = DEFAULT_INTERVAL_MINUTES) -> dict:
    inventory = build_inventory(spools, last_sync, cloud_state, generated_at, interval_minutes)
    folder = Path(folder)
    json_path = folder / "filament_inventory.json"
    csv_path = folder / "filament_inventory.csv"
    json_bytes = (json.dumps(inventory, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    from io import StringIO
    out = StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=CSV_FIELDS, extrasaction="ignore")
    writer.writeheader()
    meta = {"format_version": FORMAT_VERSION, "generated_at": inventory["generated_at"], "last_successful_sync_at": last_sync,
            "freshness": inventory["freshness"]["status"]}
    rows = inventory["spools"] or [{}]
    for spool in rows:
        color = spool.get("color") or {}
        rgb = color.get("rgb") or {}
        writer.writerow({**meta, **spool, "color_hex": color.get("hex"), "color_r": rgb.get("r"), "color_g": rgb.get("g"), "color_b": rgb.get("b")})
    _atomic_write(json_path, json_bytes)
    _atomic_write(csv_path, out.getvalue().encode("utf-8-sig"))
    return {"json": json_path, "csv": csv_path, "count": len(inventory["spools"]), "freshness": inventory["freshness"]["status"], "generated_at": inventory["generated_at"]}


def mark_stale(folder: str | os.PathLike, reason: str = "connection_unavailable") -> bool:
    """Keep the last known inventory and mark both files stale; never invent data."""
    folder = Path(folder)
    jp, cp = folder / "filament_inventory.json", folder / "filament_inventory.csv"
    if not jp.exists() and not cp.exists():
        return False
    if jp.exists():
        try:
            data = json.loads(jp.read_text(encoding="utf-8"))
            data["freshness"] = {"status": "stale", "is_stale": True, "reason": reason}
            _atomic_write(jp, (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8"))
        except (OSError, ValueError, TypeError):
            pass
    if cp.exists():
        import io
        try:
            with cp.open("r", encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            fields = CSV_FIELDS
            out = io.StringIO(newline="")
            writer = csv.DictWriter(out, fieldnames=fields)
            writer.writeheader()
            if not rows:rows = [{}]
            for row in rows:
                row.update({"freshness": "stale"})
                writer.writerow(row)
            _atomic_write(cp, out.getvalue().encode("utf-8-sig"))
        except (OSError, csv.Error, UnicodeError):
            pass
    return True
