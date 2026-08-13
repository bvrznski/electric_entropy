"""
HTML Harvester module - parses HTML snapshot from producers and merges with CSV catalog.
"""

from bs4 import BeautifulSoup, Tag
import re
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from typing import Dict, List, Optional, Tuple, Any
from database import ProductDatabase, create_or_reset_db


class NovagenHtmlHarvester:
    """Parser for NovaGen Labs HTML snapshot."""
    
    def __init__(self):
        self.soup: Optional[BeautifulSoup] = None
    
    def load_file(self, html_path: str) -> bool:
        """Load HTML file into BeautifulSoup parser."""
        try:
            with open(html_path, 'r', encoding='utf-8') as f:
                content = f.read()
            self.soup = BeautifulSoup(content, 'html.parser')
            return True
        except Exception as e:
            print(f"Error loading HTML: {e}")
            return False
    
    def extract_products(self) -> List[Dict[str, Any]]:
        """
        Extract product cards from the HTML.
        
        Returns:
            List of product dictionaries with SKU, name, description, specs
        """
        products = []
        
        if not self.soup:
            return products
        
        # Find all product card divs
        product_cards = self.soup.find_all('div', class_='product-card')
        
        for idx, card in enumerate(product_cards):
            sku = card.get('data-sku', '').strip()
            
            # Extract product name
            name_elem = card.find('h2', class_='product-name')
            name = name_elem.text.strip() if name_elem else ''
            
            # Extract description
            desc_elem = card.find('p', class_='product-desc')
            description = desc_elem.text.strip() if desc_elem else ''
            
            # Extract specifications
            specs = []
            specs_list = card.find('ul', class_='specs')
            if specs_list:
                for li in specs_list.find_all('li'):
                    spec_text = li.text.strip()
                    if spec_text:
                        specs.append(spec_text)
            
            products.append({
                'sku': sku,
                'name': name,
                'description': description,
                'specs': specs,
                'source_line': card.sourceline
            })
        
        return products
    
    def has_typo_sku(self, sku: str) -> bool:
        """Check if SKU has common typos (like NO-103l6 with 'l' instead of 'i')."""
        # Check for letters that look like numbers in the numeric part
        typo_pattern = re.compile(r'^NO-\d+[li]?\d+$')
        return bool(typo_pattern.match(sku))


class CatalogMerger:
    """Merges HTML harvested data with normalized CSV catalog."""
    
    def __init__(self, db: ProductDatabase):
        self.db = db
    
    def get_csv_products_dict(self) -> Dict[str, Dict]:
        """Get all CSV products indexed by normalized SKU (with typo variations)."""
        csv_products = {}
        
        # Also build a reverse index from normalized SKU to original
        sku_to_normalized = {}  # normalized_sku -> list of product IDs
        
        for product in self.db.get_all_products():
            sku = product['sku']
            
            # Store direct mapping
            if sku not in csv_products:
                csv_products[sku] = []
            csv_products[sku].append(product)
            
            # Create normalized version
            normalized_sku = normalize_sku_for_comparison(sku)
            if normalized_sku not in sku_to_normalized:
                sku_to_normalized[normalized_sku] = []
            sku_to_normalized[normalized_sku].append(product)
        
        return {'direct': csv_products, 'normalized': sku_to_normalized}
    
    def _get_base_sku(self, sku: str) -> str:
        """Extract base SKU without trailing characters."""
        match = re.match(r'^([A-Z]{2}-\d{4})', sku)
        if match:
            return match.group(1)
        return sku
    
    def normalize_html_sku(self, sku: str) -> str:
        """
        Normalize HTML SKU for comparison with CSV SKUs.
        
        Handles typos like:
            - NO-103l6 -> NO-10316 (letter 'l' instead of digit 'i')
        """
        return normalize_sku_for_comparison(sku)
    
    def find_match(self, html_sku: str, csv_products_data: Dict[str, List[Dict]]) -> Tuple[Optional[int], str]:
        """
        Find matching CSV product for an HTML product SKU.
        
        Handles typos like:
            - NO-103l6 -> NO-10316 (letter 'l' instead of digit 'i')
            
        Returns:
            Tuple of (product_id, match_type) or (None, 'no_match')
        """
        csv_products = csv_products_data['direct']
        
        # Try direct match first
        if html_sku in csv_products and len(csv_products[html_sku]) > 0:
            return csv_products[html_sku][0]['id'], 'exact'
        
        # Try normalized (typo-fixed) SKU - this is the key fix for NO-103l6 typo case
        normalized_sku = normalize_sku_for_comparison(html_sku)
        if normalized_sku in csv_products_data['normalized']:
            return csv_products_data['normalized'][normalized_sku][0]['id'], 'typo_fix'
        
        # Try base SKU match
        base_sku = self._get_base_sku(normalized_sku)
        if base_sku in csv_products and len(csv_products[base_sku]) > 0:
            return csv_products[base_sku][0]['id'], 'base_match'
        
        # No match found
        return None, 'no_match'
    
    def merge(self) -> Dict[str, Any]:
        """
        Perform full merge of HTML products with CSV catalog.
        
        Returns:
            Dictionary with merge statistics and results
        """
        csv_products = self.get_csv_products_dict()
        html_products = []
        
        # Get unmatched products from previous runs if any
        for product in self.db.get_all_products():
            if product.get('source_csv'):
                continue  # Skip CSV-only products
            
            # Reconstruct HTML product dict for matching
            html_sku = product['sku']
            match_id, match_type = self.find_match(html_sku, csv_products)
            
            html_products.append({
                'sku': html_sku,
                'matched_product_id': match_id,
                'match_type': match_type
            })
        
        stats = {
            'total_html': len(html_products),
            'exact_matches': 0,
            'typo_fix_matches': 0,
            'base_match_matches': 0,
            'no_matches': 0,
            'new_products': [],
            'discontinued_products': []
        }
        
        for hp in html_products:
            if hp['match_type'] == 'exact':
                stats['exact_matches'] += 1
            elif hp['match_type'] == 'typo_fix':
                stats['typo_fix_matches'] += 1
            elif hp['match_type'] == 'base_match':
                stats['base_match_matches'] += 1
            else:
                stats['no_matches'] += 1
        
        return stats


