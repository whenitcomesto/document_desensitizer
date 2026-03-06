"""
HTML report generator for desensitization runs.

Produces a self-contained, styled HTML file alongside the desensitized document.
Language is auto-detected from the source file content.
"""
from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path
from typing import List, Optional

# ── Colour palette (mirrors the app's purple/indigo theme) ───────────────────
_C = {
    "bg":          "#F5F3FF",
    "card":        "#FFFFFF",
    "accent":      "#6366F1",
    "text":        "#1E1B4B",
    "text2":       "#6B7280",
    "border":      "#E9E7FF",
    "header_bg":   "#4C1D95",
    "header_text": "#FFFFFF",
    "row_alt":     "#FAF9FF",
}

# Per-entity-type badge colours
_TYPE_COLORS: dict[str, str] = {
    "person":        "#7C3AED",
    "organization":  "#2563EB",
    "address":       "#059669",
    "email":         "#DC2626",
    "phone":         "#D97706",
    "chinese_id":    "#DB2777",
    "passport":      "#7C3AED",
    "bank_card":     "#0284C7",
    "social_credit": "#EA580C",
    "url":           "#16A34A",
    "custom":        "#9333EA",
}

_TYPE_LABELS_ZH: dict[str, str] = {
    "person":        "人名",
    "organization":  "公司/机构",
    "address":       "地址",
    "email":         "电子邮件",
    "phone":         "电话号码",
    "chinese_id":    "身份证号",
    "passport":      "护照号",
    "bank_card":     "银行卡号",
    "social_credit": "统一社会信用代码",
    "url":           "网址/URL",
    "custom":        "自定义词条",
}

_TYPE_LABELS_EN: dict[str, str] = {
    "person":        "Person Name",
    "organization":  "Organization",
    "address":       "Address",
    "email":         "Email",
    "phone":         "Phone Number",
    "chinese_id":    "Chinese ID No.",
    "passport":      "Passport No.",
    "bank_card":     "Bank Card No.",
    "social_credit": "Social Credit Code",
    "url":           "URL / Website",
    "custom":        "Custom Term",
}

# CJK Unified Ideographs range (covers Simplified + Traditional Chinese)
_CJK_RANGE = ('\u4e00', '\u9fff')


def _detect_lang(source_file: str, entries: List) -> str:
    """
    Auto-detect document language.

    Strategy
    --------
    1. For plain-text formats (.txt, .csv, .md) read a 3 kB sample of the source
       file and measure the CJK character ratio.  If ≥ 10 % → "zh".
    2. Fall back to inspecting the entity original_text values: if ≥ 30 % of
       them contain at least one CJK character → "zh", otherwise → "en".
    """
    def _has_cjk(text: str) -> bool:
        return any(_CJK_RANGE[0] <= ch <= _CJK_RANGE[1] for ch in text)

    # Step 1 — plain-text file sample
    try:
        path = Path(source_file)
        if path.suffix.lower() in ('.txt', '.csv', '.md'):
            sample = path.read_text(encoding='utf-8', errors='ignore')[:3000]
            non_ws = [ch for ch in sample if not ch.isspace()]
            if non_ws:
                cjk_ratio = sum(
                    1 for ch in non_ws if _CJK_RANGE[0] <= ch <= _CJK_RANGE[1]
                ) / len(non_ws)
                return "zh" if cjk_ratio >= 0.10 else "en"
    except Exception:
        pass

    # Step 2 — entity text heuristic
    if not entries:
        return "zh"
    cjk_count = sum(
        1 for e in entries
        if _has_cjk(str(getattr(e, "original_text", "")))
    )
    return "zh" if cjk_count / len(entries) >= 0.30 else "en"


def _etype_str(entry) -> str:
    """Return entity_type as a plain string (handles both enum and raw string)."""
    et = getattr(entry, "entity_type", None)
    if et is None:
        return "custom"
    if hasattr(et, "value"):
        return str(et.value)
    return str(et)


def _type_label(type_str: str, lang: str) -> str:
    table = _TYPE_LABELS_ZH if lang == "zh" else _TYPE_LABELS_EN
    return table.get(type_str, type_str)


def _badge(type_str: str, lang: str) -> str:
    color = _TYPE_COLORS.get(type_str, _C["accent"])
    label = html.escape(_type_label(type_str, lang))
    return (
        f'<span style="background:{color}; color:#fff; padding:2px 9px; '
        f'border-radius:12px; font-size:11px; font-weight:600; '
        f'white-space:nowrap;">{label}</span>'
    )


