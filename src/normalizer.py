"""
CSV Normalization module - handles parsing and normalizing product data from CSV.
"""

import csv
import re
from typing import Dict, List, Optional, Tuple, Any
from decimal import Decimal, InvalidOperation


class PackageNormalizer:
    """Normalize package size formats to a standard representation."""
    
    # Common package unit mappings (various formats -> standardized)
    UNIT_MAP = {
        'rxn': 'reaction',
        'reactions': 'reaction',
        'szt': 'sztuka',
        'szta': 'sztuka',
        'op': 'opakowanie',
        'kg': 'kg',
        'ml': 'ml',
        'l': 'litr',
        'g': 'g',
    }
    
    SIZE_PATTERN = re.compile(r'(\d+(?:\.\d+)?)(?:\s*(x|x50|rxn|reactions|szt|szta|op|kg|ml|l|g))?', re.IGNORECASE)
    
    @classmethod
    def normalize(cls, package_str: str) -> Optional[str]:
        """
        Normalize package string to standard format.
        
        Examples:
            'x50' -> '50 szt'
            '50 rxn' -> '50 reaction'
            '100 op' -> '100 opakowanie'
            '1 kg' -> '1 kg'
        """
        if not package_str or package_str.strip() == '-':
            return None
            
        package_str = package_str.strip()
        
        # Handle special cases
        if package_str.lower().startswith('x'):
            number_part = package_str[1:].strip()
            return f"{number_part} szt"
        
        # Try to extract number and unit
        match = cls.SIZE_PATTERN.match(package_str)
        if match:
            number = match.group(1)
            unit = match.group(2) or ''
            
            if not unit:
                # No unit found, return as-is but clean up
                return package_str
            
            # Map unit to standard form
            unit_lower = unit.lower()
            for key, value in cls.UNIT_MAP.items():
                if unit_lower.startswith(key):
                    return f"{number} {value}"
            
            # If no mapping found, keep original
            return package_str
        
        # Fallback - return as-is but clean up commas
        return package_str.replace(',', '.').strip()


class PriceNormalizer:
    """Normalize price formats to standard representation."""
    
    PRICE_PATTERN = re.compile(r'([\d\s,.]+)\s*(PLN|zl)?', re.IGNORECASE)
    
    @classmethod
    def normalize(cls, price_str: str) -> Tuple[Optional[float], Optional[str]]:
        """
        Normalize price string to (numeric_value, currency).
        
        Returns:
            Tuple of (price_numeric, currency) or (None, None) if invalid
        """
        if not price_str or price_str.strip() == '-' or price_str.strip() == '':
            return None, None
        
        price_str = price_str.strip()
        
        # Match pattern and extract number and optional currency
        match = cls.PRICE_PATTERN.match(price_str)
        if not match:
            return None, None
        
        number_str = match.group(1).strip()
        currency = match.group(2) or 'PLN'
        
        # Normalize decimal separator (commas to dots for parsing)
        try:
            # Remove spaces and replace comma with dot
            number_str = number_str.replace(' ', '').replace(',', '.')
            price_numeric = float(number_str)
            return price_numeric, currency.upper()
        except (ValueError, InvalidOperation):
            return None, None


class CategoryNormalizer:
    """Normalize category names to standard forms."""
    
    # Common Polish to English mappings
    PL_EN_CATEGORIES = {
        'odczynniki': 'reagents',
        'odczynnik': 'reagent',
        'chemia laboratoryjna': 'laboratory_chemistry',
        'plastiki lab.': 'lab_plastics',
        'plastik laboratoryjny': 'lab_plastics',
        'plastiki lab': 'lab_plastics',
        'sprzet pomiarowy': 'measuring_equipment',
        'aparatura pomiarowa': 'measuring_equipment',
        'pomiary': 'measurements',
        'PCR reagents': 'pcr_reagents',
        'odczynniki PCR': 'pcr_reagents',
        'PCR - odczynniki': 'pcr_reagents',
        'Odczynniki do PCR': 'pcr_reagents',
        'izolacja DNA/RNA': 'dna_rna_isolation',
        'izolacja DNA': 'dna_isolation',
        'izolacja kwasow nukleinowych': 'nucleic_acid_isolation',
        'Nucleic Acid Isolation': 'nucleic_acid_isolation',
        'sprzet jednorazowy': 'disposable_equipment',
        'measuring equipment': 'measuring_equipment',
    }
    
    @classmethod
    def normalize(cls, category: str) -> Optional[str]:
        """
        Normalize category name to standard form.
        Returns lowercase English version if possible.
        """
        if not category or category.strip() == '':
            return None
        
        cat_lower = category.lower().strip()
        
        # Direct mapping lookup
        for pl_pattern, en_result in cls.PL_EN_CATEGORIES.items():
            if pl_pattern.lower() in cat_lower:
                return en_result
        
        # If no match, clean up and lowercase
        result = cat_lower.replace(' ', '_').replace('-', '_')
        return result


