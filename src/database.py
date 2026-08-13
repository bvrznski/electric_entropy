"""
Database layer for the product catalog system.
Uses SQLite with vector search capabilities.
"""

import sqlite3
import json
import os
from typing import Optional, List, Dict, Any
from contextlib import contextmanager


class ProductDatabase:
    """SQLite database with vector search support for products."""
    
    def __init__(self, db_path: str = "data/catalog.db"):
        self.db_path = db_path
        self.conn: Optional[sqlite3.Connection] = None
        
    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()
    
    def init_schema(self):
        """Initialize the database schema."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Products table - normalized catalog
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sku TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    producer TEXT NOT NULL,
                    category TEXT,
                    package_normalized TEXT,
                    price_numeric REAL,
                    currency TEXT,
                    attributes_json TEXT,
                    source_csv BOOLEAN DEFAULT 1,
                    dedup_group_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # HTML harvested data (separate table to track sources)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS html_products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sku TEXT NOT NULL,
                    name TEXT,
                    description TEXT,
                    specs_json TEXT,
                    matched_product_id INTEGER,
                    match_type TEXT,
                    html_source_line INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Embeddings table for semantic search
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS embeddings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER UNIQUE,
                    embedding_vector TEXT NOT NULL,
                    FOREIGN KEY (product_id) REFERENCES products(id)
                )
            """)
            
            # Create index on SKU for fast lookups
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_products_sku ON products(sku)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_products_producer ON products(producer)")
            
            conn.commit()
    
    def insert_product(self, product_data: Dict[str, Any]) -> int:
        """Insert a normalized product record."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO products 
                (sku, name, producer, category, package_normalized, price_numeric, 
                 currency, attributes_json, source_csv)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                product_data['sku'],
                product_data['name'],
                product_data['producer'],
                product_data.get('category'),
                product_data.get('package_normalized'),
                product_data.get('price_numeric'),
                product_data.get('currency'),
                json.dumps(product_data.get('attributes', [])),
                True
            ))
            return cursor.lastrowid
    
    def insert_html_product(self, product_data: Dict[str, Any]) -> int:
        """Insert an HTML-harvested product record."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO html_products 
                (sku, name, description, specs_json, html_source_line)
                VALUES (?, ?, ?, ?, ?)
            """, (
                product_data['sku'],
                product_data.get('name'),
                product_data.get('description'),
                json.dumps(product_data.get('specs', [])),
                product_data.get('source_line')
            ))
            return cursor.lastrowid
    
    def update_product_with_match(self, html_product_id: int, matched_product_id: int, match_type: str):
        """Update HTML product with its matched CSV product."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE html_products 
                SET matched_product_id = ?, match_type = ?
                WHERE id = ?
            """, (matched_product_id, match_type, html_product_id))
    
    def set_embedding(self, product_id: int, embedding: List[float]):
        """Store embedding vector for a product."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO embeddings (product_id, embedding_vector)
                VALUES (?, ?)
            """, (product_id, json.dumps(embedding)))
    
    def get_embedding(self, product_id: int) -> Optional[List[float]]:
        """Retrieve embedding vector for a product."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT embedding_vector FROM embeddings WHERE product_id = ?", (product_id,))
            row = cursor.fetchone()
            if row:
                return json.loads(row[0])
            return None
    
    def get_all_products(self) -> List[Dict[str, Any]]:
        """Get all normalized products."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM products ORDER BY sku")
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_unmatched_html_products(self) -> List[Dict[str, Any]]:
        """Get HTML products that don't have a CSV match."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM html_products 
                WHERE matched_product_id IS NULL
                ORDER BY sku
            """)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_dedup_groups(self) -> List[Dict[str, Any]]:
        """Get groups of products that share the same dedup_group_id."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT dedup_group_id, COUNT(*) as count, 
                       GROUP_CONCAT(sku, ', ') as skus
                FROM products
                WHERE dedup_group_id IS NOT NULL
                GROUP BY dedup_group_id
            """)
            return [dict(row) for row in cursor.fetchall()]
    
    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            self.conn = None


def create_or_reset_db(db_path: str = "data/catalog.db") -> ProductDatabase:
    """Create a new database, resetting if it exists."""
    db = ProductDatabase(db_path)
    
    # Remove existing DB to start fresh
    if os.path.exists(db_path):
        os.remove(db_path)
    
    db.init_schema()
    return db