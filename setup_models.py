"""
One-time setup: downloads spaCy NER models for Chinese and English.
Run this script ONCE (requires internet). After that the app runs fully offline.

Usage:
    python setup_models.py
"""
import sys
import subprocess


MODELS = [
    ("zh_core_web_lg", "Chinese NER model (~600 MB)"),
    ("en_core_web_lg", "English NER model (~600 MB)"),
]

FALLBACK_MODELS = [
    ("zh_core_web_md", "Chinese NER model medium (~50 MB)"),
    ("en_core_web_md", "English NER model medium (~50 MB)"),
]


def download_model(model_name: str) -> bool:
    print(f"  Downloading {model_name} …")
    result = subprocess.run(
        [sys.executable, "-m", "spacy", "download", model_name],
        capture_output=False,
    )
    return result.returncode == 0


def check_model(model_name: str) -> bool:
    try:
        import spacy
        spacy.load(model_name)
        return True
    except (OSError, ImportError):
        return False


def main():
    print("=" * 60)
    print("Document Desensitizer — AI Model Setup")
    print("=" * 60)

    try:
        import spacy
        print(f"spaCy version: {spacy.__version__}\n")
    except ImportError:
        print("ERROR: spaCy is not installed.")
        print("Please run:  pip install spacy")
        sys.exit(1)

    all_ok = True
    for (model, desc), (fallback, fallback_desc) in zip(MODELS, FALLBACK_MODELS):
        print(f"• {desc}")
        if check_model(model):
            print(f"  ✓ Already installed: {model}")
            continue
        if check_model(fallback):
            print(f"  ✓ Already installed (medium): {fallback}")
            continue

        # Try large first, then medium
        ok = download_model(model)
        if not ok:
            print(f"  ⚠ Large model failed, trying medium: {fallback}")
            ok = download_model(fallback)
        if ok:
            print(f"  ✓ Installed successfully.")
        else:
            print(f"  ✗ Installation failed – check your internet connection.")
            all_ok = False

    print()
    if all_ok:
        print("✓ All models ready. The app now works fully offline.")
    else:
        print("⚠ Some models could not be installed.")
        print("  The app will still work using rule-based detection only.")


if __name__ == "__main__":
    main()
