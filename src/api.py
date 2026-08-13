#!/usr/bin/env python3
"""
HTTP API server for the Product Catalog System.

Usage:
    python -m src.api --host 0.0.0.0 --port 8080
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from database import ProductDatabase
from harvester import HybridSearcher


class CatalogAPIHandler(BaseHTTPRequestHandler):
    """HTTP request handler for the catalog API."""
    
    def __init__(self, *args, **kwargs):
        self.db_path = kwargs.pop('db_path', 'data/catalog.db')
        super().__init__(*args, **kwargs)
        
        # Initialize database on first request
        if not hasattr(self.__class__, '_db_initialized'):
            self.__class__._db = ProductDatabase(self.db_path)
            self.__class__._searcher = HybridSearcher(self._db)
            self.__class__._db_initialized = True
    
    def send_json_response(self, data: dict, status: int = 200):
        """Send JSON response."""
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(data, indent=2).encode())
    
    def send_error_response(self, message: str, status: int = 400):
        """Send error JSON response."""
        self.send_json_response({'error': message}, status)
    
    def do_GET(self):
        """Handle GET requests."""
        parsed_url = urlparse(self.path)
        path = parsed_url.path
        query_params = parse_qs(parsed_url.query)
        
        if path == '/health':
            # Health check endpoint
            self.send_json_response({
                'status': 'ok',
                'database': self.db_path,
                'ready': True
            })
        
        elif path == '/search':
            # Search endpoint
            query = query_params.get('q', [''])[0]
            producer = query_params.get('producer', [None])[0]
            category = query_params.get('category', [None])[0]
            
            if not query:
                self.send_error_response("Missing 'q' parameter", 400)
                return
            
            try:
                results = self.__class__._searcher.search(query, producer, category)
                
                # Format results for output
                formatted_results = []
                for result in results[:20]:  # Limit to top 20
                    product = result['product']
                    formatted_results.append({
                        'sku': product['sku'],
                        'name': product['name'],
                        'producer': product['producer'],
                        'category': product.get('category'),
                        'package_normalized': product.get('package_normalized'),
                        'price_numeric': product.get('price_numeric'),
                        'currency': product.get('currency'),
                        'score': result['score'],
                        'justification': result['justification']
                    })
                
                self.send_json_response({
                    'query': query,
                    'total_results': len(results),
                    'results': formatted_results
                })
            
            except Exception as e:
                self.send_error_response(f"Search error: {str(e)}", 500)
        
        elif path == '/products':
            # List products endpoint
            producer_filter = query_params.get('producer', [None])[0]
            category_filter = query_params.get('category', [None])[0]
            
            try:
                db = self.__class__._db
                products = []
                
                for product in db.get_all_products():
                    if producer_filter and product['producer'] != producer_filter:
                        continue
                    if category_filter and product['category'] != category_filter:
                        continue
                    
                    products.append({
                        'sku': product['sku'],
                        'name': product['name'],
                        'producer': product['producer'],
                        'category': product.get('category'),
                        'package_normalized': product.get('package_normalized'),
                        'price_numeric': product.get('price_numeric'),
                        'currency': product.get('currency')
                    })
                
                self.send_json_response({
                    'total': len(products),
                    'products': products
                })
            
            except Exception as e:
                self.send_error_response(f"Error: {str(e)}", 500)
        
        elif path == '/products/{sku}':
            # Get single product by SKU
            sku = query_params.get('sku', [None])[0]
            
            if not sku:
                self.send_error_response("Missing 'sku' parameter", 400)
                return
            
            try:
                db = self.__class__._db
                
                for product in db.get_all_products():
                    if product['sku'].upper() == sku.upper():
                        result = {
                            'sku': product['sku'],
                            'name': product['name'],
                            'producer': product['producer'],
                            'category': product.get('category'),
                            'package_normalized': product.get('package_normalized'),
                            'price_numeric': product.get('price_numeric'),
                            'currency': product.get('currency')
                        }
                        self.send_json_response(result)
                        return
                
                self.send_error_response(f"Product not found: {sku}", 404)
            
            except Exception as e:
                self.send_error_response(f"Error: {str(e)}", 500)
        
        else:
            self.send_error_response("Not found", 404)
    
    def log_message(self, format, *args):
        """Log HTTP requests (override to control logging)."""
        print(f"[API] {args[0]}")


def run_server(host: str = '0.0.0.0', port: int = 8080):
    """Run the API server."""
    print(f"Starting Catalog API Server on http://{host}:{port}")
    
    # Initialize database first
    db_path = 'data/catalog.db'
    if not os.path.exists(db_path):
        print(f"Warning: Database not found at {db_path}. Please run 'load-data' first.")
    
    server = HTTPServer((host, port), CatalogAPIHandler)
    print(f"Server running... Press Ctrl+C to stop")
    server.serve_forever()


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Catalog API Server')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    parser.add_argument('--port', type=int, default=8080, help='Port to listen on')
    
    args = parser.parse_args()
    run_server(args.host, args.port)