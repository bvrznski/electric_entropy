#!/usr/bin/env python3
"""Test configuration fixtures for pytest."""

import os
import tempfile

import pytest


@pytest.fixture
def temp_db_path():
    """Create a temporary database path for testing."""
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        yield f.name
    # Cleanup
    if os.path.exists(f.name):
        os.unlink(f.name)


@pytest.fixture
def sample_csv_data():
    """Sample CSV data for testing normalization."""
    return """nazwa,nr_katalogowy,producent,kategoria,opakowanie,cena,atrybuty_dodatkowe
Test Product 1,NO-10001,NovaGen Labs,reagents,x50,1234 zl,temp. pokojowa
Test Product 2,BI-10002,BioPrime,PCR reagents,50 rxn,2345 PLN,wymaga suchego lodu
"""


@pytest.fixture
def sample_html_data():
    """Sample HTML data for testing parser."""
    return """<!DOCTYPE html>
<html>
<body>
<div class="catalog">
    <div class="product-card" data-sku="NO-10001">
        <h2 class="product-name">Test Product 1</h2>
        <p class="product-desc">A test product description.</p>
        <ul class="specs">
            <li>Przechowywanie: 4°C</li>
        </ul>
    </div>
    <div class="product-card" data-sku="NO-10500">
        <h2 class="product-name">New Product</h2>
        <p class="product-desc">A new product not in CSV.</p>
    </div>
</div>
</body>
</html>
"""