def generate_report(
    entries: List,
    source_file: str,
    output_path: Path,
    lang: Optional[str] = None,
) -> Path:
    """
    Build a self-contained HTML report and write it to *output_path*.

    Parameters
    ----------
    entries     : list of AuditEntry objects
    source_file : original input file path (str)
    output_path : where to write the .html file
    lang        : "zh" or "en".  Pass None (default) to auto-detect from the
                  source file content.

    Returns the written *output_path*.
    """
    if lang is None:
        lang = _detect_lang(source_file, entries)

    now   = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    fname = Path(source_file).name
    total = len(entries)

    # ── Localised strings ──────────────────────────────────────────────────────
    if lang == "zh":
        title       = "脱敏处理报告"
        lbl_file    = "原文件"
        lbl_time    = "生成时间"
        lbl_total   = "总替换次数"
        lbl_mapping = "替换映射详情"
        lbl_no      = "#"
        lbl_orig    = "原始文本"
        lbl_ph      = "替换为"
        lbl_type    = "实体类型"
        lbl_loc     = "位置"
        sep         = "："
    else:
        title       = "Anonymization Report"
        lbl_file    = "Source File"
        lbl_time    = "Generated"
        lbl_total   = "Total Replacements"
        lbl_mapping = "Replacement Mapping"
        lbl_no      = "#"
        lbl_orig    = "Original Text"
        lbl_ph      = "Replaced With"
        lbl_type    = "Entity Type"
        lbl_loc     = "Location"
        sep         = ": "

    # ── Table rows ────────────────────────────────────────────────────────────
    rows_html = ""
    for i, entry in enumerate(entries, 1):
        type_str = _etype_str(entry)
        orig     = html.escape(str(getattr(entry, "original_text", "")))
        ph       = html.escape(str(getattr(entry, "placeholder",    "")))
        loc      = html.escape(str(getattr(entry, "location",       "")))
        badge    = _badge(type_str, lang)
        ph_color = _TYPE_COLORS.get(type_str, _C["accent"])
        row_bg   = _C["row_alt"] if i % 2 == 0 else _C["card"]
        rows_html += (
            f'<tr style="background:{row_bg};">'
            f'<td style="padding:9px 14px; text-align:center; '
            f'    color:{_C["text2"]}; font-size:12px;">{i}</td>'
            f'<td style="padding:9px 14px; font-weight:600; font-size:14px;">{orig}</td>'
            f'<td style="padding:9px 14px;">'
            f'  <span style="background:{ph_color}18; color:{ph_color}; padding:3px 11px; '
            f'  border-radius:20px; font-weight:600; font-size:13px;">{ph}</span>'
            f'</td>'
            f'<td style="padding:9px 14px;">{badge}</td>'
            f'<td style="padding:9px 14px; color:{_C["text2"]}; font-size:12px;">{loc}</td>'
            f'</tr>\n'
        )

    # ── Full HTML document ─────────────────────────────────────────────────────
    doc = f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(title)} — {html.escape(fname)}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: -apple-system, "Segoe UI", "PingFang SC", "Noto Sans CJK SC",
                 Arial, sans-serif;
    background: {_C['bg']}; color: {_C['text']}; padding: 32px;
  }}
  .container {{ max-width: 1100px; margin: 0 auto; }}
  .header-card {{
    background: linear-gradient(135deg, {_C['header_bg']} 0%, #6366F1 100%);
    border-radius: 16px; padding: 28px 36px; color: {_C['header_text']};
    margin-bottom: 28px; box-shadow: 0 4px 24px rgba(99,102,241,0.20);
  }}
  .header-card h1 {{ font-size: 24px; font-weight: 800; margin-bottom: 14px; }}
  .header-meta {{
    display: flex; flex-wrap: wrap; gap: 24px;
    font-size: 13px; opacity: 0.90;
  }}
  .header-meta span b {{ font-weight: 700; }}
  .total-badge {{
    display: inline-block; background: rgba(255,255,255,0.25);
    border-radius: 24px; padding: 3px 14px;
    font-size: 15px; font-weight: 700; margin-left: 8px;
    border: 1px solid rgba(255,255,255,0.4);
  }}
  .section-card {{
    background: {_C['card']}; border: 1px solid {_C['border']};
    border-radius: 14px; padding: 24px 28px; margin-bottom: 22px;
    box-shadow: 0 1px 6px rgba(99,102,241,0.06);
  }}
  .section-title {{
    font-size: 15px; font-weight: 700; color: {_C['text']};
    margin-bottom: 18px; padding-bottom: 12px;
    border-bottom: 2px solid {_C['border']};
    display: flex; align-items: center; gap: 8px;
  }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  thead tr {{
    background: linear-gradient(90deg, {_C['header_bg']}, #6366F1);
  }}
  thead th {{
    padding: 12px 14px; text-align: left; color: #fff;
    font-size: 12px; font-weight: 600; letter-spacing: 0.4px;
  }}
  tbody tr:hover {{ background: #EDE9FE !important; }}
  tbody tr {{ transition: background 0.1s; }}
  td {{ border-bottom: 1px solid {_C['border']}; }}
  .footer {{
    text-align: center; color: {_C['text2']}; font-size: 12px;
    margin-top: 32px; padding-top: 16px;
    border-top: 1px solid {_C['border']};
  }}
</style>
</head>
<body>
<div class="container">

  <!-- Header -->
  <div class="header-card">
    <h1>🔒 {html.escape(title)}</h1>
    <div class="header-meta">
      <span><b>{html.escape(lbl_file)}{sep}</b>{html.escape(fname)}</span>
      <span><b>{html.escape(lbl_time)}{sep}</b>{now}</span>
      <span>
        <b>{html.escape(lbl_total)}{sep}</b>
        <span class="total-badge">{total}</span>
      </span>
    </div>
  </div>

  <!-- Mapping table -->
  <div class="section-card">
    <div class="section-title">📋 {html.escape(lbl_mapping)}</div>
    <table>
      <thead>
        <tr>
          <th style="width:44px">{html.escape(lbl_no)}</th>
          <th>{html.escape(lbl_orig)}</th>
          <th>{html.escape(lbl_ph)}</th>
          <th>{html.escape(lbl_type)}</th>
          <th>{html.escape(lbl_loc)}</th>
        </tr>
      </thead>
      <tbody>
        {rows_html}
      </tbody>
    </table>
  </div>

  <div class="footer">
    Document Desensitizer &nbsp;·&nbsp; {now}
  </div>

</div>
</body>
</html>"""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(doc, encoding="utf-8")
    return output_path
