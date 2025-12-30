"""
Configuration settings for Mallorca Subastas
Real estate auction tracker for Mallorca, Balearic Islands, Spain
"""
from pathlib import Path

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATABASE_PATH = DATA_DIR / "mallorca_subastas.db"

# Geographic scope
PROVINCES = {
    "07": "Illes Balears",
}

# Municipalities in Mallorca
MUNICIPALITIES = {
    "07040": "Palma de Mallorca",
    "07011": "Calvià",
    "07031": "Manacor",
    "07027": "Inca",
    "07033": "Marratxí",
    "07032": "Llucmajor",
    "07001": "Alcúdia",
    "07044": "Pollença",
    "07054": "Sóller",
    "07003": "Andratx",
    "07051": "Santanyí",
    "07020": "Felanitx",
    "07006": "Artà",
    "07012": "Campos",
    "07049": "Sa Pobla",
    "07053": "Ses Salines",
    "07055": "Son Servera",
    "07038": "Muro",
    "07050": "Sant Llorenç des Cardassar",
    "07015": "Capdepera",
}

# BOE Portal configuration
BOE_PORTAL = {
    "base_url": "https://subastas.boe.es",
    "search_url": "https://subastas.boe.es/subastas_ava.php",
    "detail_url": "https://subastas.boe.es/detalleSubasta.php",
    "province_code": "07",  # Illes Balears
}

# Market data sources
MARKET_DATA = {
    "idealista": {
        "base_url": "https://www.idealista.com",
        "price_reports": "https://www.idealista.com/sala-de-prensa/informes-precio-vivienda/venta/baleares/",
    },
    "hogaria": {
        "base_url": "https://www.hogaria.net",
        "statistics": "https://www.hogaria.net/estadisticas/islas_baleares.aspx",
    },
}

# Reference market prices (€/m²) - Updated December 2024
# Source: Idealista, INE
MARKET_PRICES_M2 = {
    # Palma de Mallorca by district
    "07001": 5200,  # Centro histórico
    "07002": 4800,  # La Lonja
    "07003": 5500,  # Paseo Marítimo
    "07004": 4200,  # Son Armadans
    "07005": 3800,  # Son Cotoner
    "07006": 3500,  # Son Rapinya
    "07007": 4500,  # El Terreno
    "07008": 3200,  # Son Espanyolet
    "07009": 3000,  # Son Rullán
    "07010": 2800,  # Son Gotleu
    "07011": 2600,  # Virgen de Lluc
    "07012": 2400,  # Camp Rodó
    "07013": 2800,  # Pere Garau
    "07014": 3500,  # El Molinar
    "07015": 3800,  # Coll d'en Rabassa
    # Other municipalities (averages)
    "calvia": 6500,
    "andratx": 5500,
    "soller": 4800,
    "pollensa": 4500,
    "alcudia": 4200,
    "manacor": 2800,
    "inca": 2400,
    "llucmajor": 3000,
    "default": 4000,  # Mallorca average
}

# Auction analysis thresholds
ANALYSIS_THRESHOLDS = {
    "good_deal_discount": 0.25,      # 25% below market = good deal
    "opportunity_discount": 0.35,    # 35% below market = great opportunity
    "min_transactions": 3,           # Minimum comparables for analysis
}

# Scraping configuration
SCRAPING = {
    "delay_between_requests": 2.0,   # seconds
    "max_retries": 3,
    "timeout": 30,
    "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
}

# Property types (Spanish)
PROPERTY_TYPES = {
    "vivienda": "Vivienda",
    "piso": "Piso",
    "apartamento": "Apartamento",
    "casa": "Casa",
    "chalet": "Chalet",
    "adosado": "Adosado",
    "atico": "Ático",
    "duplex": "Dúplex",
    "estudio": "Estudio",
    "local": "Local comercial",
    "oficina": "Oficina",
    "garaje": "Garaje",
    "trastero": "Trastero",
    "solar": "Solar",
    "finca": "Finca rústica",
    "nave": "Nave industrial",
}

# Auction status
AUCTION_STATUS = {
    "abierta": "Abierta",
    "celebrandose": "Celebrándose",
    "finalizada": "Finalizada",
    "cancelada": "Cancelada",
    "suspendida": "Suspendida",
    "desierta": "Desierta",
}

# Courts in Mallorca
COURTS = {
    "juzgado_1_palma": "Juzgado de 1ª Instancia nº1 de Palma",
    "juzgado_2_palma": "Juzgado de 1ª Instancia nº2 de Palma",
    "juzgado_mercantil_palma": "Juzgado de lo Mercantil de Palma",
    "juzgado_inca": "Juzgado de 1ª Instancia de Inca",
    "juzgado_manacor": "Juzgado de 1ª Instancia de Manacor",
}
