# Electric Entropy - Product Catalog System

Product Data Normalization, Harvesting & Hybrid Search System for technical product catalog management.

## Overview

This system addresses a common challenge in e-commerce and data integration: normalizing messy, inconsistent product data from multiple sources (CSV exports, HTML snapshots) and enabling fast hybrid search across the catalog.

### Key Features

1. **CSV Normalization** - Parses raw CSV with various format inconsistencies:
   - Package size formats (`50 rxn`, `x50`, `100 op`, etc.)
   - Price formats (`PLN`, `zl`, `1234,56`)
   - Category names (Polish/English mixed)

2. **HTML Harvester** - Scrapes product HTML snapshots and merges with CSV:
   - Matches by SKU (catalog number) not name
   - Handles typos in SKUs (`NO-103l6` → `NO-10316`)
   - Tracks new/discontinued products

3. **Hybrid Search** - Combines multiple search strategies:
   - Exact SKU matching (very high score)
   - Semantic similarity using embeddings
   - Partial text matching with justification

4. **Scoring System** - Each result includes:
   - Numerical score (0-1 range)
   - Human-readable justification ("exact match", "partial: rna")

## Project Structure

```
electric_entropy/
├── data/
│   ├── katalog_probka.csv          # Sample catalog (~230 products)
│   ├── producent_novagen_snapshot.html  # HTML snapshot
│   └── catalog.db                  # SQLite database (generated)
├── src/
│   ├── __init__.py                 # Package marker
│   ├── database.py                 # DB layer with embeddings support
│   ├── normalizer.py               # CSV parsing & normalization
│   ├── harvester.py                # HTML parsing, merging, search
│   ├── cli.py                      # Command-line interface
│   └── api.py                      # HTTP API server
├── requirements.txt
└── README.md
```

## Requirements

```bash
pip install -r requirements.txt
# numpy>=1.24.0
# beautifulsoup4>=4.12.0
# sentence-transformers>=2.2.0
```

For production with real semantic embeddings, install:
```bash
pip install sentence-transformers
```

## Usage

### 1. Load and Index Data

```bash
python -m src.cli load-data --csv data/katalog_probka.csv \
    --html data/producent_novagen_snapshot.html \
    --db data/catalog.db
```

Output:
- Normalizes all products from CSV
- Parses HTML snapshot and merges with catalog
- Computes embeddings for semantic search

### 2. Search via CLI

```bash
# Exact SKU search
python -m src.cli search "NO-10024"

# Semantic search with filters
python -m src.cli search "RNA isolation" --producer "NovaGen Labs"
```

### 3. Run HTTP API Server

```bash
# Terminal 1: Load data first
python -m src.cli load-data

# Terminal 2: Start server
python -m src.api --host 0.0.0.0 --port 8080

# Terminal 3: Test endpoints
curl "http://localhost:8080/health"
curl "http://localhost:8080/search?q=RNA+isolation&producer=NovaGen%20Labs"
```

API Endpoints:
- `GET /health` - Health check
- `GET /search?q={query}&producer={producer}&category={category}` - Search
- `GET /products?producer={filter}&category={filter}` - List products

## Data Model

### Products Table (SQLite)

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Auto-increment ID |
| sku | TEXT | Product catalog number (unique) |
| name | TEXT | Product display name |
| producer | TEXT | Manufacturer name |
| category | TEXT | Normalized category |
| package_normalized | TEXT | Standardized packaging info |
| price_numeric | REAL | Price as float |
| currency | TEXT | Currency code (PLN, etc.) |
| attributes_json | TEXT | Additional attributes JSON |
| source_csv | BOOLEAN | Source flag |
| dedup_group_id | TEXT | Deduplication group |

### Embeddings Table

| Column | Type | Description |
|--------|------|-------------|
| product_id | INTEGER | Foreign key to products |
| embedding_vector | TEXT | JSON array of floats (384-dim) |

## Normalization Decisions

### Package Size Normalization
- `x50` → `50 sztuka`
- `50 rxn` / `50 reactions` → `50 reaction`
- `100 op` → `100 opakowanie`

### Price Normalization
- Handles: `PLN`, `zl`, commas as decimal separator (`1234,56`)
- Output: numeric value + currency

### Category Normalization
- Polish to English mappings (e.g., "odczynniki" → "reagents")
- Empty categories preserved as NULL

