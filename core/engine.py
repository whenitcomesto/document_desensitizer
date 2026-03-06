"""
Desensitization engine: coordinates recognizers, manages consistent
placeholder mapping, and produces audit entries.
"""
import logging
from typing import List, Tuple, Dict, Optional

from core.entities import (
    EntityMatch, EntityType, AuditEntry, ProcessingConfig, ENTITY_CONFIG
)
from core.recognizers import (
    SpacyRecognizer,
    EmailRecognizer,
    PhoneRecognizer,
    ChineseIDRecognizer,
    PassportRecognizer,
    BankCardRecognizer,
    SocialCreditRecognizer,
    URLRecognizer,
    CustomEntityRecognizer,
    LEGAL_STOPWORDS,
)

logger = logging.getLogger(__name__)


class DesensitizationEngine:
    """
    Core engine.
    Normal mode  - full detection + consistent placeholders.
    Approved mode - only apply pre-confirmed mapping from human review.
    """

    def __init__(self, config: ProcessingConfig):
        self.config = config
        self._spacy = SpacyRecognizer()
        self._regex_recognizers = [
            EmailRecognizer(),
            PhoneRecognizer(),
            ChineseIDRecognizer(),
            PassportRecognizer(),
            BankCardRecognizer(),
            SocialCreditRecognizer(),
            URLRecognizer(),
        ]
        self._custom_recognizer = CustomEntityRecognizer(config.custom_entities or [])
        self._entity_map: Dict[str, str] = {}
        self._type_counters: Dict[EntityType, int] = {}
        self._approved_mapping: Optional[Dict[str, Optional[str]]] = None
        # Pre-compute lowercase whitelist set for fast lookup
        self._whitelist_lower: frozenset = frozenset(
            w.strip().lower() for w in (config.whitelist or []) if w.strip()
        )

    @property
    def spacy_available(self) -> bool:
        return self._spacy.available

    def reset_document(self):
        self._entity_map = {}
        self._type_counters = {}

    def update_config(self, config: ProcessingConfig):
        self.config = config
        self._custom_recognizer = CustomEntityRecognizer(config.custom_entities or [])
        self.reset_document()

    def set_approved_mapping(self, mapping: Dict[str, Optional[str]]):
        """Enable human-review mode with user-confirmed replacements."""
        self._approved_mapping = {k.lower(): v for k, v in mapping.items()}

    def clear_approved_mapping(self):
        self._approved_mapping = None

    def scan_text(self, text: str) -> List[EntityMatch]:
        """Pure detection - no state changes. Used by pre-scan worker."""
        if not text or not text.strip():
            return []
        return self._resolve_overlaps(self._collect_matches(text))

    def process_text(
        self,
        text: str,
        file_name: str = "",
        location: str = "",
    ) -> Tuple[str, List[AuditEntry]]:
        if not text or not text.strip():
            return text, []
        if self._approved_mapping is not None:
            return self._process_with_approved(text, file_name, location)

        matches = self._collect_matches(text)
        matches = self._resolve_overlaps(matches)
        matches.sort(key=lambda m: m.start, reverse=True)

        audit_entries: List[AuditEntry] = []
        result = text
        for match in matches:
            if not self.config.is_enabled(match.entity_type):
                continue
            placeholder = self._get_placeholder(match.text, match.entity_type)
            result = result[:match.start] + placeholder + result[match.end:]
            audit_entries.append(AuditEntry(
                file_name=file_name,
                entity_type=match.entity_type,
                original_text=match.text,
                placeholder=placeholder,
                location=location,
            ))
        return result, audit_entries

    def _process_with_approved(
        self, text: str, file_name: str, location: str
    ) -> Tuple[str, List[AuditEntry]]:
        """Apply only user-confirmed replacements from review dialog."""
        if not self._approved_mapping:
            return text, []
        entries_to_replace = [
            {"text": original, "type": EntityType.CUSTOM.value}
            for original, ph in self._approved_mapping.items()
            if ph is not None
        ]
        if not entries_to_replace:
            return text, []

        rec = CustomEntityRecognizer(entries_to_replace)
        matches = self._resolve_overlaps(rec.recognize(text))
        matches.sort(key=lambda m: m.start, reverse=True)

        audit_entries: List[AuditEntry] = []
        result = text
        for match in matches:
            placeholder = self._approved_mapping.get(match.text.lower())
            if placeholder is None:
                continue
            result = result[:match.start] + placeholder + result[match.end:]
            audit_entries.append(AuditEntry(
                file_name=file_name,
                entity_type=match.entity_type,
                original_text=match.text,
                placeholder=placeholder,
                location=location,
            ))
        return result, audit_entries

    def _collect_matches(self, text: str) -> List[EntityMatch]:
        all_matches: List[EntityMatch] = []
        all_matches.extend(self._custom_recognizer.recognize(text))
        if self._spacy.available:
            for m in self._spacy.recognize(text):
                norm = m.text.strip().lower()
                if norm not in LEGAL_STOPWORDS and len(norm) >= 2:
                    all_matches.append(m)
        for rec in self._regex_recognizers:
            all_matches.extend(rec.recognize(text))
        # Filter whitelist
        if self._whitelist_lower:
            all_matches = [
                m for m in all_matches
                if m.text.strip().lower() not in self._whitelist_lower
            ]
        return all_matches

    @staticmethod
    def _resolve_overlaps(matches: List[EntityMatch]) -> List[EntityMatch]:
        matches = sorted(matches, key=lambda m: (m.confidence, m.end - m.start), reverse=True)
        kept: List[EntityMatch] = []
        for candidate in matches:
            if not any(
                not (candidate.end <= k.start or candidate.start >= k.end)
                for k in kept
            ):
                kept.append(candidate)
        return kept

    def _get_placeholder(self, original: str, entity_type: EntityType) -> str:
        """Case-insensitive: 'InsureMO' and 'insuremo' share the same placeholder."""
        key = original.strip().lower()
        if key in self._entity_map:
            return self._entity_map[key]
        self._type_counters.setdefault(entity_type, 0)
        self._type_counters[entity_type] += 1
        n = self._type_counters[entity_type]
        lang = self.config.placeholder_lang
        stem = ENTITY_CONFIG[entity_type].get(
            f"{lang}_placeholder",
            ENTITY_CONFIG[entity_type]["zh_placeholder"],
        )
        placeholder = f"[{stem}-{n}]"
        self._entity_map[key] = placeholder
        return placeholder


