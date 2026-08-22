import os, sys, re, json
from pathlib import Path
from typing import Dict, List, Optional, Any

try:
    from ..parser.base_parser import BaseParser
except ImportError:
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from services.parser.base_parser import BaseParser

DATA_DIR = Path(__file__).parent.parent.parent / 'data'

class GeneticsParser(BaseParser):
    def __init__(self):
        super().__init__()
        self.genetic_variants = {}
        try:
            gen_file = DATA_DIR / 'genetic_variants.json'
            if gen_file.exists():
                with open(gen_file, 'r', encoding='utf-8') as f:
                    self.genetic_variants = json.load(f)
        except Exception:
            pass

    def parse(self, file_path: str, extracted_text: str = None) -> dict:
        if extracted_text is None:
            extracted_text = self.extract_text_from_file(file_path)
            
        variants = []
        genes_tested_negative = []
        
        # Find gene names in text
        found_genes = []
        for gene in self.genetic_variants.keys():
            if re.search(rf'\b{re.escape(gene)}\b', extracted_text):
                found_genes.append(gene)
                
        text_lower = extracted_text.lower()
        
        # Check for negative results first
        is_negative_report = bool(re.search(
            r'(no pathogenic variant|no variant.{0,20}identified|negative result|no clinically significant)',
            text_lower
        ))
                
        for gene in found_genes:
            gene_info = self.genetic_variants.get(gene, {})
            
            # If the whole report is negative, mark gene as tested negative
            if is_negative_report:
                genes_tested_negative.append(gene)
                continue
            
            # Find classification near gene mention
            classification = self._find_classification(text_lower)
                    
            # Find zygosity
            zygosity = self._find_zygosity(text_lower)
            
            # Find all variant notations in the text
            gene_variants = self._find_variants(extracted_text)
            
            # Determine if diagnostic
            is_diag = self._is_diagnostic(classification, zygosity, gene_info)
            
            # Get disease info from the KB
            disease_name = gene_info.get("disease", "unknown")
            orpha_code = gene_info.get("orpha_code", "unknown")
            
            if gene_variants:
                for var in gene_variants:
                    variants.append({
                        "gene": gene,
                        "variant": var,
                        "classification": classification,
                        "zygosity": zygosity,
                        "disease_match": disease_name,
                        "orpha_code": orpha_code,
                        "is_diagnostic": is_diag
                    })
            else:
                variants.append({
                    "gene": gene,
                    "variant": "unknown",
                    "classification": classification,
                    "zygosity": zygosity,
                    "disease_match": disease_name,
                    "orpha_code": orpha_code,
                    "is_diagnostic": is_diag
                })
                
        findings = {
            "variants": variants,
            "genes_tested_negative": list(set(genes_tested_negative))
        }
        
        confidence = 0.95
        doc_date = self.extract_date(extracted_text)
        
        return self._build_result(
            document_type="genetic_report",
            findings=findings,
            clinical_observations=[],
            raw_text=extracted_text,
            confidence=confidence,
            warnings=[],
            document_date=doc_date
        )

    def _find_classification(self, text_lower: str) -> str:
        """Find variant classification in text."""
        # Order matters: check 'likely pathogenic' before 'pathogenic'
        class_patterns = [
            ("likely pathogenic", "likely_pathogenic"),
            ("pathogenic", "pathogenic"),
            ("variant of uncertain significance", "VUS"),
            ("vus", "VUS"),
            ("likely benign", "likely_benign"),
            ("benign", "benign"),
        ]
        for pattern, label in class_patterns:
            if pattern in text_lower:
                return label
        return "unknown"

    def _find_zygosity(self, text_lower: str) -> str:
        """Find zygosity in text."""
        # Check compound het first (more specific)
        if "compound heterozygous" in text_lower or "compound het" in text_lower:
            return "compound_heterozygous"
        if "homozygous" in text_lower:
            return "homozygous"
        if "hemizygous" in text_lower:
            return "hemizygous"
        if "heterozygous" in text_lower:
            return "heterozygous"
        return "unknown"

    def _find_variants(self, text: str) -> list:
        """Find all variant notations in text."""
        variants = []
        # Protein notation: p.His1069Gln, p.Arg778Leu etc.
        p_matches = re.findall(r'p\.([A-Z][a-z]{2}\d+[A-Z][a-z]{2})', text)
        for m in p_matches:
            variants.append(f"p.{m}")
        
        # Also try: p.Xxx123Xxx format
        if not p_matches:
            p_matches2 = re.findall(r'(p\.[A-Za-z]+\d+[A-Za-z]+)', text)
            variants.extend(p_matches2)
        
        # Coding notation: c.3207C>A
        c_matches = re.findall(r'(c\.\d+[A-Za-z>]+[A-Za-z]*)', text)
        # Don't add coding variants as separate entries since protein is preferred
        
        return list(set(variants)) if variants else []

    def _is_diagnostic(self, classification: str, zygosity: str, gene_info: dict) -> bool:
        """Determine if the variant finding is diagnostic for the disease."""
        if classification not in ("pathogenic", "likely_pathogenic"):
            return False
        
        inheritance = gene_info.get("inheritance", "")
        threshold = gene_info.get("diagnostic_threshold", "")
        
        # Autosomal recessive: need biallelic (homozygous or compound het)
        if "recessive" in inheritance:
            if zygosity in ("homozygous", "compound_heterozygous"):
                return True
            # Single heterozygous pathogenic in recessive = carrier, not diagnostic
            # BUT if the report says "compound heterozygous" anywhere, treat as diagnostic
            return False
        
        # X-linked: hemizygous in males is diagnostic
        if "x-linked" in inheritance.lower():
            if zygosity in ("hemizygous", "homozygous"):
                return True
            return False
        
        # Autosomal dominant: single heterozygous pathogenic is diagnostic
        if "dominant" in inheritance:
            return True
        
        # Default: if pathogenic, consider diagnostic
        return True
