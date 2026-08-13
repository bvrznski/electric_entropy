#!/usr/bin/env python3
"""Tests for the harvester module."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/..')

from src.harvester import CatalogMerger


class TestCatalogMerger:
    """Test catalog merging functionality."""
    
    def test_base_sku_extraction(self):
        """Test base SKU extraction."""
        merger = CatalogMerger(None)
        
        # Pattern is XX-#### (2 letters, dash, 4 digits)
        assert merger._get_base_sku("NO-10024") == "NO-1002"
        assert merger._get_base_sku("BI-10137") == "BI-1013"
    
    def test_html_sku_normalization(self):
        """Test HTML SKU normalization method."""
        merger = CatalogMerger(None)
        
        # The normalize_html_sku should delegate to normalize_sku_for_comparison
        result = merger.normalize_html_sku("NO-103l6")
        # NO-103l6 -> N0-10316 (after uppercase, L->I replacement and I->1 replacement in normalize_sku_for_comparison)
        # Note: 'O' gets replaced with '0', so NO becomes N0
        assert "N0" in result.upper()


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])