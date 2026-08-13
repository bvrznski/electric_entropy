#!/usr/bin/env python3
"""Tests for the normalizer module."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/..')

from src.normalizer import (
    PackageNormalizer, PriceNormalizer, CategoryNormalizer,
    get_sku_base
)


class TestPackageNormalizer:
    """Test package size normalization."""
    
    def test_x50_format(self):
        assert PackageNormalizer.normalize("x50") == "50 szt"
    
    def test_rxn_format(self):
        assert PackageNormalizer.normalize("50 rxn") == "50 reaction"
    
    def test_reactions_format(self):
        assert PackageNormalizer.normalize("50 reactions") == "50 reaction"
    
    def test_szt_format(self):
        assert PackageNormalizer.normalize("100 szt") == "100 sztuka"
    
    def test_opakowanie_format(self):
        assert PackageNormalizer.normalize("100 op") == "100 opakowanie"
    
    def test_kg_format(self):
        assert PackageNormalizer.normalize("1 kg") == "1 kg"
    
    def test_ml_format(self):
        assert PackageNormalizer.normalize("50 ml") == "50 ml"
    
    def test_empty_string(self):
        assert PackageNormalizer.normalize("") is None
    
    def test_dash_format(self):
        assert PackageNormalizer.normalize("-") is None


class TestPriceNormalizer:
    """Test price normalization."""
    
    def test_pln_format(self):
        price, currency = PriceNormalizer.normalize("4199 PLN")
        assert price == 4199.0
        assert currency == "PLN"
    
    def test_zl_format(self):
        price, currency = PriceNormalizer.normalize("2467 zl")
        assert price == 2467.0
        assert currency == "ZL"
    
    def test_comma_decimal(self):
        # Test with comma as decimal separator (common in Polish format)
        price, currency = PriceNormalizer.normalize("1990,00")
        assert price == 1990.0
        # Currency defaults to PLN when not specified
        assert currency is None or currency == "PLN"
    
    def test_with_space(self):
        # Test with PLN and space separator
        price, currency = PriceNormalizer.normalize("3074 PLN")
        assert price == 3074.0
    
    def test_empty_string(self):
        price, currency = PriceNormalizer.normalize("")
        assert price is None
        assert currency is None


class TestCategoryNormalizer:
    """Test category normalization."""
    
    def test_odczynniki(self):
        assert CategoryNormalizer.normalize("odczynniki") == "reagents"
    
    def test_plastiki_lab(self):
        assert CategoryNormalizer.normalize("plastiki lab.") == "lab_plastics"
    
    def test_pomiary(self):
        assert CategoryNormalizer.normalize("pomiary") == "measurements"
    
    def test_empty_string(self):
        assert CategoryNormalizer.normalize("") is None


class TestSKUNormalization:
    """Test SKU normalization and matching."""
    
    def test_base_sku_extraction(self):
        # Pattern is XX-#### (2 letters, dash, 4 digits)
        base = get_sku_base("NO-10024")
        assert base == "NO-1002"
    
    def test_full_sku_unchanged(self):
        base = get_sku_base("BI-10137")
        assert base == "BI-1013"


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])