# ──────────────────────────────────────────────────────────────────────────────
# RestoreEngine — occurrence-indexed reverse replacement
# ──────────────────────────────────────────────────────────────────────────────

class RestoreEngine:
    """
    Drop-in replacement for DesensitizationEngine used during file restoration.

    Supports two mapping formats for ``placeholder_to_original``:

    Flat (v1.0, auto-mode output — always 1-to-1):
        ``{ "[Name-1]": "John Smith" }``

    Positional (v1.1, review-mode output — many originals per placeholder):
        ``{ "[Name-1]": { "occurrences": [
              { "original": "John", "src_range": [0, 4] },
              { "original": "John Smith", "src_range": [120, 130] }
           ] } }``

    For the positional format the i-th occurrence of a placeholder in the
    desensitised document is replaced by ``occurrences[i]["original"]``.
    This perfectly inverts many-to-one desensitisation (e.g. full name and
    brand name both mapped to the same placeholder during review mode).

    Parsers only call ``reset_document()`` and ``process_text()``, so that
    is the entire public contract this class needs to fulfil.
    """

    def __init__(self, mapping: dict) -> None:
        """
        Parameters
        ----------
        mapping:
            The ``placeholder_to_original`` dict as loaded directly from the
            JSON mapping file — either flat or positional format.
        """
        import re as _re

        self._mapping = mapping          # raw, as-loaded
        self._counters: Dict[str, int] = {}   # placeholder_lower → next idx

        # Build a single compiled pattern that matches any known placeholder
        phs = list(mapping.keys())
        self._pattern = (
            _re.compile(
                "|".join(_re.escape(ph) for ph in phs),
                _re.IGNORECASE,
            )
            if phs
            else None
        )

    # ── Engine interface (required by parsers) ────────────────────────

    def reset_document(self) -> None:
        """Reset occurrence counters — called by parsers at the start of each file."""
        self._counters.clear()

    def process_text(
        self, text: str, file_name: str = "", location: str = ""
    ) -> Tuple[str, List]:
        """
        Replace each placeholder occurrence with the correct original text.

        The counter for each placeholder is incremented on every match so
        that successive calls (one per document chunk) accumulate correctly
        across the whole file.

        Returns ``(restored_text, entries)`` where *entries* is a list of
        ``AuditEntry`` objects — one per replacement made.  Returning real
        entries (rather than ``[]``) is critical: every parser except
        ``TextParser`` gates its write-back on ``if entries`` / ``if not
        entries``, so an empty list would cause the restored text to be
        silently discarded and the output file would remain desensitised.
        The ``AuditEntry`` fields are repurposed for the restore direction:
          • ``original_text`` — the placeholder as it appears in the document
          • ``placeholder``   — the restored original text
        This lets ``PDFParser`` reuse its ``_redact_and_replace`` logic
        unchanged (search for placeholder, paint in original text).
        """
        if not self._pattern or not text:
            return text, []

        _entries: List[AuditEntry] = []

        def _replace(m: "re.Match") -> str:  # type: ignore[name-defined]
            ph_found = m.group(0)
            ph_lower = ph_found.lower()

            # Locate the canonical key in the mapping (case-insensitive)
            data = None
            for key, val in self._mapping.items():
                if key.lower() == ph_lower:
                    data = val
                    break
            if data is None:
                return ph_found  # unknown placeholder — leave untouched

            # ── Positional format ──────────────────────────────────────
            if isinstance(data, dict) and "occurrences" in data:
                occs = data["occurrences"]
                idx = self._counters.get(ph_lower, 0)
                restored = (
                    occs[idx]["original"]
                    if idx < len(occs)
                    else occs[-1]["original"]   # graceful fallback
                )
                self._counters[ph_lower] = idx + 1
            else:
                # ── Flat format ────────────────────────────────────────
                restored = str(data)

            _entries.append(AuditEntry(
                file_name=file_name,
                entity_type=EntityType.CUSTOM,
                original_text=ph_found,   # placeholder as found in document
                placeholder=restored,     # the restored original text
                location=location,
            ))
            return restored

        result = self._pattern.sub(_replace, text)
        return result, _entries

    # ── Stubs — parsers may read these attributes ─────────────────────

    @property
    def spacy_available(self) -> bool:
        return False

    def update_config(self, _config) -> None:  # noqa: D401
        pass