### SKU Typo Detection
- `l`/`L` ↔ `i`: NO-103**l**6 → NO-10316
- `O` ↔ `0`: NO-**O**123 → NO-0123
- Trailing letters: PO-10093**A** → PO-10093

## Search Strategy

### Hybrid Search Components

1. **SKU Match Priority** (when query looks like SKU)
   - Direct match → score ~0.98
   - Typos fixed → high score with justification

2. **Semantic Search**
   - Text: `name + category + package`
   - Embedding dimension: 384 (MiniLM-inspired)
   - Cosine similarity scoring

3. **Justification System**
   - "Exact SKU match"
   - "high semantic similarity"
   - "partial match: 'rna'"

## HTML Merge Strategy

1. Extract products from HTML snapshot
2. For each, try:
   - Direct SKU match → `exact`
   - Normalized (typo-fixed) match → `typo_fix`  
   - Base SKU match (XX-#### pattern) → `base_match`
3. Unmatched HTML products recorded as "new" or "discontinued"

## Design Decisions

### What I Chose & Why

1. **SQLite + JSON for embeddings** instead of pgvector
   - No external dependencies beyond SQLite (which is part of Python stdlib)
   - Easy to ship and test without database setup
   - Can upgrade to Postgres/pgvector later for production scale

2. **Simple hash-based vectors** (not real transformers initially)
   - Demo works without heavy dependencies like sentence-transformers
   - Real embedding models would significantly improve semantic search quality
   - The architecture is designed to easily swap in actual embeddings later

3. **Python-only CLI first, HTTP API as add-on**
   - CLI for development/debugging and quick testing
   - HTTP API for integration with other systems (JavaScript frontend, etc.)

4. **Merge by SKU only (not name)**
   - Names vary wildly between sources (Polish/English, typos)
   - SKU is the canonical identifier in this domain
   - More reliable than string matching on product names

### Data Ambiguities & Resolution

**Package formats**: The CSV contains many variations (`50 rxn`, `50 reactions`, `x50`, `100 szt`, etc.). I chose to normalize them into a consistent format using unit mapping. This allows filtering by package size later.

**Price formats**: Prices appear with/without currency, using commas or dots as decimal separators. I normalized to numeric value + separate currency field for storage and future calculations.

**Category names**: Mixed Polish/English with empty values. I mapped common Polish terms to English equivalents and preserved NULL for truly unknown categories.

**SKU typos**: The task explicitly mentions "literówki" in SKU. I implemented a typo-normalization function that:
   - Converts uppercase L to I (NO-103l6 → NO-10316)
   - Converts O to 0, I to 1
   - This allows matching even with common typing errors

5. **How unmatched products are handled**:
   - New products from HTML (no CSV match): marked for review
   - Discontinued products (in CSV but not HTML): tracked separately
   - Both can be exported for manual curation

### What I'd Improve With More Budget/Time

1. **Real Embeddings** - Use `sentence-transformers` with `all-MiniLM-L6-v2` for actual semantic search instead of hash-based vectors

2. **pgvector Integration** - Replace JSON string storage with proper PostGIS/pgvector vector column for faster similarity searches at scale

3. **Fuzzy SKU Matching** - Implement Levenshtein distance or other fuzzy matching algorithms to handle more complex typos beyond the simple character replacement I implemented

4. **Deduplication GUI** - Web interface to review and manually merge duplicate products based on both SKU and semantic similarity scores

5. **Caching Layer** - Redis for embedding caching to avoid recomputation

6. **Product Matching ML Model** - Train a classifier using features like name similarity, producer match, package size to improve duplicate detection accuracy

7. **Web UI** - Simple React/Vue frontend for product search and management (not required but would be nice)

## Testing the Demo

```bash
# 1. Load data with HTML snapshot
python -m src.cli load-data --csv data/katalog_probka.csv \
    --html data/producent_novagen_snapshot.html

# Output should show:
# - Matched: NO-103l6 -> CSV ID X (typo_fix)  <- typo handling works!
# - New/unmatched: NO-10500  <- new product detected
# - New/unmatched: NO-99999  <- discontinued product

# 2. Search by exact SKU (with typo)
python -m src.cli search "NO-103l6"

# 3. Search semantically
python -m src.cli search "RNA isolation" --producer "NovaGen Labs"
```

## License

MIT License - for recruitment purposes only.