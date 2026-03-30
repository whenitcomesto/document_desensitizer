"""
Entity recognizers: NER (spaCy) + regex patterns for structured PII.
spaCy is optional – if models are not installed the engine falls back to regex-only mode.
"""
import re
import logging
from abc import ABC, abstractmethod
from typing import List

from core.entities import EntityMatch, EntityType

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Legal / business stopwords – NER results matching these are discarded.
# These are common words in contracts that spaCy may mis-label as ORG/PERSON.
# ---------------------------------------------------------------------------
LEGAL_STOPWORDS: set = {
    # Contract structure
    "agreement", "contract", "deed", "instrument", "arrangement",
    "party", "parties", "counterparty", "signatory", "signatories",
    "introduction", "preamble", "recitals", "background",
    "section", "clause", "article", "paragraph", "sub-paragraph",
    "schedule", "annex", "exhibit", "appendix", "attachment", "addendum",
    "definitions", "interpretation", "general",
    "terms", "conditions", "provisions", "obligations",
    "rights", "duties", "liabilities", "warranties", "representations",
    # Common capitalized legal/business words
    "company", "corporation", "limited", "llc", "inc", "ltd", "co",
    "services", "products", "goods", "work", "works", "deliverables",
    "information", "data", "materials", "content", "software", "platform",
    "business", "enterprise", "industry", "market", "sector",
    "law", "laws", "regulation", "regulations", "statute", "legislation",
    "court", "tribunal", "arbitration", "jurisdiction", "venue",
    "notice", "notices", "communication", "communications",
    "effective date", "commencement date", "expiry date", "termination date",
    "confidential information", "confidentiality",
    "intellectual property", "ip", "copyright", "trademark", "patent",
    "non-disclosure", "nda", "mutual", "unilateral",
    "governing law", "dispute resolution",
    # Time / generic
    "day", "days", "month", "months", "year", "years",
    "january", "february", "march", "april", "june",
    "july", "august", "september", "october", "november", "december",
    "first", "second", "third", "fourth", "fifth",
    # Very common words that NER sometimes picks up
    "the", "this", "these", "that", "those",
    "shall", "will", "may", "must", "should", "would", "could",
    "including", "excluding", "subject to",
    # Chinese contract terms
    "协议", "合同", "协议书", "合同书",
    "甲方", "乙方", "丙方", "丁方", "双方", "各方",
    "第一条", "第二条", "第三条", "第四条", "第五条",
    "附件", "附录", "条款", "条件", "条目",
    "生效日期", "终止日期", "开始日期",
    "保密信息", "商业秘密",
    "知识产权", "版权", "商标", "专利",
    "违约", "赔偿", "损失", "责任",
    "争议", "纠纷", "仲裁", "诉讼",
    "法律", "法规", "条例", "规定",
}


# ---------------------------------------------------------------------------
# Base class
# ---------------------------------------------------------------------------

class BaseRecognizer(ABC):
    @abstractmethod
    def recognize(self, text: str) -> List[EntityMatch]:
        ...


# ---------------------------------------------------------------------------
# spaCy NER recognizer (optional)
# ---------------------------------------------------------------------------

