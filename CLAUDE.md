# CLAUDE.md - Mallorca Subastas

This file provides guidance to Claude Code (claude.ai/code) when working with this repository.

## Project Overview

Mallorca Subastas is a real estate auction tracker for Mallorca, Balearic Islands, Spain. It scrapes auction listings from the official BOE (Boletín Oficial del Estado) portal, compares prices against market data, and provides opportunity scoring.

## Service Info

| Property | Value |
|----------|-------|
| **Service Name** | mallorca |
| **Port** | 8503 |
| **Type** | Streamlit |
| **URL** | http://localhost:8503 |
| **GitHub** | https://github.com/decletyarnaud-cyber/mallorca-subastas |
| **launchd** | `com.ade.mallorca-subastas` |

### Service Management

```bash
# Via pctl (recommended)
pctl start mallorca
pctl stop mallorca
pctl restart mallorca
pctl logs mallorca
pctl open mallorca

# Direct launchctl
launchctl load ~/Library/LaunchAgents/com.ade.mallorca-subastas.plist
launchctl unload ~/Library/LaunchAgents/com.ade.mallorca-subastas.plist
```

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# CLI commands (via main.py)
python main.py scrape         # Scrape auctions from BOE portal
python main.py web            # Start Streamlit web interface (localhost:8503)
python main.py stats          # Show database statistics
python main.py init-prices    # Initialize market price references

# Direct Streamlit start
streamlit run src/web/app.py --server.port 8503
```

## Architecture

### Data Flow

```
BOE Portal Scraper → Database (SQLite) → Analysis (Market comparison) → Web UI
```

### Core Modules

**Scrapers** (`src/scrapers/`):
- `BOEScraper`: Scrapes auctions from subastas.boe.es (official Spanish govt portal)
- Extracts: property details, prices, dates, status, court info

**Analysis** (`src/analysis/`):
- `MarketAnalyzer`: Compares auction prices with market references
- Calculates opportunity scores (0-100) based on discount, occupancy, charges

**Storage** (`src/storage/`):
- `Database` (SQLite): Tables for subastas, adjudicaciones, precios_mercado
- Core models: `Subasta`, `AdjudicationResult`, `MarketPrice`

**Web** (`src/web/app.py`):
- Streamlit dashboard
- Active auctions listing
- Price analysis
- Historical results

### Key Data Models

**Subasta** (Auction):
- `boe_id` - BOE unique identifier
- `direccion`, `codigo_postal`, `municipio` - Location
- `tipo_bien` - Property type (Vivienda, Piso, Casa, etc.)
- `valor_tasacion` - Appraisal value
- `valor_subasta` - Starting price (usually 70% of appraisal)
- `deposito_requerido` - Required deposit (5%)
- `precio_adjudicacion` - Final sale price
- `estado` - Status (Abierta, Celebrándose, Finalizada)
- `ocupado` - Occupied status
- `cargas` - Existing charges/liens

## Spanish Auction System

The BOE Portal (subastas.boe.es) is Spain's official auction platform:

| Aspect | Details |
|--------|---------|
| **Bidding Period** | 20 days online |
| **Deposit** | 5% (minimum 76h before closing) |
| **Starting Price** | Usually 70% of appraisal |
| **Payment Deadline** | 20-40 days after winning |
| **Additional Costs** | ITP (8-10%), notary, registry |

## Configuration

### config/settings.py

```python
MUNICIPALITIES = {
    "Palma de Mallorca": ["07001", "07003", ...],
    "Calvià": ["07181", ...],
    "Manacor": ["07500", ...],
    ...
}

MARKET_PRICES_M2 = {
    "Palma Centro": 4500,
    "Son Vida": 6000,
    "Calvià": 5000,
    ...
}

BOE_PORTAL = {
    "base_url": "https://subastas.boe.es",
    "province_code": "07"  # Illes Balears
}
```

## Data Sources

1. **Portal Subastas BOE** (subastas.boe.es) - Official government auctions
2. **Idealista** - Market price references
3. **AlertaSubastas** - Aggregator with historical data
4. **INE** - Official statistics

## Comparison with French System

| Aspect | France (immo-agent) | Spain (mallorca-subastas) |
|--------|---------------------|---------------------------|
| Portal | Multiple (Licitor, etc.) | Single official (BOE) |
| Market data | DVF (official transactions) | Idealista/INE estimates |
| Deposit | 10% of mise à prix | 5% of valor subasta |
| Payment deadline | 2 months | 20-40 days |
| Representation | Avocat required | Not required (online) |

## Database

SQLite database at `data/subastas.db`:

```sql
-- Main tables
subastas (id, boe_id, direccion, valor_tasacion, valor_subasta, ...)
adjudicaciones (id, subasta_id, precio_final, fecha, ...)
precios_mercado (id, municipio, tipo_bien, precio_m2, ...)
```

## Language Note

This project uses Spanish domain terms:
- **subasta** = auction
- **adjudicación** = award/sale
- **valor tasación** = appraisal value
- **puja** = bid
- **cargas** = charges/liens
- **ocupado** = occupied
