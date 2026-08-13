#!/usr/bin/env python3
"""
Command-line interface for the Product Catalog System.

Usage examples:
    python -m src.cli load-data --csv data/katalog_probka.csv --html data/producent_novagen_snapshot.html
    python -m src.cli search "NO-10024" 
    python -m src.cli search "RNA isolation" --producer "NovaGen Labs"
"""

import argparse
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from harvester import load_and_index_products, HybridSearcher
from database import ProductDatabase


def cmd_load_data(args):
    """Load and index products from CSV and optionally HTML."""
    db = load_and_index_products(
        csv_path=args.csv,
        html_path=args.html if hasattr(args, 'html') else None,
        db_path=args.db
    )
    
    print(f"\n✓ Database created: {db.db_path}")
    products = db.get_all_products()
    print(f"  Total indexed products: {len(products)}")
    
    db.close()


def cmd_search(args):
    """Perform search query."""
    db = ProductDatabase(args.db)
    searcher = HybridSearcher(db)
    
    results = searcher.search(
        query=args.query,
        producer_filter=args.producer if hasattr(args, 'producer') else None,
        category_filter=args.category if hasattr(args, 'category') else None
    )
    
    print(f"\nSearch Results for: '{args.query}'")
    print("=" * 80)
    
    for i, result in enumerate(results[:20], 1):  # Limit to top 20
        product = result['product']
        score = result['score']
        justification = result['justification']
        
        print(f"\n{i}. [{product['sku']}] {product['name']}")
        print(f"   Producer: {product['producer']}")
        print(f"   Category: {product.get('category', 'N/A') or 'N/A'}")
        print(f"   Package: {product.get('package_normalized', 'N/A') or 'N/A'}")
        
        price = product.get('price_numeric')
        currency = product.get('currency')
        if price:
            print(f"   Price: {price:.2f} {currency or 'PLN'}")
        
        print(f"   Score: {score:.4f}")
        print(f"   Justification: {justification}")
    
    db.close()


def cmd_list_products(args):
    """List all products in database."""
    db = ProductDatabase(args.db)
    products = db.get_all_products()
    
    print(f"\nProducts in Database ({len(products)} total):")
    print("=" * 80)
    
    for product in products[:50]:  # Limit output
        print(f"  [{product['sku']}] {product['name']} - {product['producer']}")
    
    if len(products) > 50:
        print(f"  ... and {len(products) - 50} more")
    
    db.close()


def cmd_dedup_groups(args):
    """Show detected duplicate groups."""
    db = ProductDatabase(args.db)
    groups = db.get_dedup_groups()
    
    if not groups:
        print("No duplicate groups found.")
        return
    
    print("\nDetected Duplicate Groups:")
    print("=" * 80)
    
    for group in groups:
        print(f"\nGroup {group['dedup_group_id']} ({group['count']} products):")
        print(f"  SKUs: {group['skus']}")
    
    db.close()


def main():
    parser = argparse.ArgumentParser(
        description="Product Catalog System - Normalization, Harvesting & Search"
    )
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Load data command
    load_parser = subparsers.add_parser('load-data', help='Load and index products')
    load_parser.add_argument('--csv', default='data/katalog_probka.csv',
                            help='Path to input CSV file')
    load_parser.add_argument('--html', default='data/producent_novagen_snapshot.html',
                            help='Path to HTML snapshot (optional)')
    load_parser.add_argument('--db', default='data/catalog.db',
                            help='Path to output database')
    
    # Search command
    search_parser = subparsers.add_parser('search', help='Search products')
    search_parser.add_argument('query', help='Search query (SKU or description)')
    search_parser.add_argument('--producer', help='Filter by producer name')
    search_parser.add_argument('--category', help='Filter by category')
    search_parser.add_argument('--db', default='data/catalog.db',
                              help='Path to database')
    
    # List products command
    list_parser = subparsers.add_parser('list', help='List all products')
    list_parser.add_argument('--db', default='data/catalog.db',
                            help='Path to database')
    
    # Dedup groups command
    dedup_parser = subparsers.add_parser('dedup', help='Show duplicate groups')
    dedup_parser.add_argument('--db', default='data/catalog.db',
                             help='Path to database')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    if args.command == 'load-data':
        cmd_load_data(args)
    elif args.command == 'search':
        cmd_search(args)
    elif args.command == 'list':
        cmd_list_products(args)
    elif args.command == 'dedup':
        cmd_dedup_groups(args)


if __name__ == '__main__':
    main()