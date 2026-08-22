import re
from datetime import datetime
from typing import Optional
from dateutil import parser as dateutil_parser


def extract_date(text: str) -> Optional[str]:
    """Extract the most likely document date from text.
    
    Searches the first 500 characters for common date formats.
    Returns ISO format date string (YYYY-MM-DD) or None.
    """
    if not text:
        return None
    
    search_text = text[:500]
    
    # Common date patterns in medical reports
    patterns = [
        # DD/MM/YYYY or DD-MM-YYYY
        r'(\d{1,2}[/\-]\d{1,2}[/\-]\d{4})',
        # YYYY-MM-DD (ISO)
        r'(\d{4}-\d{2}-\d{2})',
        # Month DD, YYYY
        r'((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4})',
        # DD Month YYYY
        r'(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4})',
        # DD MMM YYYY (e.g., 14 Mar 2021)
        r'(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4})',
        # MMM DD, YYYY
        r'((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4})',
        # Date: or Report Date: prefix patterns
        r'(?:date|report date|collection date|sample date)[:\s]+(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, search_text, re.IGNORECASE)
        if match:
            date_str = match.group(1) if match.lastindex else match.group(0)
            try:
                # Use dateutil for flexible parsing
                # dayfirst=True for DD/MM/YYYY common in Indian reports
                parsed = dateutil_parser.parse(date_str, dayfirst=True, fuzzy=False)
                # Sanity check: date should be between 2000 and 2030
                if 2000 <= parsed.year <= 2030:
                    return parsed.strftime('%Y-%m-%d')
            except (ValueError, OverflowError):
                continue
    
    # Last resort: try dateutil fuzzy parsing on first 200 chars
    try:
        parsed = dateutil_parser.parse(search_text[:200], dayfirst=True, fuzzy=True)
        if 2000 <= parsed.year <= 2030:
            return parsed.strftime('%Y-%m-%d')
    except (ValueError, OverflowError):
        pass
    
    return None
