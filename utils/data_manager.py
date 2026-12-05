"""All file input/output lives here, separate from application logic.

Reads never raise: a missing, empty or corrupted file yields the supplied
default plus a warning message. Writes are atomic (temp file + replace).
"""
import json
import os
import shutil
from pathlib import Path

from models.destination import Destination
from utils.errors import DataFileError, DestinationError


class DataManager:
    def __init__(self, data_dir="data", config_dir="config"):
        self.data_dir = Path(data_dir)
        self.config_dir = Path(config_dir)
        self.warnings = []

    # ---- paths -------------------------------------------------------
    @property
    def destinations_path(self):
        return self.data_dir / "destinations.json"

    @property
    def trips_path(self):
        return self.data_dir / "trips.json"

    @property
    def budgets_path(self):
        return self.data_dir / "budgets.json"

    @property
    def reports_path(self):
        return self.data_dir / "reports.json"

    @property
    def developer_path(self):
        return self.config_dir / "developer.json"

    # ---- generic JSON ------------------------------------------------
    def _warn(self, message):
        self.warnings.append(message)

    def read_json(self, path, default=None):
        """Return parsed JSON, or ``default`` when missing/empty/corrupted."""
        path = Path(path)
        if not path.exists():
            return default
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            self._warn(f"Could not read {path.name}: {exc}")
            return default
        if not text.strip():
            return default
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            self._warn(f"{path.name} is corrupted (invalid JSON); starting with empty data.")
            try:
                shutil.copy2(path, path.with_name(path.name + ".corrupt"))
            except OSError:
                pass
            return default

    def write_json(self, path, data):
        """Atomically write JSON; raise DataFileError on failure."""
        path = Path(path)
        tmp = path.with_name(path.name + ".tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, path)
        except (OSError, TypeError, ValueError) as exc:
            try:
                tmp.unlink()
            except OSError:
                pass
            raise DataFileError(f"Could not save {path.name}: {exc}") from exc

    def _read_list(self, path, key):
        data = self.read_json(path, {key: []})
        items = data.get(key) if isinstance(data, dict) else None
        if not isinstance(items, list):
            self._warn(f"{Path(path).name} has an unexpected structure; starting with empty data.")
            return []
        return [item for item in items if isinstance(item, dict)]

    # ---- destinations ------------------------------------------------
    def load_destinations(self):
        """Return ``(list_of_Destination, settings_dict)``; bad entries are skipped."""
        data = self.read_json(self.destinations_path, None)
        if not isinstance(data, dict) or not isinstance(data.get("destinations"), list):
            self._warn("Destination data is missing or invalid; trip planning is unavailable.")
            return [], {}
        destinations, seen = [], set()
        for raw in data["destinations"]:
            try:
                destination = Destination.from_dict(raw)
            except DestinationError as exc:
                label = raw.get("name", "?") if isinstance(raw, dict) else "?"
                self._warn(f"Skipped destination '{label}': {exc}")
                continue
            if destination.name.lower() in seen:
                self._warn(f"Skipped duplicate destination '{destination.name}'.")
                continue
            seen.add(destination.name.lower())
            destinations.append(destination)
        settings = data.get("settings") if isinstance(data.get("settings"), dict) else {}
        return destinations, settings

    # ---- trips -------------------------------------------------------
    def load_trips(self):
        return [t for t in self._read_list(self.trips_path, "trips") if "plan_id" in t]

    def save_trip(self, record):
        """Insert or replace (same plan_id) a confirmed trip record."""
        if not isinstance(record, dict) or "plan_id" not in record:
            raise DataFileError("Cannot save a trip record without a plan_id.")
        trips = [t for t in self.load_trips() if t["plan_id"] != record["plan_id"]]
        trips.append(record)
        self.write_json(self.trips_path, {"trips": trips})

    # ---- budgets (expenses are stored inside each budget) ----------------
    def load_budgets(self):
        return self._read_list(self.budgets_path, "budgets")

    def save_budgets(self, budget_dicts):
        self.write_json(self.budgets_path, {"budgets": list(budget_dicts)})

    # ---- report references ---------------------------------------------
    def load_reports(self):
        return self._read_list(self.reports_path, "reports")

    def add_report(self, entry):
        reports = self.load_reports()
        reports.append(entry)
        self.write_json(self.reports_path, {"reports": reports})

    # ---- developer config ---------------------------------------------
    def load_developer_config(self):
        return self.read_json(self.developer_path, None)
