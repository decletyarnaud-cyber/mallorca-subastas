"""
SQLite database module for Mallorca Subastas
"""
import sqlite3
import json
from datetime import datetime, date
from pathlib import Path
from typing import List, Optional, Dict, Any
from contextlib import contextmanager
from loguru import logger

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from config.settings import DATABASE_PATH
from src.storage.models import Subasta, PropertyType, AuctionStatus, AuctionType, AdjudicationResult


class Database:
    """SQLite database for storing auction data"""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or DATABASE_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_database()

    @contextmanager
    def get_connection(self):
        """Get database connection context manager"""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_database(self):
        """Initialize database tables"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Main auctions table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS subastas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    boe_id TEXT UNIQUE,
                    source TEXT NOT NULL DEFAULT 'BOE',
                    url TEXT,

                    -- Location
                    direccion TEXT,
                    codigo_postal TEXT,
                    municipio TEXT,
                    provincia TEXT DEFAULT 'Illes Balears',

                    -- Property details
                    tipo_bien TEXT,
                    descripcion TEXT,
                    superficie REAL,
                    habitaciones INTEGER,
                    banos INTEGER,
                    planta TEXT,
                    ano_construccion INTEGER,
                    referencia_catastral TEXT,

                    -- Auction details
                    tipo_subasta TEXT DEFAULT 'Judicial',
                    juzgado TEXT,
                    numero_procedimiento TEXT,

                    -- Dates
                    fecha_inicio DATE,
                    fecha_fin DATE,
                    fecha_publicacion DATE,

                    -- Prices
                    valor_tasacion REAL,
                    valor_subasta REAL,
                    deposito_requerido REAL,
                    precio_adjudicacion REAL,

                    -- Bid info
                    tiene_pujas BOOLEAN DEFAULT 0,
                    numero_pujas INTEGER DEFAULT 0,
                    puja_mas_alta REAL,

                    -- Status
                    estado TEXT DEFAULT 'Abierta',
                    ocupado BOOLEAN,
                    cargas REAL,

                    -- Analysis
                    precio_mercado_estimado REAL,
                    precio_m2_mercado REAL,
                    descuento_porcentaje REAL,
                    puntuacion_oportunidad REAL,

                    -- Media
                    fotos TEXT,  -- JSON array
                    documentos TEXT,  -- JSON array

                    -- Metadata
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Adjudication results (historical sales)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS adjudicaciones (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    boe_id TEXT,
                    source TEXT NOT NULL,
                    source_url TEXT,

                    fecha_adjudicacion DATE,
                    direccion TEXT,
                    codigo_postal TEXT,
                    municipio TEXT,

                    tipo_bien TEXT,
                    superficie REAL,

                    valor_tasacion REAL,
                    precio_adjudicacion REAL NOT NULL,
                    precio_m2 REAL,
                    porcentaje_tasacion REAL,

                    juzgado TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                    UNIQUE(source, codigo_postal, fecha_adjudicacion, precio_adjudicacion)
                )
            """)

            # Market prices reference table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS precios_mercado (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    municipio TEXT NOT NULL,
                    zona TEXT,
                    codigo_postal TEXT,
                    precio_m2_venta REAL NOT NULL,
                    precio_m2_alquiler REAL,
                    fecha_actualizacion DATE,
                    fuente TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                    UNIQUE(municipio, zona, codigo_postal)
                )
            """)

            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_subastas_municipio ON subastas(municipio)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_subastas_estado ON subastas(estado)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_subastas_fecha_fin ON subastas(fecha_fin)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_subastas_score ON subastas(puntuacion_oportunidad)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_adj_municipio ON adjudicaciones(municipio)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_adj_fecha ON adjudicaciones(fecha_adjudicacion)")

            logger.info(f"Database initialized at {self.db_path}")

    # ===== SUBASTAS (AUCTIONS) =====

    def save_subasta(self, subasta: Subasta) -> int:
        """Save or update an auction"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            fotos_json = json.dumps(subasta.fotos) if subasta.fotos else None
            docs_json = json.dumps(subasta.documentos) if subasta.documentos else None

            if subasta.id:
                cursor.execute("""
                    UPDATE subastas SET
                        boe_id = ?, source = ?, url = ?,
                        direccion = ?, codigo_postal = ?, municipio = ?, provincia = ?,
                        tipo_bien = ?, descripcion = ?, superficie = ?,
                        habitaciones = ?, banos = ?, planta = ?,
                        ano_construccion = ?, referencia_catastral = ?,
                        tipo_subasta = ?, juzgado = ?, numero_procedimiento = ?,
                        fecha_inicio = ?, fecha_fin = ?, fecha_publicacion = ?,
                        valor_tasacion = ?, valor_subasta = ?, deposito_requerido = ?,
                        precio_adjudicacion = ?,
                        tiene_pujas = ?, numero_pujas = ?, puja_mas_alta = ?,
                        estado = ?, ocupado = ?, cargas = ?,
                        precio_mercado_estimado = ?, precio_m2_mercado = ?,
                        descuento_porcentaje = ?, puntuacion_oportunidad = ?,
                        fotos = ?, documentos = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (
                    subasta.boe_id, subasta.source, subasta.url,
                    subasta.direccion, subasta.codigo_postal, subasta.municipio, subasta.provincia,
                    subasta.tipo_bien.value if subasta.tipo_bien else None,
                    subasta.descripcion, subasta.superficie,
                    subasta.habitaciones, subasta.banos, subasta.planta,
                    subasta.ano_construccion, subasta.referencia_catastral,
                    subasta.tipo_subasta.value if subasta.tipo_subasta else None,
                    subasta.juzgado, subasta.numero_procedimiento,
                    subasta.fecha_inicio.isoformat() if subasta.fecha_inicio else None,
                    subasta.fecha_fin.isoformat() if subasta.fecha_fin else None,
                    subasta.fecha_publicacion.isoformat() if subasta.fecha_publicacion else None,
                    subasta.valor_tasacion, subasta.valor_subasta, subasta.deposito_requerido,
                    subasta.precio_adjudicacion,
                    subasta.tiene_pujas, subasta.numero_pujas, subasta.puja_mas_alta,
                    subasta.estado.value if subasta.estado else None,
                    subasta.ocupado, subasta.cargas,
                    subasta.precio_mercado_estimado, subasta.precio_m2_mercado,
                    subasta.descuento_porcentaje, subasta.puntuacion_oportunidad,
                    fotos_json, docs_json,
                    subasta.id
                ))
                return subasta.id
            else:
                cursor.execute("""
                    INSERT OR REPLACE INTO subastas (
                        boe_id, source, url,
                        direccion, codigo_postal, municipio, provincia,
                        tipo_bien, descripcion, superficie,
                        habitaciones, banos, planta,
                        ano_construccion, referencia_catastral,
                        tipo_subasta, juzgado, numero_procedimiento,
                        fecha_inicio, fecha_fin, fecha_publicacion,
                        valor_tasacion, valor_subasta, deposito_requerido,
                        precio_adjudicacion,
                        tiene_pujas, numero_pujas, puja_mas_alta,
                        estado, ocupado, cargas,
                        precio_mercado_estimado, precio_m2_mercado,
                        descuento_porcentaje, puntuacion_oportunidad,
                        fotos, documentos
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    subasta.boe_id, subasta.source, subasta.url,
                    subasta.direccion, subasta.codigo_postal, subasta.municipio, subasta.provincia,
                    subasta.tipo_bien.value if subasta.tipo_bien else None,
                    subasta.descripcion, subasta.superficie,
                    subasta.habitaciones, subasta.banos, subasta.planta,
                    subasta.ano_construccion, subasta.referencia_catastral,
                    subasta.tipo_subasta.value if subasta.tipo_subasta else None,
                    subasta.juzgado, subasta.numero_procedimiento,
                    subasta.fecha_inicio.isoformat() if subasta.fecha_inicio else None,
                    subasta.fecha_fin.isoformat() if subasta.fecha_fin else None,
                    subasta.fecha_publicacion.isoformat() if subasta.fecha_publicacion else None,
                    subasta.valor_tasacion, subasta.valor_subasta, subasta.deposito_requerido,
                    subasta.precio_adjudicacion,
                    subasta.tiene_pujas, subasta.numero_pujas, subasta.puja_mas_alta,
                    subasta.estado.value if subasta.estado else None,
                    subasta.ocupado, subasta.cargas,
                    subasta.precio_mercado_estimado, subasta.precio_m2_mercado,
                    subasta.descuento_porcentaje, subasta.puntuacion_oportunidad,
                    fotos_json, docs_json
                ))
                return cursor.lastrowid

    def _row_to_subasta(self, row) -> Subasta:
        """Convert database row to Subasta object"""
        fotos = json.loads(row["fotos"]) if row["fotos"] else []
        docs = json.loads(row["documentos"]) if row["documentos"] else []

        return Subasta(
            id=row["id"],
            boe_id=row["boe_id"] or "",
            source=row["source"] or "BOE",
            url=row["url"] or "",
            direccion=row["direccion"] or "",
            codigo_postal=row["codigo_postal"] or "",
            municipio=row["municipio"] or "",
            provincia=row["provincia"] or "Illes Balears",
            tipo_bien=PropertyType(row["tipo_bien"]) if row["tipo_bien"] else PropertyType.OTRO,
            descripcion=row["descripcion"] or "",
            superficie=row["superficie"],
            habitaciones=row["habitaciones"],
            banos=row["banos"],
            planta=row["planta"],
            ano_construccion=row["ano_construccion"],
            referencia_catastral=row["referencia_catastral"] or "",
            tipo_subasta=AuctionType(row["tipo_subasta"]) if row["tipo_subasta"] else AuctionType.JUDICIAL,
            juzgado=row["juzgado"] or "",
            numero_procedimiento=row["numero_procedimiento"] or "",
            fecha_inicio=date.fromisoformat(row["fecha_inicio"]) if row["fecha_inicio"] else None,
            fecha_fin=date.fromisoformat(row["fecha_fin"]) if row["fecha_fin"] else None,
            fecha_publicacion=date.fromisoformat(row["fecha_publicacion"]) if row["fecha_publicacion"] else None,
            valor_tasacion=row["valor_tasacion"],
            valor_subasta=row["valor_subasta"],
            deposito_requerido=row["deposito_requerido"],
            precio_adjudicacion=row["precio_adjudicacion"],
            tiene_pujas=bool(row["tiene_pujas"]),
            numero_pujas=row["numero_pujas"] or 0,
            puja_mas_alta=row["puja_mas_alta"],
            estado=AuctionStatus(row["estado"]) if row["estado"] else AuctionStatus.ABIERTA,
            ocupado=bool(row["ocupado"]) if row["ocupado"] is not None else None,
            cargas=row["cargas"],
            precio_mercado_estimado=row["precio_mercado_estimado"],
            precio_m2_mercado=row["precio_m2_mercado"],
            descuento_porcentaje=row["descuento_porcentaje"],
            puntuacion_oportunidad=row["puntuacion_oportunidad"],
            fotos=fotos,
            documentos=docs,
        )

    def get_subasta(self, subasta_id: int) -> Optional[Subasta]:
        """Get auction by ID"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM subastas WHERE id = ?", (subasta_id,))
            row = cursor.fetchone()
            return self._row_to_subasta(row) if row else None

    def get_all_subastas(
        self,
        estado: Optional[AuctionStatus] = None,
        municipio: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Subasta]:
        """Get all auctions with optional filtering"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            conditions = ["1=1"]
            params = []

            if estado:
                conditions.append("estado = ?")
                params.append(estado.value)

            if municipio:
                conditions.append("municipio LIKE ?")
                params.append(f"%{municipio}%")

            query = f"""
                SELECT * FROM subastas
                WHERE {' AND '.join(conditions)}
                ORDER BY fecha_fin ASC
                LIMIT ? OFFSET ?
            """
            params.extend([limit, offset])

            cursor.execute(query, params)
            return [self._row_to_subasta(row) for row in cursor.fetchall()]

    def get_active_subastas(self) -> List[Subasta]:
        """Get currently active auctions"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM subastas
                WHERE estado IN ('Abierta', 'Celebrándose')
                AND fecha_fin >= date('now')
                ORDER BY fecha_fin ASC
            """)
            return [self._row_to_subasta(row) for row in cursor.fetchall()]

    def get_top_opportunities(self, limit: int = 10) -> List[Subasta]:
        """Get top opportunities by score"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM subastas
                WHERE puntuacion_oportunidad IS NOT NULL
                AND estado IN ('Abierta', 'Celebrándose')
                ORDER BY puntuacion_oportunidad DESC
                LIMIT ?
            """, (limit,))
            return [self._row_to_subasta(row) for row in cursor.fetchall()]

    # ===== ADJUDICACIONES (HISTORICAL RESULTS) =====

    def save_adjudicacion(
        self,
        source: str,
        precio_adjudicacion: float,
        codigo_postal: Optional[str] = None,
        municipio: Optional[str] = None,
        **kwargs
    ) -> Optional[int]:
        """Save an adjudication result"""
        precio_m2 = None
        if kwargs.get("superficie") and kwargs["superficie"] > 0:
            precio_m2 = round(precio_adjudicacion / kwargs["superficie"], 0)

        porcentaje = None
        if kwargs.get("valor_tasacion") and kwargs["valor_tasacion"] > 0:
            porcentaje = round((precio_adjudicacion / kwargs["valor_tasacion"]) * 100, 1)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("""
                    INSERT OR IGNORE INTO adjudicaciones
                    (boe_id, source, source_url, fecha_adjudicacion, direccion,
                     codigo_postal, municipio, tipo_bien, superficie,
                     valor_tasacion, precio_adjudicacion, precio_m2, porcentaje_tasacion, juzgado)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    kwargs.get("boe_id"),
                    source,
                    kwargs.get("source_url"),
                    kwargs.get("fecha_adjudicacion").isoformat() if kwargs.get("fecha_adjudicacion") else None,
                    kwargs.get("direccion"),
                    codigo_postal,
                    municipio,
                    kwargs.get("tipo_bien"),
                    kwargs.get("superficie"),
                    kwargs.get("valor_tasacion"),
                    precio_adjudicacion,
                    precio_m2,
                    porcentaje,
                    kwargs.get("juzgado")
                ))
                return cursor.lastrowid if cursor.rowcount > 0 else None
            except Exception as e:
                logger.error(f"Error saving adjudicacion: {e}")
                return None

    def get_adjudicacion_stats_by_municipio(self, municipio: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get aggregated adjudication stats by municipality"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            query = """
                SELECT
                    municipio,
                    COUNT(*) as nb_ventas,
                    AVG(precio_adjudicacion) as precio_medio,
                    AVG(precio_m2) as precio_m2_medio,
                    AVG(porcentaje_tasacion) as porcentaje_medio,
                    MIN(fecha_adjudicacion) as fecha_min,
                    MAX(fecha_adjudicacion) as fecha_max
                FROM adjudicaciones
                WHERE municipio IS NOT NULL
            """
            params = []

            if municipio:
                query += " AND municipio LIKE ?"
                params.append(f"%{municipio}%")

            query += " GROUP BY municipio ORDER BY nb_ventas DESC"

            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def get_adjudicacion_count(self) -> int:
        """Get total count of adjudication results"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM adjudicaciones")
            return cursor.fetchone()[0]

    # ===== MARKET PRICES =====

    def save_market_price(
        self,
        municipio: str,
        precio_m2_venta: float,
        zona: Optional[str] = None,
        codigo_postal: Optional[str] = None,
        precio_m2_alquiler: Optional[float] = None,
        fuente: str = "Idealista"
    ) -> Optional[int]:
        """Save or update market price reference"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO precios_mercado
                (municipio, zona, codigo_postal, precio_m2_venta, precio_m2_alquiler,
                 fecha_actualizacion, fuente)
                VALUES (?, ?, ?, ?, ?, date('now'), ?)
            """, (municipio, zona, codigo_postal, precio_m2_venta, precio_m2_alquiler, fuente))
            return cursor.lastrowid

    def get_market_price(self, municipio: str, zona: Optional[str] = None) -> Optional[float]:
        """Get market price per m² for a location"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            if zona:
                cursor.execute("""
                    SELECT precio_m2_venta FROM precios_mercado
                    WHERE municipio = ? AND zona = ?
                """, (municipio, zona))
            else:
                cursor.execute("""
                    SELECT AVG(precio_m2_venta) FROM precios_mercado
                    WHERE municipio = ?
                """, (municipio,))

            row = cursor.fetchone()
            return row[0] if row and row[0] else None

    # ===== STATISTICS =====

    def get_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            stats = {}

            cursor.execute("SELECT COUNT(*) FROM subastas")
            stats["total_subastas"] = cursor.fetchone()[0]

            cursor.execute("""
                SELECT estado, COUNT(*) as count
                FROM subastas GROUP BY estado
            """)
            stats["by_estado"] = {row["estado"]: row["count"] for row in cursor.fetchall()}

            cursor.execute("""
                SELECT municipio, COUNT(*) as count
                FROM subastas GROUP BY municipio ORDER BY count DESC LIMIT 10
            """)
            stats["by_municipio"] = {row["municipio"]: row["count"] for row in cursor.fetchall()}

            cursor.execute("""
                SELECT COUNT(*) FROM subastas
                WHERE estado IN ('Abierta', 'Celebrándose')
                AND fecha_fin >= date('now')
            """)
            stats["activas"] = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM adjudicaciones")
            stats["total_adjudicaciones"] = cursor.fetchone()[0]

            return stats