class SpacyRecognizer(BaseRecognizer):
    """Recognizes PERSON, ORG, GPE/LOC entities using spaCy NER models."""

    # spaCy label → our EntityType
    _LABEL_MAP = {
        "PERSON":  EntityType.PERSON,
        "PER":     EntityType.PERSON,
        "ORG":     EntityType.ORGANIZATION,
        "GPE":     EntityType.ADDRESS,
        "LOC":     EntityType.ADDRESS,
        "FAC":     EntityType.ADDRESS,
    }

    def __init__(self):
        self._nlp_zh = None
        self._nlp_en = None
        self._available = False
        self._load_models()

    @staticmethod
    def _resolve_model_path(model_name: str):
        """Return a path or name to pass to spacy.load().

        When running as a PyInstaller frozen bundle the models live under
        sys._MEIPASS, not in site-packages, so spacy.load(name) would fail.
        We search _MEIPASS for a directory that contains config.cfg.
        Returns None if the model cannot be located in a frozen bundle.
        """
        import sys, os
        if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
            model_base = os.path.join(sys._MEIPASS, model_name)
            if os.path.isdir(model_base):
                # Try versioned sub-directory first (e.g. zh_core_web_md-3.7.0/)
                for entry in sorted(os.listdir(model_base), reverse=True):
                    candidate = os.path.join(model_base, entry)
                    if os.path.isdir(candidate) and os.path.exists(
                        os.path.join(candidate, "config.cfg")
                    ):
                        return candidate
                # Fall back to the base directory itself
                if os.path.exists(os.path.join(model_base, "config.cfg")):
                    return model_base
            return None  # model not found in bundle
        return model_name  # normal Python env – load by name

    def _load_models(self):
        try:
            import spacy  # noqa: F401
        except ImportError:
            logger.warning("spaCy not installed – NER recognition disabled.")
            return

        loaded_any = False
        for model_name in ("zh_core_web_lg", "zh_core_web_md", "zh_core_web_sm"):
            try:
                import spacy
                path = self._resolve_model_path(model_name)
                if path is None:
                    continue
                self._nlp_zh = spacy.load(path, disable=["tagger", "parser", "lemmatizer"])
                logger.info("Loaded Chinese spaCy model: %s", model_name)
                loaded_any = True
                break
            except OSError:
                continue

        for model_name in ("en_core_web_lg", "en_core_web_md", "en_core_web_sm"):
            try:
                import spacy
                path = self._resolve_model_path(model_name)
                if path is None:
                    continue
                self._nlp_en = spacy.load(path, disable=["tagger", "parser", "lemmatizer"])
                logger.info("Loaded English spaCy model: %s", model_name)
                loaded_any = True
                break
            except OSError:
                continue

        self._available = loaded_any

    @property
    def available(self) -> bool:
        return self._available

    def recognize(self, text: str) -> List[EntityMatch]:
        if not text or not self._available:
            return []

        matches: List[EntityMatch] = []

        # Chinese model
        if self._nlp_zh:
            try:
                doc = self._nlp_zh(text[:100_000])  # cap for safety
                for ent in doc.ents:
                    etype = self._LABEL_MAP.get(ent.label_)
                    if etype and ent.text.strip():
                        matches.append(EntityMatch(
                            text=ent.text,
                            start=ent.start_char,
                            end=ent.end_char,
                            entity_type=etype,
                            confidence=0.85,
                        ))
            except Exception as exc:
                logger.error("spaCy zh processing error: %s", exc)

        # English model – process same text (bilingual docs handled jointly)
        if self._nlp_en:
            try:
                doc = self._nlp_en(text[:100_000])
                for ent in doc.ents:
                    etype = self._LABEL_MAP.get(ent.label_)
                    if etype and ent.text.strip():
                        # Avoid duplicating matches already found by zh model
                        overlap = any(
                            m.start <= ent.start_char < m.end or
                            m.start < ent.end_char <= m.end
                            for m in matches
                        )
                        if not overlap:
                            matches.append(EntityMatch(
                                text=ent.text,
                                start=ent.start_char,
                                end=ent.end_char,
                                entity_type=etype,
                                confidence=0.85,
                            ))
            except Exception as exc:
                logger.error("spaCy en processing error: %s", exc)

        return matches


# ---------------------------------------------------------------------------
# Regex recognizers
# ---------------------------------------------------------------------------

class RegexRecognizer(BaseRecognizer):
    """Base class for regex-based recognizers."""
    ENTITY_TYPE: EntityType = None

    def __init__(self, patterns: list):
        self._patterns = [re.compile(p, re.IGNORECASE) for p in patterns]

    def recognize(self, text: str) -> List[EntityMatch]:
        matches = []
        for pattern in self._patterns:
            for m in pattern.finditer(text):
                matched = m.group()
                if matched.strip():
                    matches.append(EntityMatch(
                        text=matched,
                        start=m.start(),
                        end=m.end(),
                        entity_type=self.ENTITY_TYPE,
                        confidence=0.99,
                    ))
        return matches


