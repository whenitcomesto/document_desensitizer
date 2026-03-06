# 文档脱敏工具 / Document Desensitizer

本地运行、完全离线的文档隐私脱敏桌面应用。
A fully offline, locally-run desktop tool for document desensitization.

---

## 功能 / Features

| 功能 | 说明 |
|------|------|
| 多格式支持 | PDF (可编辑)、Word (.docx)、Excel (.xlsx)、PowerPoint (.pptx)、纯文本 |
| 多类型脱敏 | 人名、公司名、地址、邮箱、电话、身份证、护照、银行卡、信用代码、URL |
| 一致性替换 | 同一文档内相同实体使用相同编号占位符（如 `[姓名-1]`） |
| 自定义词库 | 添加特定词条强制脱敏 |
| 审计日志 | 完整记录所有替换，支持导出 CSV |
| 中英双语 | 界面与占位符语言可随时切换 |
| 完全离线 | 数据不出本地电脑 |

---

## 快速开始 / Quick Start

### 1. 安装依赖 Install dependencies

```bash
pip install -r requirements.txt
```

### 2. （推荐）安装 AI 识别模型 Install AI NER models（一次性，需联网）

```bash
python setup_models.py
```

> 不安装模型也能运行，此时仅使用正则规则识别结构化 PII（邮箱、电话、证件号等）。
> 安装模型后，可额外识别人名、公司名、地址。

### 3. 启动应用 Launch app

```bash
python main.py
```

---

## 打包为独立应用 / Package as Standalone App

```bash
pip install pyinstaller
pyinstaller build_app.spec
```

- **Windows**：`dist/DocumentDesensitizer/DocumentDesensitizer.exe`
- **macOS**：`dist/DocumentDesensitizer.app`

> 建议先运行 `setup_models.py` 再打包，以便将 AI 模型一并打入安装包。

---

## 项目结构 / Project Structure

```
document_desensitizer/
├── main.py                    # 入口
├── requirements.txt
├── setup_models.py            # 一次性 AI 模型下载脚本
├── build_app.spec             # PyInstaller 打包配置
│
├── core/
│   ├── entities.py            # 实体类型定义、数据类
│   ├── recognizers.py         # 识别器（NER + 正则 + 自定义）
│   └── engine.py              # 脱敏引擎（一致性替换、审计）
│
├── parsers/
│   ├── pdf_parser.py          # PDF 解析器
│   ├── word_parser.py         # Word 解析器
│   ├── excel_parser.py        # Excel 解析器
│   ├── ppt_parser.py          # PowerPoint 解析器
│   └── text_parser.py         # 纯文本解析器
│
├── ui/
│   ├── i18n.py                # 双语翻译系统
│   ├── styles.py              # QSS 样式表
│   ├── main_window.py         # 主窗口
│   ├── audit_widget.py        # 审计日志页
│   └── custom_entities_dialog.py  # 自定义词库页
│
└── data/
    └── custom_entities.json   # 用户自定义词条（持久化）
```

---

## 脱敏类型与占位符 / Entity Types & Placeholders

| 类型 | 中文占位符 | 英文占位符 |
|------|-----------|-----------|
| 人名 | `[姓名-1]` | `[Name-1]` |
| 公司/机构名 | `[公司名-1]` | `[Org-1]` |
| 地址 | `[地址-1]` | `[Addr-1]` |
| 电子邮件 | `[邮箱-1]` | `[Email-1]` |
| 电话号码 | `[电话-1]` | `[Phone-1]` |
| 身份证号 | `[身份证-1]` | `[ID-1]` |
| 护照号 | `[护照-1]` | `[Passport-1]` |
| 银行卡号 | `[银行卡-1]` | `[BankCard-1]` |
| 统一社会信用代码 | `[信用代码-1]` | `[CreditCode-1]` |
| 网址/URL | `[网址-1]` | `[URL-1]` |
| 自定义词条 | `[自定义-1]` | `[Custom-1]` |

---

## 注意事项 / Notes

1. **AI 模型准确率**：中文 NER 模型识别准确率约 85–92%，建议处理后人工复核。
2. **PDF 字体**：PDF 替换文本会使用标准字体（Helvetica），原文字体样式可能略有变化。
3. **扫描版 PDF**：当前版本不支持，仅处理可编辑 PDF。
4. **审计日志**：完整记录所有替换内容，请注意日志文件本身也包含敏感信息，请妥善保管。
