"""
Shared data managers for whitelist, custom entity types, and preset slot names.
All persist to data/ as JSON files.
"""
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

_DATA_DIR = Path(__file__).parent.parent / "data"
_WHITELIST_FILE    = _DATA_DIR / "whitelist.json"
_CUSTOM_TYPES_FILE = _DATA_DIR / "custom_types.json"
_PRESET_SLOTS_FILE = _DATA_DIR / "preset_slots.json"

# ── Default slot labels ────────────────────────────────────────────────────
_DEFAULT_SLOTS: Dict[str, Dict[str, List[str]]] = {
    "en": {
        "organization": ["Company A", "Company B", "Company C", "Company D"],
        "person":        ["Person A",  "Person B",  "Person C",  "Person D"],
        "address":       ["Address A", "Address B", "Address C"],
        "default":       ["Entity A",  "Entity B",  "Entity C",  "Entity D"],
    },
    "zh": {
        "organization": ["公司甲", "公司乙", "公司丙", "公司丁"],
        "person":        ["人员甲", "人员乙", "人员丙", "人员丁"],
        "address":       ["地址甲", "地址乙", "地址丙"],
        "default":       ["实体甲", "实体乙", "实体丙", "实体丁"],
    },
}


class WhitelistManager:
    """
    Manages whitelist.json — a list of raw text strings that should
    NEVER be replaced during desensitization.

    Entries are added automatically when the user marks items "Keep"
    in the human review panel.
    """

    @classmethod
    def load(cls) -> List[str]:
        """Return all whitelisted strings (case-preserved)."""
        try:
            data = json.loads(_WHITELIST_FILE.read_text(encoding="utf-8"))
            return [str(e) for e in data] if isinstance(data, list) else []
        except Exception:
            return []

    @classmethod
    def add_entries(cls, texts: List[str]):
        """Add new entries (case-insensitive dedup)."""
        existing = cls.load()
        existing_lower = {e.lower() for e in existing}
        changed = False
        for t in texts:
            if t and t.lower() not in existing_lower:
                existing.append(t)
                existing_lower.add(t.lower())
                changed = True
        if changed:
            cls._write(existing)

    @classmethod
    def remove_entries(cls, texts: List[str]):
        """Remove entries (case-insensitive match)."""
        remove_lower = {t.lower() for t in texts}
        existing = [e for e in cls.load() if e.lower() not in remove_lower]
        cls._write(existing)

    @classmethod
    def clear(cls):
        cls._write([])

    @classmethod
    def _write(cls, data: List[str]):
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        _WHITELIST_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


class CustomTypeManager:
    """
    Manages custom_types.json — user-defined entity category names.
    Once defined they persist across app restarts and appear in the
    review panel's type-selector dropdown.
    """
    _types: List[str] = []
    _loaded: bool = False

    @classmethod
    def load(cls):
        if not cls._loaded:
            try:
                data = json.loads(_CUSTOM_TYPES_FILE.read_text(encoding="utf-8"))
                cls._types = [str(t) for t in data] if isinstance(data, list) else []
            except Exception:
                cls._types = []
            cls._loaded = True

    @classmethod
    def all_types(cls) -> List[str]:
        cls.load()
        return list(cls._types)

    @classmethod
    def add(cls, type_name: str) -> bool:
        """Add a new type. Returns True if actually added."""
        cls.load()
        if type_name and type_name not in cls._types:
            cls._types.append(type_name)
            cls._save()
            return True
        return False

    @classmethod
    def reload(cls):
        cls._loaded = False
        cls.load()

    @classmethod
    def _save(cls):
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        _CUSTOM_TYPES_FILE.write_text(
            json.dumps(cls._types, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


class PresetSlotsManager:
    """
    Manages preset_slots.json — user-customisable slot labels
    shown as quick-assign buttons in the human review panel.

    Structure on disk:
        { "en": { "organization": [...], "person": [...], ... },
          "zh": { "organization": [...], ... } }
    Missing keys fall back to _DEFAULT_SLOTS.
    """
    _data: Dict[str, Dict[str, List[str]]] = {}
    _loaded: bool = False

    @classmethod
    def load(cls):
        if not cls._loaded:
            try:
                raw = json.loads(_PRESET_SLOTS_FILE.read_text(encoding="utf-8"))
                cls._data = raw if isinstance(raw, dict) else {}
            except Exception:
                cls._data = {}
            cls._loaded = True

    @classmethod
    def get_slots(cls, lang: str, type_key: str) -> List[str]:
        """Return slot labels for a given language + entity type key."""
        cls.load()
        lang_data = cls._data.get(lang, {})
        slots = lang_data.get(type_key) or lang_data.get("default") or []
        if not slots:
            slots = _DEFAULT_SLOTS.get(lang, {}).get(type_key) \
                 or _DEFAULT_SLOTS.get(lang, {}).get("default", [])
        return list(slots)

    @classmethod
    def get_all(cls) -> Dict[str, Dict[str, List[str]]]:
        """Return full data merged with defaults (all keys present)."""
        cls.load()
        result: Dict[str, Dict[str, List[str]]] = {}
        for lang in ("en", "zh"):
            result[lang] = {}
            for key in _DEFAULT_SLOTS.get(lang, {}):
                stored = cls._data.get(lang, {}).get(key)
                result[lang][key] = list(stored) if stored else list(
                    _DEFAULT_SLOTS[lang][key]
                )
        return result

    @classmethod
    def save_all(cls, data: Dict[str, Dict[str, List[str]]]):
        """Persist a complete slot table."""
        cls._data = data
        cls._loaded = True
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        _PRESET_SLOTS_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @classmethod
    def reload(cls):
        cls._loaded = False
        cls.load()

    @classmethod
    def defaults(cls) -> Dict[str, Dict[str, List[str]]]:
        return {lang: {k: list(v) for k, v in d.items()}
                for lang, d in _DEFAULT_SLOTS.items()}