class EmailRecognizer(RegexRecognizer):
    ENTITY_TYPE = EntityType.EMAIL

    def __init__(self):
        super().__init__([
            r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"
        ])


class PhoneRecognizer(RegexRecognizer):
    ENTITY_TYPE = EntityType.PHONE

    def __init__(self):
        super().__init__([
            # Chinese mobile (11-digit starting with 1)
            r"(?<!\d)(?:\+?86[\s\-]?)?1[3-9]\d{9}(?!\d)",
            # Landline with area code: 010-12345678 / (010)12345678
            r"(?<!\d)(?:\(0\d{2,3}\)|0\d{2,3})[\s\-]?\d{7,8}(?:\-\d{1,6})?(?!\d)",
            # International format: +1-800-555-1234
            r"\+\d{1,3}[\s\-]\(?\d{1,4}\)?[\s\-]\d{3,4}[\s\-]\d{4}",
        ])


class ChineseIDRecognizer(RegexRecognizer):
    ENTITY_TYPE = EntityType.CHINESE_ID

    def __init__(self):
        super().__init__([
            r"(?<!\d)[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)"
        ])


class PassportRecognizer(RegexRecognizer):
    ENTITY_TYPE = EntityType.PASSPORT

    def __init__(self):
        super().__init__([
            # Chinese passport: E12345678 or G12345678
            r"(?<![A-Z])[EG]\d{8}(?!\d)",
            # Generic international: 1-2 letters + 6-9 digits
            r"(?<![A-Z])[A-Z]{1,2}\d{6,9}(?!\d)",
        ])


class BankCardRecognizer(RegexRecognizer):
    ENTITY_TYPE = EntityType.BANK_CARD

    def __init__(self):
        super().__init__([
            # 16-19 digit card numbers, optionally space/dash separated every 4 digits
            r"(?<!\d)\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}(?:[\s\-]?\d{1,3})?(?!\d)",
        ])


class SocialCreditRecognizer(RegexRecognizer):
    ENTITY_TYPE = EntityType.SOCIAL_CREDIT

    def __init__(self):
        super().__init__([
            # 18-character code: digit + digit/letter + 6 digits + 9 alphanumerics + check char
            r"(?<![0-9A-Z])[0-9]{2}[0-9A-Z]{6}[0-9A-Z]{9}[0-9A-Z](?![0-9A-Z])"
        ])


class URLRecognizer(RegexRecognizer):
    ENTITY_TYPE = EntityType.URL

    def __init__(self):
        super().__init__([
            r"https?://[^\s\u4e00-\u9fa5\"'<>{}|\\^`\[\]]{3,}",
            r"(?<!\w)www\.[a-zA-Z0-9\-]+\.[a-zA-Z]{2,}(?:/[^\s\u4e00-\u9fa5\"'<>]*)?",
        ])


# ---------------------------------------------------------------------------
# Custom entity recognizer
# ---------------------------------------------------------------------------

class CustomEntityRecognizer(BaseRecognizer):
    """Matches user-defined keywords/phrases (exact, case-insensitive)."""

    def __init__(self, custom_entries: list):
        """
        custom_entries: list of dicts with keys 'text' and 'type' (EntityType value string)
        """
        self._entries = []
        for entry in custom_entries:
            raw = entry.get("text", "").strip()
            if raw:
                etype_str = entry.get("type", EntityType.CUSTOM.value)
                try:
                    etype = EntityType(etype_str)
                except ValueError:
                    etype = EntityType.CUSTOM
                self._entries.append((re.compile(re.escape(raw), re.IGNORECASE), etype, raw))

    def recognize(self, text: str) -> List[EntityMatch]:
        matches = []
        for pattern, etype, _ in self._entries:
            for m in pattern.finditer(text):
                matches.append(EntityMatch(
                    text=m.group(),
                    start=m.start(),
                    end=m.end(),
                    entity_type=etype,
                    confidence=1.0,
                ))
        return matches