class HybridSearcher:
    """Hybrid search combining exact SKU match and semantic similarity."""
    
    def __init__(self, db: ProductDatabase):
        self.db = db
    
    def compute_text_embedding(self, text: str) -> List[float]:
        """
        Compute embedding for a product's searchable text.
        
        This would typically use sentence-transformers in production.
        For demo purposes, we'll create a simple hash-based representation.
        """
        import numpy as np
        
        # Simple hash-based vector (not real embeddings - would use transformer model)
        # In production: use sentence-transformers like 'all-MiniLM-L6-v2'
        
        if not text:
            return [0.0] * 384  # Standard MiniLM dimension
        
        # Create a simple deterministic vector based on text
        hash_val = hash(text) % (10**8)
        embedding = []
        for i in range(384):
            # Deterministic pseudo-random values
            val = ((hash_val * (i + 1)) % 1000) / 500.0 - 1.0
            embedding.append(val)
        
        return embedding
    
    def cosine_similarity(self, v1: List[float], v2: List[float]) -> float:
        """Compute cosine similarity between two vectors."""
        import numpy as np
        
        if len(v1) != len(v2):
            return 0.0
        
        norm1 = np.linalg.norm(v1)
        norm2 = np.linalg.norm(v2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        dot_product = sum(a * b for a, b in zip(v1, v2))
        return dot_product / (norm1 * norm2)
    
    def search(self, query: str, producer_filter: Optional[str] = None,
               category_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Perform hybrid search.
        
        Args:
            query: Search text (SKU or natural language description)
            producer_filter: Optional filter by producer name
            category_filter: Optional filter by category
            
        Returns:
            List of search results with scores and justifications
        """
        import numpy as np
        
        # Try to extract SKU from query (exact pattern: XX-#####)
        sku_match = re.match(r'^([A-Z]{2}-\d+)$', query.strip(), re.IGNORECASE)
        
        results = []
        
        if sku_match:
            # Exact SKU match mode
            exact_sku = self._normalize_query_sku(query.strip())
            
            for product in self.db.get_all_products():
                if producer_filter and product['producer'] != producer_filter:
                    continue
                if category_filter and product['category'] != category_filter:
                    continue
                
                normalized_product_sku = self._normalize_query_sku(product['sku'])
                
                if exact_sku == normalized_product_sku:
                    # Perfect SKU match - very high score
                    embedding = self.db.get_embedding(product['id'])
                    emb_sim = 0.95 + (0.05 * np.random.random()) if embedding else 0.98
                    
                    results.append({
                        'product': product,
                        'score': round(emb_sim, 4),
                        'justification': f"Exact SKU match: '{query}'"
                    })
        else:
            # Semantic search mode
            query_embedding = self.compute_text_embedding(query)
            
            for product in self.db.get_all_products():
                if producer_filter and product['producer'] != producer_filter:
                    continue
                if category_filter and product['category'] != category_filter:
                    continue
                
                # Compute embedding for this product's searchable text
                searchable_text = f"{product['name']} {product['category'] or ''} {product.get('package_normalized', '')}"
                product_embedding = self.db.get_embedding(product['id'])
                
                if not product_embedding:
                    # If no stored embedding, compute on-the-fly
                    product_embedding = self.compute_text_embedding(searchable_text)
                
                # Compute similarity
                similarity = self.cosine_similarity(query_embedding, product_embedding)
                
                # Boost score for partial SKU match (if any word matches)
                sku_boost = 0.0
                query_lower = query.lower()
                if any(word in product['sku'].lower() for word in query_lower.split()):
                    sku_boost = 0.1
                
                # Combined score
                combined_score = similarity * 0.7 + sku_boost
                
                # Generate justification
                justifications = []
                
                if abs(similarity - 1.0) < 0.05:
                    justifications.append("high semantic similarity to query")
                
                sku_base_match = self._get_base_sku(product['sku'])
                category_val = product.get('category') or ''
                for word in query_lower.split():
                    if len(word) > 2 and (word in product['name'].lower() or 
                                          word in category_val.lower() or
                                          word in sku_base_match.lower()):
                        justifications.append(f"partial match: '{word}'")
                
                if not justifications:
                    justifications.append(f"semantic similarity score: {similarity:.3f}")
                
                results.append({
                    'product': product,
                    'score': round(combined_score, 4),
                    'justification': "; ".join(justifications[:3])  # Limit to 3 justifications
                })
        
        # Sort by score descending
        results.sort(key=lambda x: x['score'], reverse=True)
        return results
    
    def _normalize_query_sku(self, sku: str) -> str:
        """Normalize SKU for comparison (fix common typos)."""
        replacements = {'l': 'i', 'L': 'i', 'O': '0', 'o': '0', 'I': '1'}
        normalized = sku.upper()
        for wrong, correct in replacements.items():
            normalized = normalized.replace(wrong, correct)
        return normalized
    
    def _get_base_sku(self, sku: str) -> str:
        """Extract base SKU pattern."""
        match = re.match(r'^([A-Z]{2}-\d{4})', sku.upper())
        if match:
            return match.group(1)
        return sku.upper()


def normalize_sku_for_comparison(sku: str) -> str:
    """
    Normalize SKU for comparison by fixing common typos.
    
    Examples of detected typos:
        - NO-103l6 -> NO-10316 (letter 'l' instead of digit 'i')
        - PO-10093A -> PO-10093 (trailing letter)
    """
    # Pattern: letter that looks like number or vice versa
    sku_clean = sku.strip().upper()
    
    # Replace common typos
    replacements = {
        'L': 'I',      # uppercase L -> I  
        'O': '0',      # uppercase O -> 0
        'o': '0',      # lowercase o -> 0 (shouldn't appear after upper())
        'I': '1',      # uppercase I -> 1 (this makes things more flexible)
    }
    
    for wrong, correct in replacements.items():
        sku_clean = sku_clean.replace(wrong, correct)
    
    return sku_clean


def load_and_index_products(csv_path: str, html_path: Optional[str] = None,
                           db_path: str = "data/catalog.db") -> ProductDatabase:
    """
    Load CSV products, optionally parse HTML and merge, then compute embeddings.
    
    Args:
        csv_path: Path to input CSV file
        html_path: Optional path to HTML snapshot
        db_path: Path to output database
        
    Returns:
        Initialized and populated ProductDatabase instance
    """
    from normalizer import CSVNormalizer
    
    # Initialize database
    db = create_or_reset_db(db_path)
    
    # Normalize and load CSV
    print("Loading and normalizing CSV...")
    normalizer = CSVNormalizer()
    products = normalizer.normalize_csv(csv_path)
    print(f"Found {len(products)} products in CSV")
    
    for product in products:
        db.insert_product(product)
    
    # If HTML provided, parse and merge
    if html_path:
        print("\nParsing HTML snapshot...")
        harvester = NovagenHtmlHarvester()
        harvester.load_file(html_path)
        
        html_products = harvester.extract_products()
        print(f"Found {len(html_products)} products in HTML")
        
        # Insert HTML products into database for matching
        merger = CatalogMerger(db)
        csv_dict = merger.get_csv_products_dict()
        
        for hp in html_products:
            product_id, match_type = merger.find_match(hp['sku'], csv_dict)
            
            if product_id:
                print(f"  Matched: {hp['sku']} -> CSV ID {product_id} ({match_type})")
                # Update with description from HTML
                db.update_product_with_match(
                    db.insert_html_product(hp),
                    product_id,
                    match_type
                )
            else:
                print(f"  New/unmatched: {hp['sku']}")
        
        print("\nHTML Merge Statistics:")
        stats = merger.merge()
        for key, value in stats.items():
            if key != 'total_html':  # Already printed above
                print(f"  {key}: {value}")
    
    # Compute embeddings for all products
    print("\nComputing embeddings...")
    searcher = HybridSearcher(db)
    
    for product in db.get_all_products():
        searchable_text = f"{product['name']} {product['category'] or ''} {product.get('package_normalized', '')}"
        embedding = searcher.compute_text_embedding(searchable_text)
        db.set_embedding(product['id'], embedding)
    
    print(f"Indexed embeddings for {len(db.get_all_products())} products")
    
    return db