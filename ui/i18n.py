"""
Bilingual (Chinese / English) translation system.
Usage:
    from ui.i18n import tr, set_language
    set_language("zh")   # or "en"
    label.setText(tr("start_button"))
"""

_current_lang: str = "zh"

TRANSLATIONS: dict = {
    # ── App-wide ──────────────────────────────────────────────────────────────
    "app_title": {
        "zh": "文档脱敏工具",
        "en": "Document Desensitizer",
    },
    "lang_toggle": {
        "zh": "English",
        "en": "中文",
    },

    # ── Tabs ──────────────────────────────────────────────────────────────────
    "tab_process": {
        "zh": "文件处理",
        "en": "File Processing",
    },
    "tab_audit": {
        "zh": "审计日志",
        "en": "Audit Log",
    },
    "tab_custom": {
        "zh": "自定义词库",
        "en": "Custom Entities",
    },

    # ── File list panel ───────────────────────────────────────────────────────
    "drop_hint": {
        "zh": "将文件或文件夹拖拽至此处\n或点击下方按钮添加",
        "en": "Drop files or folders here\nor use the buttons below",
    },
    "btn_add_files": {
        "zh": "添加文件",
        "en": "Add Files",
    },
    "btn_add_folder": {
        "zh": "添加文件夹",
        "en": "Add Folder",
    },
    "btn_remove": {
        "zh": "移除选中",
        "en": "Remove Selected",
    },
    "btn_clear_all": {
        "zh": "清空列表",
        "en": "Clear All",
    },
    "col_filename": {
        "zh": "文件名",
        "en": "File Name",
    },
    "col_type": {
        "zh": "类型",
        "en": "Type",
    },
    "col_size": {
        "zh": "大小",
        "en": "Size",
    },
    "col_status": {
        "zh": "状态",
        "en": "Status",
    },
    "status_pending": {
        "zh": "待处理",
        "en": "Pending",
    },
    "status_processing": {
        "zh": "处理中…",
        "en": "Processing…",
    },
    "status_done": {
        "zh": "✓ 完成",
        "en": "✓ Done",
    },
    "status_error": {
        "zh": "✗ 错误",
        "en": "✗ Error",
    },

    # ── Settings panel ────────────────────────────────────────────────────────
    "section_entity_types": {
        "zh": "脱敏类型",
        "en": "Entity Types",
    },
    "section_output": {
        "zh": "输出设置",
        "en": "Output Settings",
    },
    "label_output_folder": {
        "zh": "输出文件夹：",
        "en": "Output Folder:",
    },
    "btn_browse": {
        "zh": "选择…",
        "en": "Browse…",
    },
    "label_placeholder_lang": {
        "zh": "占位符语言：",
        "en": "Placeholder Language:",
    },
    "placeholder_lang_zh": {
        "zh": "中文  [姓名-1]",
        "en": "Chinese  [姓名-1]",
    },
    "placeholder_lang_en": {
        "zh": "英文  [Name-1]",
        "en": "English  [Name-1]",
    },
    "section_spacy": {
        "zh": "AI 识别引擎",
        "en": "AI Recognition Engine",
    },
    "spacy_installed": {
        "zh": "✓ AI模型已就绪（人名/机构/地址识别增强）",
        "en": "✓ AI models ready (enhanced name / org / address detection)",
    },
    "spacy_missing": {
        "zh": "⚠ AI模型未安装，仅使用规则识别\n点击下方按钮一次性联网安装（之后完全离线）",
        "en": "⚠ AI models not installed – rule-based detection only\nClick below to install once (offline afterwards)",
    },
    "btn_install_models": {
        "zh": "安装 AI 识别模型",
        "en": "Install AI Models",
    },

    # ── Process controls ──────────────────────────────────────────────────────
    "btn_start": {
        "zh": "开始脱敏处理",
        "en": "Start Desensitization",
    },
    "btn_stop": {
        "zh": "停止",
        "en": "Stop",
    },
    "progress_idle": {
        "zh": "就绪",
        "en": "Ready",
    },
    "progress_running": {
        "zh": "正在处理 {current}/{total}：{name}",
        "en": "Processing {current}/{total}: {name}",
    },
    "progress_done": {
        "zh": "处理完成：{total} 个文件，共替换 {count} 处敏感信息",
        "en": "Done: {total} file(s) processed, {count} replacement(s) made",
    },
    "progress_stopped": {
        "zh": "已停止",
        "en": "Stopped",
    },

    # ── Dialogs ───────────────────────────────────────────────────────────────
    "dialog_add_files_title": {
        "zh": "选择文件",
        "en": "Select Files",
    },
    "dialog_add_files_filter": {
        "zh": "支持的文档 (*.pdf *.docx *.doc *.xlsx *.xls *.pptx *.ppt *.txt *.csv *.md);;所有文件 (*)",
        "en": "Supported Documents (*.pdf *.docx *.doc *.xlsx *.xls *.pptx *.ppt *.txt *.csv *.md);;All Files (*)",
    },
    "dialog_output_title": {
        "zh": "选择输出文件夹",
        "en": "Select Output Folder",
    },
    "dialog_no_files": {
        "zh": "请先添加需要处理的文件。",
        "en": "Please add files to process first.",
    },
    "dialog_no_types": {
        "zh": "请至少勾选一种脱敏类型。",
        "en": "Please select at least one entity type.",
    },
    "dialog_error_title": {
        "zh": "处理错误",
        "en": "Processing Error",
    },
    "dialog_install_title": {
        "zh": "安装 AI 模型",
        "en": "Install AI Models",
    },
    "dialog_install_msg": {
        "zh": (
            "将运行以下命令（需要联网）：\n\n"
            "  python -m spacy download zh_core_web_lg\n"
            "  python -m spacy download en_core_web_lg\n\n"
            "下载约 800 MB，安装后程序完全离线使用。\n是否继续？"
        ),
        "en": (
            "The following commands will run (requires internet):\n\n"
            "  python -m spacy download zh_core_web_lg\n"
            "  python -m spacy download en_core_web_lg\n\n"
            "Downloads ~800 MB. After installation the app works fully offline.\n"
            "Continue?"
        ),
    },
    "dialog_warn_title": {
        "zh": "提示",
        "en": "Notice",
    },
    "dialog_overwrite_confirm": {
        "zh": "输出文件夹与来源相同，脱敏后的文件将覆盖原文件。是否继续？",
        "en": "Output folder is the same as source. Desensitized files will overwrite originals. Continue?",
    },

    # ── Audit log ─────────────────────────────────────────────────────────────
    "audit_col_file": {
        "zh": "文件名",
        "en": "File Name",
    },
    "audit_col_type": {
        "zh": "实体类型",
        "en": "Entity Type",
    },
    "audit_col_original": {
        "zh": "原始内容",
        "en": "Original Text",
    },
    "audit_col_placeholder": {
        "zh": "替换为",
        "en": "Replaced With",
    },
    "audit_col_location": {
        "zh": "位置",
        "en": "Location",
    },
    "audit_empty_title": {
        "zh": "暂无审计记录",
        "en": "No audit records yet",
    },
    "audit_empty": {
        "zh": "处理文件后，所有替换记录将显示在此处。",
        "en": "All replacement records will appear here after processing files.",
    },
    "btn_export_csv": {
        "zh": "导出 CSV",
        "en": "Export CSV",
    },
    "btn_clear_log": {
        "zh": "清空日志",
        "en": "Clear Log",
    },
    "export_csv_title": {
        "zh": "保存审计日志",
        "en": "Save Audit Log",
    },
    "export_csv_filter": {
        "zh": "CSV 文件 (*.csv);;所有文件 (*)",
        "en": "CSV Files (*.csv);;All Files (*)",
    },
    "audit_summary": {
        "zh": "共 {count} 条替换记录，涉及 {files} 个文件",
        "en": "{count} replacement(s) across {files} file(s)",
    },

    # ── Custom entities ───────────────────────────────────────────────────────
    "custom_hint": {
        "zh": "添加需要强制脱敏的特定词条（如特定公司名、品牌名、人名等）",
        "en": "Add specific terms to always mask (e.g. company names, brand names, person names)",
    },
    "custom_col_text": {
        "zh": "词条",
        "en": "Term",
    },
    "custom_col_type": {
        "zh": "类型",
        "en": "Type",
    },
    "custom_placeholder_text": {
        "zh": "输入词条…",
        "en": "Enter term…",
    },
    "btn_add_term": {
        "zh": "添加",
        "en": "Add",
    },
    "btn_delete_term": {
        "zh": "删除选中",
        "en": "Delete Selected",
    },
    "btn_save_terms": {
        "zh": "保存",
        "en": "Save",
    },
    "custom_saved": {
        "zh": "✓ 自定义词库已保存",
        "en": "✓ Custom entity list saved",
    },
    "custom_empty_warn": {
        "zh": "请输入词条内容。",
        "en": "Please enter a term.",
    },

    # ── Entity type display names (mirrors ENTITY_CONFIG) ────────────────────
    "etype_person":        {"zh": "人名",               "en": "Person Name"},
    "etype_organization":  {"zh": "公司/机构名",         "en": "Organization"},
    "etype_address":       {"zh": "地址",               "en": "Address"},
    "etype_email":         {"zh": "电子邮件",            "en": "Email"},
    "etype_phone":         {"zh": "电话号码",            "en": "Phone Number"},
    "etype_chinese_id":    {"zh": "身份证号",            "en": "Chinese ID No."},
    "etype_passport":      {"zh": "护照号",              "en": "Passport No."},
    "etype_bank_card":     {"zh": "银行卡号",            "en": "Bank Card No."},
    "etype_social_credit": {"zh": "统一社会信用代码",    "en": "Social Credit Code"},
    "etype_url":           {"zh": "网址/URL",            "en": "URL / Website"},
    "etype_custom":        {"zh": "自定义词条",          "en": "Custom Term"},
}

