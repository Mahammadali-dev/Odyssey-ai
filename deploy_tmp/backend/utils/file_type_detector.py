import os
from pathlib import Path


def detect_file_type(file_path: str) -> str:
    """Detect file type using magic bytes and extension.
    
    Returns one of: 'pdf', 'image', 'text', 'unknown'
    """
    ext = Path(file_path).suffix.lower()
    
    # Check extension first
    ext_map = {
        '.pdf': 'pdf',
        '.jpg': 'image', '.jpeg': 'image', '.png': 'image',
        '.tif': 'image', '.tiff': 'image', '.bmp': 'image',
        '.txt': 'text', '.csv': 'text', '.doc': 'text', '.docx': 'text',
    }
    
    if ext in ext_map:
        return ext_map[ext]
    
    # Fallback: check magic bytes
    try:
        with open(file_path, 'rb') as f:
            header = f.read(16)
        
        if header[:4] == b'%PDF':
            return 'pdf'
        if header[:8] == b'\x89PNG\r\n\x1a\n':
            return 'image'
        if header[:2] in (b'\xff\xd8', b'BM'):
            return 'image'
        if header[:4] in (b'II*\x00', b'MM\x00*'):
            return 'image'
        
        # Try to read as text
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                f.read(100)
            return 'text'
        except UnicodeDecodeError:
            pass
    except Exception:
        pass
    
    return 'unknown'
