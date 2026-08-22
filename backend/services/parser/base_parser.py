import os, sys, re, json
from pathlib import Path
from typing import Dict, List, Optional, Any

try:
    import pdfplumber
except ImportError:
    pdfplumber = None

try:
    import pytesseract
except ImportError:
    pytesseract = None

try:
    from ...utils.date_extractor import extract_date as _extract_date
    from ...utils.image_processing import preprocess_image
except ImportError:
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    try:
        from utils.date_extractor import extract_date as _extract_date
        from utils.image_processing import preprocess_image
    except ImportError:
        def _extract_date(text: str) -> Optional[str]:
            return None
        def preprocess_image(image_path: str) -> str:
            return image_path

DATA_DIR = Path(__file__).parent.parent.parent / 'data'

class BaseParser:
    def extract_text_from_file(self, file_path: str) -> str:
        ext = os.path.splitext(file_path)[1].lower()
        if ext == '.pdf':
            if not pdfplumber:
                raise ImportError("pdfplumber is required to parse PDF files.")
            text = ""
            try:
                with pdfplumber.open(file_path) as pdf:
                    for page in pdf.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text += page_text + "\n"
            except Exception as e:
                pass
            return text
        elif ext in ['.jpg', '.jpeg', '.png', '.bmp', '.tiff']:
            if not pytesseract:
                raise ImportError("pytesseract is required to parse image files.")
            try:
                from PIL import Image
                processed_image_path = preprocess_image(file_path)
                image = Image.open(processed_image_path)
                text = pytesseract.image_to_string(image)
                return text
            except Exception as e:
                pass
            return ""
        else:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    return f.read()
            except Exception:
                return ""

    def extract_date(self, text: str) -> Optional[str]:
        return _extract_date(text)

    def parse(self, file_path: str, extracted_text: str = None) -> dict:
        raise NotImplementedError("Subclasses must implement parse method")

    def _build_result(self, document_type: str, findings: dict, clinical_observations: list, raw_text: str, confidence: float, warnings: list, document_date: Optional[str]) -> dict:
        return {
            "document_type": document_type,
            "document_date": document_date,
            "findings": findings,
            "clinical_observations": clinical_observations,
            "raw_text": raw_text,
            "confidence": confidence,
            "warnings": warnings
        }
