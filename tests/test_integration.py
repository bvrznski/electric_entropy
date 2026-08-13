#!/usr/bin/env python3
"""Integration tests for the full pipeline."""

import sys
import os
import tempfile
import csv

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/..')

from src.database import ProductDatabase, create_or_reset_db
from src.normalizer import CSVNormalizer


class TestEndToEnd:
    """Test the full pipeline from CSV to search."""
    
    def test_csv_normalization(self):
        """Test that CSV normalization works correctly."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            # Create a simple test CSV
            writer = csv.writer(f)
            writer.writerow(['nazwa', 'nr_katalogowy', 'producent', 'kategoria', 
                           'opakowanie', 'cena', 'atrybuty_dodatkowe'])
            writer.writerow(['Test Product', 'NO-10001', 'NovaGen Labs', '', 'x50', '1234 zl', 'temp. pokojowa'])
            
            temp_path = f.name
        
        try:
            normalizer = CSVNormalizer()
            products = normalizer.normalize_csv(temp_path)
            
            assert len(products) == 1
            assert products[0]['sku'] == 'NO-10001'
            assert products[0]['producer'] == 'NovaGen Labs'
            # Package should be normalized
            assert 'szt' in products[0]['package_normalized'].lower()
        finally:
            os.unlink(temp_path)
    
    def test_database_operations(self):
        """Test basic database operations."""
        with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
            db_path = f.name
        
        try:
            # Create and populate DB
            db = create_or_reset_db(db_path)
            
            product_id = db.insert_product({
                'sku': 'NO-10001',
                'name': 'Test Product',
                'producer': 'NovaGen Labs',
                'category': 'reagents',
                'package_normalized': '50 sztuka',
                'price_numeric': 1234.56,
                'currency': 'PLN',
                'attributes': []
            })
            
            assert product_id > 0
            
            # Retrieve the product
            products = db.get_all_products()
            found = False
            for p in products:
                if p['sku'] == 'NO-10001':
                    found = True
                    assert p['price_numeric'] == 1234.56
                    break
            
            assert found, "Product not found in database"
            
        finally:
            os.unlink(db_path)
    
    def test_html_parsing(self):
        """Test HTML snapshot parsing."""
        html_content = """
        <!DOCTYPE html>
        <html>
        <body>
            <div class="catalog">
                <div class="product-card" data-sku="NO-10500">
                    <h2 class="product-name">New Product</h2>
                    <p class="product-desc">A new product description.</p>
                    <ul class="specs">
                        <li>Przechowywanie: 4°C</li>
                    </ul>
                </div>
            </div>
        </body>
        </html>
        """
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False) as f:
            f.write(html_content)
            temp_path = f.name
        
        try:
            from src.harvester import NovagenHtmlHarvester
            harvester = NovagenHtmlHarvester()
            harvester.load_file(temp_path)
            
            products = harvester.extract_products()
            
            assert len(products) == 1
            assert products[0]['sku'] == 'NO-10500'
            assert 'New Product' in products[0]['name']
        finally:
            os.unlink(temp_path)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])