# Map EntityType value → translation key
ENTITY_TYPE_KEYS = {
    "person":        "etype_person",
    "organization":  "etype_organization",
    "address":       "etype_address",
    "email":         "etype_email",
    "phone":         "etype_phone",
    "chinese_id":    "etype_chinese_id",
    "passport":      "etype_passport",
    "bank_card":     "etype_bank_card",
    "social_credit": "etype_social_credit",
    "url":           "etype_url",
    "custom":        "etype_custom",
}

# ── Append review-mode strings to TRANSLATIONS ────────────────────────────────
TRANSLATIONS.update({
    "btn_review_mode": {
        "zh": "👁  人工审核模式",
        "en": "👁  Review Mode",
    },
    "review_title": {
        "zh": "人工审核 — 确认替换方案",
        "en": "Human Review — Confirm Replacements",
    },
    "review_queue_header": {
        "zh": "待审核实体  {done}/{total}",
        "en": "Entities  {done}/{total}",
    },
    "review_occurrences": {
        "zh": "在文档中出现 {n} 次",
        "en": "Appears {n} time(s) across documents",
    },
    "review_context_header": {
        "zh": "上下文预览",
        "en": "Context Preview",
    },
    "review_no_context": {
        "zh": "（无上下文）",
        "en": "(no context available)",
    },
    "review_preset_header": {
        "zh": "快速选择（点击分配命名）",
        "en": "Quick assign a name",
    },
    "review_custom_label": {
        "zh": "自定义替换名称：",
        "en": "Custom name:",
    },
    "review_custom_placeholder": {
        "zh": "例如：甲方、Partner X…",
        "en": "e.g. Party A, Partner X…",
    },
    "review_confirm_custom": {
        "zh": "确认",
        "en": "Set",
    },
    "review_keep_btn": {
        "zh": "保留原文",
        "en": "Do Not Replace",
    },
    "review_keep_label": {
        "zh": "保留",
        "en": "Keep",
    },
    "review_prev": {
        "zh": "← 上一个",
        "en": "← Prev",
    },
    "review_next": {
        "zh": "下一个 →",
        "en": "Next →",
    },
    "review_apply": {
        "zh": "应用替换",
        "en": "Apply Replacements",
    },
    "review_apply_done": {
        "zh": "✓ 全部确认，应用（{done}/{total}）",
        "en": "✓ Apply All ({done}/{total})",
    },
    "scan_progress": {
        "zh": "正在扫描 {current}/{total}：{name}",
        "en": "Scanning {current}/{total}: {name}",
    },
    "scan_done": {
        "zh": "扫描完成，发现 {count} 个待确认实体",
        "en": "Scan complete — {count} entities found",
    },
    "scan_no_entities": {
        "zh": "扫描完成，未发现敏感实体。",
        "en": "Scan complete — no sensitive entities found.",
    },

    # ── Inline review panel additions ─────────────────────────────────────
    "review_back": {
        "zh": "← 返回",
        "en": "← Back",
    },
    "review_cancel": {
        "zh": "取消审核",
        "en": "Cancel Review",
    },
    "review_header_info": {
        "zh": "发现 {count} 个待确认实体",
        "en": "{count} entities found",
    },
    "review_batch_select_all": {
        "zh": "全选",
        "en": "Select All",
    },
    "review_keep_selected": {
        "zh": "保留已选",
        "en": "Keep Selected",
    },
    "review_keep_remaining": {
        "zh": "一键保留其余未决项",
        "en": "Keep All Undecided",
    },
    "review_type_label": {
        "zh": "实体类型：",
        "en": "Entity type:",
    },
    "review_add_type": {
        "zh": "+ 新建分类",
        "en": "+ New type",
    },
    "review_add_type_prompt": {
        "zh": "请输入新分类名称（如：项目方、合作商）",
        "en": "Enter new category name (e.g. Partner, Vendor)",
    },
    "review_context_nav": {
        "zh": "上下文  {idx}/{total}",
        "en": "Context  {idx}/{total}",
    },
    "review_ctx_sel_hint": {
        "zh": "在上方选中文字后点击按钮可修正识别范围",
        "en": "Select text above then click to correct the entity range",
    },
    "review_use_selection": {
        "zh": "使用选中文字",
        "en": "Use Selection",
    },
    "review_auto_advance": {
        "zh": "确认后自动跳转下一项",
        "en": "Auto-advance after action",
    },
    "review_apply_n": {
        "zh": "应用替换  {done}/{total}",
        "en": "Apply  {done}/{total}",
    },

    # ── Custom entities tab additions ──────────────────────────────────────
    "custom_replace_title": {
        "zh": "自定义替换词库",
        "en": "Custom Terms to Replace",
    },
    "whitelist_section": {
        "zh": "白名单（永不替换）",
        "en": "Whitelist — Never Replace",
    },
    "whitelist_hint": {
        "zh": "在人工审核模式中标记「保留原文」的词条会自动加入此列表，下次处理时自动跳过。",
        "en": "Terms marked 'Keep original' in review mode are added here automatically and skipped in future processing.",
    },
    "whitelist_col_text": {
        "zh": "词条",
        "en": "Term",
    },
    "btn_remove_whitelist": {
        "zh": "移除选中",
        "en": "Remove Selected",
    },
    "btn_clear_whitelist": {
        "zh": "清空白名单",
        "en": "Clear Whitelist",
    },
    "whitelist_clear_confirm": {
        "zh": "确定要清空整个白名单吗？此操作不可撤销。",
        "en": "Clear the entire whitelist? This cannot be undone.",
    },

    # ── Review mode redesign additions ────────────────────────────────
    "review_type_label_short": {
        "zh": "类型",
        "en": "Type",
    },
    "review_submit": {
        "zh": "提交并输出",
        "en": "Submit && Output",   # && renders as literal & in Qt (avoids underline)
    },
    "review_keep_all_remaining": {
        "zh": "全部保留原文",
        "en": "Do Not Replace (All Remaining)",
    },
    "review_clear_decision": {
        "zh": "✕ 取消设置",
        "en": "✕ Clear Decision",
    },
    "review_range_label": {
        "zh": "修正识别范围：",
        "en": "Adjust Range:",
    },
    "review_range_placeholder": {
        "zh": "在上方选中文字后自动填入，可删减",
        "en": "Select text above — auto-fills here, trim as needed",
    },
    "review_range_confirm": {
        "zh": "确认",
        "en": "Confirm",
    },
    "review_range_hint": {
        "zh": "选中文字后自动填充，可删减但不可增加",
        "en": "Auto-fills on selection. You may trim but not extend.",
    },
    "review_file_submitted": {
        "zh": "✓ 已提交输出",
        "en": "✓ Submitted",
    },
    "review_file_tab_done": {
        "zh": "✓ {name}",
        "en": "✓ {name}",
    },
    "review_no_entities": {
        "zh": "（该文件未发现敏感实体）",
        "en": "(No sensitive entities found in this file)",
    },
    "review_ctx_jump_label": {
        "zh": "第",
        "en": "#",
    },
    "review_ctx_jump_of": {
        "zh": "处 / 共",
        "en": "of",
    },
    "review_submit_confirm_title": {
        "zh": "确认提交",
        "en": "Confirm Submit",
    },
    "review_submit_confirm_msg": {
        "zh": "还有 {n} 个实体未设置，将自动保留原文。是否继续？",
        "en": "{n} entities are undecided and will keep original text. Continue?",
    },

    # ── Two-pane context labels ────────────────────────────────────────
    "review_full_doc_label": {
        "zh": "全文预览",
        "en": "Full Document",
    },
    "review_occurrences_label": {
        "zh": "出现位置  ({n} 处)",
        "en": "Occurrences  ({n})",
    },

    # ── Manual entity addition ─────────────────────────────────────────
    "review_add_entity_placeholder": {
        "zh": "手动添加词语…",
        "en": "Add word manually…",
    },
    "review_add_entity_btn": {
        "zh": "添加",
        "en": "Add",
    },
    "review_add_entity_not_found": {
        "zh": "未在文档中找到该词语",
        "en": "Word not found in document",
    },
    "review_add_entity_exists": {
        "zh": "该词语已在列表中",
        "en": "Already in the list",
    },

    # ── Submit progress ───────────────────────────────────────────────────
    "review_processing": {
        "zh": "处理中…",
        "en": "Processing…",
    },
    "review_file_output_done": {
        "zh": "输出完成 ✓",
        "en": "Output complete ✓",
    },
    "review_file_output_error": {
        "zh": "输出失败 ✗",
        "en": "Output failed ✗",
    },
    "review_output_saved_to": {
        "zh": "已保存至：",
        "en": "Saved to:",
    },

    # ── Per-file output folder ────────────────────────────────────────────
    "review_output_folder_label": {
        "zh": "输出到：",
        "en": "Output to:",
    },
    "review_output_folder_default": {
        "zh": "默认（使用全局输出目录）",
        "en": "Default (global output folder)",
    },

    # ── Preview pane ──────────────────────────────────────────────────────
    "review_preview_label": {
        "zh": "脱敏后预览",
        "en": "Desensitized Preview",
    },
    "review_preview_hint": {
        "zh": "实时预览当前决策下的脱敏结果",
        "en": "Live preview with current decisions applied",
    },

    # ── Preset settings tab ───────────────────────────────────────────────
    "tab_settings": {
        "zh": "预设名称",
        "en": "Preset Names",
    },
    "settings_title": {
        "zh": "快速分配名称管理",
        "en": "Manage Quick-Assign Names",
    },
    "settings_hint": {
        "zh": "自定义人工审核时的快速分配名称，按实体类别分组。修改后保存，下次审核即时生效。",
        "en": "Customise the quick-assign slot labels shown during human review, grouped by entity category.",
    },
    "settings_cat_org": {
        "zh": "公司/机构",
        "en": "Organization",
    },
    "settings_cat_person": {
        "zh": "人名",
        "en": "Person",
    },
    "settings_cat_address": {
        "zh": "地址",
        "en": "Address",
    },
    "settings_cat_default": {
        "zh": "其他",
        "en": "Other",
    },
    "settings_col_en": {
        "zh": "英文名称",
        "en": "English Label",
    },
    "settings_col_zh": {
        "zh": "中文名称",
        "en": "Chinese Label",
    },
    "settings_add_row": {
        "zh": "+ 添加行",
        "en": "+ Add Row",
    },
    "settings_remove_row": {
        "zh": "删除选中",
        "en": "Remove Selected",
    },
    "settings_reset": {
        "zh": "恢复默认",
        "en": "Reset to Default",
    },
    "settings_save": {
        "zh": "保存设置",
        "en": "Save Settings",
    },
    "settings_saved": {
        "zh": "✓ 设置已保存",
        "en": "✓ Settings saved",
    },

    # ── Report ────────────────────────────────────────────────────────────
    "report_generated": {
        "zh": "✓ 脱敏报告已生成：",
        "en": "✓ Report generated:",
    },

    # ── Side nav labels ───────────────────────────────────────────────────
    "nav_process": {
        "zh": "文件处理",
        "en": "Files",
    },
    "nav_audit": {
        "zh": "审计日志",
        "en": "Audit",
    },
    "nav_config": {
        "zh": "配置",
        "en": "Config",
    },
    "nav_dark_mode": {
        "zh": "切换深色模式",
        "en": "Toggle dark mode",
    },
    "nav_light_mode": {
        "zh": "切换浅色模式",
        "en": "Toggle light mode",
    },
    "nav_lang_tooltip": {
        "zh": "切换到英文",
        "en": "Switch to Chinese",
    },

    # ── Config page (merged Custom + Preset) ──────────────────────────────
    "config_tab_custom": {
        "zh": "自定义词库",
        "en": "Custom Entities",
    },
    "config_tab_preset": {
        "zh": "预设名称",
        "en": "Preset Names",
    },

    # ── Review Lab ────────────────────────────────────────────────────────
    "lab_tree_label": {
        "zh": "实体列表",
        "en": "Entities",
    },
    "lab_canvas_label": {
        "zh": "文档画布",
        "en": "Document",
    },
    "lab_inspector_label": {
        "zh": "属性面板",
        "en": "Inspector",
    },
    "lab_inspector_empty": {
        "zh": "点击实体查看详情",
        "en": "Click an entity to inspect",
    },
    "lab_occ_count": {
        "zh": "出现 {n} 次",
        "en": "{n} occurrence(s)",
    },
    "lab_decided_count": {
        "zh": "已决定 {done}/{total}",
        "en": "Decided {done}/{total}",
    },

    # ── Canvas split pane labels ───────────────────────────────────────
    "canvas_original_label": {
        "zh": "原文",
        "en": "Original",
    },
    "canvas_preview_label": {
        "zh": "替换预览",
        "en": "Preview",
    },

    # ── Mode bar (Files page) ──────────────────────────────────────────
    "desensitize_mode_btn": {
        "zh": "🔒  脱敏模式",
        "en": "🔒  Desensitize",
    },
    "restore_mode_btn": {
        "zh": "↩️  还原模式",
        "en": "↩️  Restore",
    },

    # ── Restore mode ───────────────────────────────────────────────────
    "restore_title": {
        "zh": "文件还原",
        "en": "File Restore",
    },
    "restore_subtitle": {
        "zh": "将脱敏文件中的占位符还原为原始内容，需配合导出的 mapping 文件使用。",
        "en": "Replace placeholders in a desensitized file with their originals using an exported mapping file.",
    },
    "restore_file_label": {
        "zh": "脱敏后的文件",
        "en": "Desensitized file",
    },
    "restore_mapping_label": {
        "zh": "Mapping 文件 (.json)",
        "en": "Mapping file (.json)",
    },
    "restore_out_label": {
        "zh": "输出到",
        "en": "Output folder",
    },
    "restore_start_btn": {
        "zh": "开始还原",
        "en": "Restore File",
    },
    "restore_running": {
        "zh": "还原中…",
        "en": "Restoring…",
    },
    "restore_done": {
        "zh": "还原完成 ✓  →  {path}",
        "en": "Restored ✓  →  {path}",
    },
    "restore_error": {
        "zh": "还原失败：{msg}",
        "en": "Restore failed: {msg}",
    },
    "restore_no_file": {
        "zh": "请先选择脱敏后的文件",
        "en": "Please select the desensitized file",
    },
    "restore_no_mapping": {
        "zh": "请先选择 mapping JSON 文件",
        "en": "Please select a mapping JSON file",
    },
    "restore_browse": {
        "zh": "浏览…",
        "en": "Browse…",
    },
    "mapping_file_filter": {
        "zh": "Mapping 文件 (*.json)",
        "en": "Mapping files (*.json)",
    },
    "mapping_saved": {
        "zh": "Mapping 已保存：{path}",
        "en": "Mapping saved: {path}",
    },
    "restore_drop_hint": {
        "zh": "将脱敏后的文件拖放到此处，或点击下方浏览",
        "en": "Drop the desensitized file here, or browse below",
    },

    # ── Dashboard ─────────────────────────────────────────────────────────
    "nav_dashboard": {
        "zh": "总览",
        "en": "Dashboard",
    },
    "dash_subtitle": {
        "zh": "本次会话统计",
        "en": "Session overview",
    },
    "dash_files": {
        "zh": "已处理文件",
        "en": "Files Processed",
    },
    "dash_entities": {
        "zh": "识别实体数",
        "en": "Entities Found",
    },
    "dash_replacements": {
        "zh": "替换次数",
        "en": "Replacements",
    },
    "dash_whitelist": {
        "zh": "白名单词条",
        "en": "Whitelist Terms",
    },
    "dash_custom_terms": {
        "zh": "自定义词条",
        "en": "Custom Terms",
    },
    "dash_breakdown": {
        "zh": "实体类型分布",
        "en": "Entity Distribution",
    },
    "dash_recent": {
        "zh": "最近替换记录",
        "en": "Recent Replacements",
    },
    "dash_top_entities": {
        "zh": "高频替换词条",
        "en": "Top Replaced Terms",
    },
    "dash_top_col_rank": {
        "zh": "#",
        "en": "#",
    },
    "dash_top_col_count": {
        "zh": "次数",
        "en": "Count",
    },

    # ── Toast messages ────────────────────────────────────────────────────
    "toast_entities_removed": {
        "zh": "已自动移除 {n} 个被覆盖的实体：{names}",
        "en": "Auto-removed {n} subsumed entity(ies): {names}",
    },
})


def set_language(lang: str):
    global _current_lang
    if lang not in ("zh", "en"):
        raise ValueError(f"Unsupported language: {lang!r}")
    _current_lang = lang


def get_language() -> str:
    return _current_lang


def tr(key: str, **kwargs) -> str:
    """Translate *key* in the current language, optionally formatting with **kwargs."""
    entry = TRANSLATIONS.get(key)
    if entry is None:
        return key
    text = entry.get(_current_lang, entry.get("zh", key))
    if kwargs:
        try:
            text = text.format(**kwargs)
        except KeyError:
            pass
    return text


def tr_entity_type(entity_type_value: str) -> str:
    """Return the localised display name of an EntityType value string."""
    key = ENTITY_TYPE_KEYS.get(entity_type_value, "etype_custom")
    return tr(key)
