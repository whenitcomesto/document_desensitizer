"""
Entity type definitions, data classes, and configuration for the desensitization engine.
"""
from enum import Enum
from dataclasses import dataclass, field
from typing import Set, List, Optional


class EntityType(Enum):
    PERSON = "person"
    ORGANIZATION = "organization"
    ADDRESS = "address"
    EMAIL = "email"
    PHONE = "phone"
    CHINESE_ID = "chinese_id"
    PASSPORT = "passport"
    BANK_CARD = "bank_card"
    SOCIAL_CREDIT = "social_credit"
    URL = "url"
    CUSTOM = "custom"


# Per-entity display names and placeholder stems in both languages
ENTITY_CONFIG = {
    EntityType.PERSON: {
        "zh_display": "人名",
        "en_display": "Person Name",
        "zh_placeholder": "姓名",
        "en_placeholder": "Name",
        "default_enabled": True,
    },
    EntityType.ORGANIZATION: {
        "zh_display": "公司/机构名",
        "en_display": "Organization",
        "zh_placeholder": "公司名",
        "en_placeholder": "Org",
        "default_enabled": True,
    },
    EntityType.ADDRESS: {
        "zh_display": "地址",
        "en_display": "Address",
        "zh_placeholder": "地址",
        "en_placeholder": "Addr",
        "default_enabled": True,
    },
    EntityType.EMAIL: {
        "zh_display": "电子邮件",
        "en_display": "Email",
        "zh_placeholder": "邮箱",
        "en_placeholder": "Email",
        "default_enabled": True,
    },
    EntityType.PHONE: {
        "zh_display": "电话号码",
        "en_display": "Phone Number",
        "zh_placeholder": "电话",
        "en_placeholder": "Phone",
        "default_enabled": True,
    },
    EntityType.CHINESE_ID: {
        "zh_display": "身份证号",
        "en_display": "Chinese ID No.",
        "zh_placeholder": "身份证",
        "en_placeholder": "ID",
        "default_enabled": True,
    },
    EntityType.PASSPORT: {
        "zh_display": "护照号",
        "en_display": "Passport No.",
        "zh_placeholder": "护照",
        "en_placeholder": "Passport",
        "default_enabled": True,
    },
    EntityType.BANK_CARD: {
        "zh_display": "银行卡号",
        "en_display": "Bank Card No.",
        "zh_placeholder": "银行卡",
        "en_placeholder": "BankCard",
        "default_enabled": True,
    },
    EntityType.SOCIAL_CREDIT: {
        "zh_display": "统一社会信用代码",
        "en_display": "Social Credit Code",
        "zh_placeholder": "信用代码",
        "en_placeholder": "CreditCode",
        "default_enabled": True,
    },
    EntityType.URL: {
        "zh_display": "网址/URL",
        "en_display": "URL / Website",
        "zh_placeholder": "网址",
        "en_placeholder": "URL",
        "default_enabled": True,
    },
    EntityType.CUSTOM: {
        "zh_display": "自定义词条",
        "en_display": "Custom Term",
        "zh_placeholder": "自定义",
        "en_placeholder": "Custom",
        "default_enabled": True,
    },
}


@dataclass
class EntityMatch:
    """A single entity occurrence found in text."""
    text: str
    start: int
    end: int
    entity_type: EntityType
    confidence: float = 1.0


@dataclass
class AuditEntry:
    """One replacement event recorded for the audit log."""
    file_name: str
    entity_type: EntityType
    original_text: str
    placeholder: str
    location: str   # e.g. "Page 2", "Sheet 1 – Row 5 Col B", "Paragraph 7"


@dataclass
class ProcessingConfig:
    """Runtime configuration passed to the engine and parsers."""
    enabled_types: Set[EntityType]
    output_dir: str
    placeholder_lang: str = "zh"          # "zh" or "en"
    custom_entities: List[dict] = field(default_factory=list)
    whitelist: List[str] = field(default_factory=list)  # never-replace terms

    def is_enabled(self, entity_type: EntityType) -> bool:
        return entity_type in self.enabled_types
