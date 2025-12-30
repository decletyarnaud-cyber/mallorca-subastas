"""
Data models for Mallorca Subastas
Based on the BOE Portal auction data structure
"""
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional, List
from enum import Enum


class PropertyType(Enum):
    """Property types in Spanish auctions"""
    VIVIENDA = "Vivienda"
    PISO = "Piso"
    APARTAMENTO = "Apartamento"
    CASA = "Casa"
    CHALET = "Chalet"
    ADOSADO = "Adosado"
    ATICO = "Ático"
    DUPLEX = "Dúplex"
    ESTUDIO = "Estudio"
    LOCAL = "Local comercial"
    OFICINA = "Oficina"
    GARAJE = "Garaje"
    TRASTERO = "Trastero"
    SOLAR = "Solar"
    FINCA = "Finca rústica"
    NAVE = "Nave industrial"
    OTRO = "Otro"


class AuctionStatus(Enum):
    """Auction status"""
    ABIERTA = "Abierta"
    CELEBRANDOSE = "Celebrándose"
    FINALIZADA = "Finalizada"
    CANCELADA = "Cancelada"
    SUSPENDIDA = "Suspendida"
    DESIERTA = "Desierta"


class AuctionType(Enum):
    """Type of auction procedure"""
    JUDICIAL = "Judicial"
    NOTARIAL = "Notarial"
    HACIENDA = "Hacienda"  # Tax authority
    SEGURIDAD_SOCIAL = "Seguridad Social"
    AYUNTAMIENTO = "Ayuntamiento"  # Municipal


@dataclass
class Subasta:
    """
    Main auction model - representing a property auction from BOE Portal

    Nomenclature follows Spanish auction terminology:
    - subasta = auction
    - valor_tasacion = appraisal value
    - valor_subasta = auction starting price
    - precio_adjudicacion = final sale price
    - puja = bid
    - deposito = deposit required
    """
    # Identification
    id: Optional[int] = None
    boe_id: str = ""  # BOE reference number (e.g., SUB-JA-2024-123456)
    source: str = "BOE"
    url: str = ""

    # Location
    direccion: str = ""  # Full address
    codigo_postal: str = ""
    municipio: str = ""  # Municipality (Palma, Calvià, etc.)
    provincia: str = "Illes Balears"

    # Property details
    tipo_bien: PropertyType = PropertyType.OTRO
    descripcion: str = ""
    superficie: Optional[float] = None  # m²
    habitaciones: Optional[int] = None
    banos: Optional[int] = None
    planta: Optional[str] = None  # Floor
    ano_construccion: Optional[int] = None
    referencia_catastral: str = ""  # Cadastral reference

    # Auction details
    tipo_subasta: AuctionType = AuctionType.JUDICIAL
    juzgado: str = ""  # Court name
    numero_procedimiento: str = ""  # Case number

    # Dates
    fecha_inicio: Optional[date] = None  # Auction start date
    fecha_fin: Optional[date] = None  # Auction end date
    fecha_publicacion: Optional[date] = None

    # Prices
    valor_tasacion: Optional[float] = None  # Appraisal value
    valor_subasta: Optional[float] = None  # Starting price (usually 70% of tasacion)
    deposito_requerido: Optional[float] = None  # Required deposit (usually 5%)
    precio_adjudicacion: Optional[float] = None  # Final sale price (if sold)

    # Bid information
    tiene_pujas: bool = False  # Has bids
    numero_pujas: int = 0
    puja_mas_alta: Optional[float] = None

    # Status
    estado: AuctionStatus = AuctionStatus.ABIERTA
    ocupado: Optional[bool] = None  # Is property occupied?
    cargas: Optional[float] = None  # Existing charges/debts on property

    # Analysis (calculated fields)
    precio_mercado_estimado: Optional[float] = None
    precio_m2_mercado: Optional[float] = None
    descuento_porcentaje: Optional[float] = None  # Discount vs market
    puntuacion_oportunidad: Optional[float] = None  # 0-100 score

    # Metadata
    fotos: List[str] = field(default_factory=list)
    documentos: List[str] = field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        """Calculate derived fields"""
        if self.valor_tasacion and self.superficie and self.superficie > 0:
            self.precio_m2_mercado = self.valor_tasacion / self.superficie


@dataclass
class MarketPrice:
    """Market price reference data by location"""
    id: Optional[int] = None
    municipio: str = ""
    zona: str = ""  # District/neighborhood
    codigo_postal: str = ""
    precio_m2_venta: float = 0.0  # Sale price per m²
    precio_m2_alquiler: Optional[float] = None  # Rental price per m²
    fecha_actualizacion: Optional[date] = None
    fuente: str = ""  # Data source (Idealista, INE, etc.)
    created_at: Optional[datetime] = None


@dataclass
class AdjudicationResult:
    """
    Historical auction results for market analysis
    Similar to French adjudication_results but adapted for Spanish system
    """
    id: Optional[int] = None
    boe_id: str = ""
    source: str = ""
    source_url: str = ""

    fecha_adjudicacion: Optional[date] = None
    direccion: str = ""
    codigo_postal: str = ""
    municipio: str = ""

    tipo_bien: str = ""
    superficie: Optional[float] = None

    valor_tasacion: Optional[float] = None
    precio_adjudicacion: float = 0.0
    precio_m2: Optional[float] = None

    porcentaje_tasacion: Optional[float] = None  # % of appraisal achieved

    juzgado: str = ""
    created_at: Optional[datetime] = None