class CSVNormalizer:
    """Main normalizer for product CSV data."""
    
    def __init__(self):
        self.package_norm = PackageNormalizer()
        self.price_norm = PriceNormalizer()
        self.category_norm = CategoryNormalizer()
    
    def normalize_row(self, row: Dict[str, str]) -> Optional[Dict[str, Any]]:
        """
        Normalize a single CSV row to standardized format.
        
        Args:
            row: Raw dictionary from CSV
            
        Returns:
            Normalized product dictionary or None if invalid
        """
        sku = row.get('nr_katalogowy', '').strip()
        if not sku:
            return None
        
        name = row.get('nazwa', '').strip()
        
        # Get normalized values
        package_norm = self.package_norm.normalize(row.get('opakowanie', ''))
        price_numeric, currency = self.price_norm.normalize(row.get('cena', ''))
        category_norm = self.category_norm.normalize(row.get('kategoria', ''))
        
        # Parse additional attributes
        attributes_raw = row.get('atrybuty_dodatkowe', '').strip()
        attributes = [a.strip() for a in attributes_raw.split(',') if a.strip()] if attributes_raw else []
        
        return {
            'sku': sku,
            'name': name,
            'producer': row.get('producent', '').strip(),
            'category': category_norm,
            'package_normalized': package_norm,
            'price_numeric': price_numeric,
            'currency': currency,
            'attributes': attributes
        }
    
    def normalize_csv(self, csv_path: str) -> List[Dict[str, Any]]:
        """
        Normalize entire CSV file.
        
        Args:
            csv_path: Path to input CSV file
            
        Returns:
            List of normalized product dictionaries
        """
        products = []
        
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                try:
                    normalized = self.normalize_row(row)
                    if normalized:
                        products.append(normalized)
                except Exception as e:
                    print(f"Warning: Skipping row due to error: {e}")
                    continue
        
        return products


def detect_dedup_groups(products: List[Dict[str, Any]]) -> Dict[str, List[int]]:
    """
    Detect potential duplicate product groups based on SKU patterns.
    
    Returns:
        Dictionary mapping dedup_group_id to list of product indices
    """
    # Track SKU variations (with common typos)
    sku_variants = {}
    
    for idx, product in enumerate(products):
        original_sku = product['sku']
        
        # Normalize SKU by removing common typo patterns
        normalized_sku = normalize_sku(original_sku)
        
        if normalized_sku not in sku_variants:
            sku_variants[normalized_sku] = []
        sku_variants[normalized_sku].append(idx)
    
    return {f"dedup_{i}": indices for i, (sku, indices) in enumerate(sku_variants.items()) if len(indices) > 1}


def normalize_sku(sku: str) -> str:
    """
    Normalize SKU by removing common typo patterns.
    
    Examples of detected typos:
        - NO-103l6 -> NO-10316 (letter 'l' instead of digit 'i')
        - PO-10093A -> PO-10093 (trailing letter)
    """
    # Pattern: letter that looks like number or vice versa
    sku_clean = sku.strip()
    
    # Replace common typos
    replacements = {
        'l': 'i',      # lowercase L -> i
        'L': 'i',      # uppercase L -> i  
        'O': '0',      # uppercase O -> 0
        'o': '0',      # lowercase o -> 0
        'I': '1',      # uppercase I -> 1
    }
    
    for wrong, correct in replacements.items():
        sku_clean = sku_clean.replace(wrong, correct)
    
    return sku_clean


def get_sku_base(sku: str) -> str:
    """Extract base SKU without trailing letters/numbers that might be variants."""
    # Remove trailing letters that aren't part of the main pattern
    match = re.match(r'^([A-Z]{2}-\d{4})', sku)
    if match:
        return match.group(1)
    return sku