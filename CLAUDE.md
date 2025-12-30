# CLAUDE.md

This file provides guidance to Claude Code when working with this repository.

## Project Overview

Mallorca Subastas is a real estate auction tracker for Mallorca, Balearic Islands, Spain. It scrapes auction listings from the official BOE (Boletín Oficial del Estado) portal, compares prices against market data, and provides opportunity scoring.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# CLI commands (via main.py)
python main.py scrape         # Scrape auctions from BOE portal
python main.py web            # Start Streamlit web interface (localhost:8502)
python main.py stats          # Show database statistics
python main.py init-prices    # Initialize market price references

# Direct web start
streamlit run src/web/app.py --server.port 8502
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

**Web** (`src/web/app.py`): Streamlit dashboard with active auctions, price analysis, historical results

### Key Data Models

`Subasta` (Auction):
- boe_id, direccion, codigo_postal, municipio
- tipo_bien (Vivienda, Piso, Casa, etc.)
- valor_tasacion (appraisal), valor_subasta (starting price)
- deposito_requerido (5% deposit)
- precio_adjudicacion (final sale price)
- estado (Abierta, Celebrándose, Finalizada)
- ocupado (occupied status), cargas (existing charges)

### Spanish Auction System

The BOE Portal (subastas.boe.es) is Spain's official auction platform:
- 20-day online bidding process
- 5% deposit required (minimum 76h before closing)
- Starting price usually 70% of appraisal value
- Full payment within 20-40 days of winning
- Additional costs: ITP (8-10%), notary, registry

### Configuration

Settings in `config/settings.py`:
- MUNICIPALITIES: Mallorca towns and postal codes
- MARKET_PRICES_M2: Reference prices by zone
- BOE_PORTAL: Portal URLs and province code (07 = Illes Balears)
- ANALYSIS_THRESHOLDS: Opportunity scoring parameters

## Language Note

This project uses Spanish for domain terms (subasta, adjudicación, valor tasación, puja). Code combines Spanish domain terms with English programming conventions.

## Data Sources

1. **Portal Subastas BOE** (subastas.boe.es) - Official government auctions
2. **Idealista** - Market price references
3. **AlertaSubastas** - Aggregator with historical data
4. **INE** - Official statistics

## Key Differences from French System (immo-agent)

| Aspect | France (immo-agent) | Spain (mallorca-subastas) |
|--------|---------------------|---------------------------|
| Portal | Multiple (Licitor, etc.) | Single official (BOE) |
| Market data | DVF (official transactions) | Idealista/INE estimates |
| Deposit | 10% of mise à prix | 5% of valor subasta |
| Payment deadline | 2 months | 20-40 days |
| Representation | Avocat required | Not required (online) |
