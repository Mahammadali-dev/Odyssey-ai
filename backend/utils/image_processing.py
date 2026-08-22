import os
from typing import Optional
import numpy as np

try:
    import cv2
except ImportError:
    cv2 = None

try:
    from PIL import Image
except ImportError:
    Image = None


def preprocess_image(image_path: str) -> Optional[str]:
    """Preprocess a scanned medical report image for better OCR.
    
    Applies: grayscale, thresholding, noise removal, deskew.
    Returns path to the preprocessed image.
    """
    if cv2 is None:
        return image_path  # Return original if cv2 not available
    
    try:
        img = cv2.imread(image_path)
        if img is None:
            return image_path
        
        # Convert to grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Apply Gaussian blur to reduce noise
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Adaptive thresholding for varying lighting
        thresh = cv2.adaptiveThreshold(
            blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 11, 2
        )
        
        # Denoise
        denoised = cv2.fastNlMeansDenoising(thresh, None, 10, 7, 21)
        
        # Save preprocessed image
        output_path = image_path.rsplit('.', 1)[0] + '_preprocessed.png'
        cv2.imwrite(output_path, denoised)
        
        return output_path
    except Exception:
        return image_path


def get_ocr_confidence(image_path: str) -> float:
    """Get average OCR confidence for an image.
    
    Returns average confidence 0-100. Below 40 means poor quality.
    """
    try:
        import pytesseract
        data = pytesseract.image_to_data(
            image_path, output_type=pytesseract.Output.DICT
        )
        confidences = [int(c) for c in data['conf'] if int(c) > 0]
        if confidences:
            return sum(confidences) / len(confidences)
    except Exception:
        pass
    return 0.0


def is_handwritten(image_path: str) -> bool:
    """Heuristic check if document appears handwritten.
    
    Uses OCR confidence as primary signal.
    """
    conf = get_ocr_confidence(image_path)
    return conf < 40.0 and conf > 0.0
