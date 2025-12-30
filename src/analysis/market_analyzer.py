"""
Market analysis for Mallorca real estate auctions
Compares auction prices with market references
"""
from typing import Optional, Dict, Any, List
from datetime import date
from loguru import logger

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config.settings import MARKET_PRICES_M2, ANALYSIS_THRESHOLDS
from src.storage.database import Database
from src.storage.models import Subasta


class MarketAnalyzer:
    """Analyzes auction opportunities vs market prices"""

    def __init__(self, db: Optional[Database] = None):
        self.db = db or Database()

    def get_market_price_m2(self, municipio: str, zona: Optional[str] = None) -> float:
        """
        Get market price per m² for a location

        Priority:
        1. Database market prices (most recent)
        2. Config reference prices
        3. Default average
        """
        # Try database first
        db_price = self.db.get_market_price(municipio, zona)
        if db_price:
            return db_price

        # Try config
        municipio_lower = municipio.lower()
        for key, price in MARKET_PRICES_M2.items():
            if key.lower() in municipio_lower or municipio_lower in key.lower():
                return price

        # Default
        return MARKET_PRICES_M2.get("default", 4000)

    def analyze_subasta(self, subasta: Subasta) -> Dict[str, Any]:
        """
        Analyze an auction for opportunity scoring

        Returns dict with:
        - precio_mercado_estimado: Estimated market price
        - precio_m2_mercado: Market price per m²
        - descuento_porcentaje: Discount vs market
        - puntuacion_oportunidad: Opportunity score 0-100
        - analisis: Text analysis
        """
        result = {
            "precio_mercado_estimado": None,
            "precio_m2_mercado": None,
            "descuento_porcentaje": None,
            "puntuacion_oportunidad": None,
            "analisis": "",
        }

        if not subasta.superficie or subasta.superficie <= 0:
            result["analisis"] = "Superficie no disponible - análisis imposible"
            return result

        if not subasta.valor_subasta:
            result["analisis"] = "Precio de subasta no disponible"
            return result

        # Get market reference
        precio_m2_mercado = self.get_market_price_m2(
            subasta.municipio,
            subasta.codigo_postal
        )
        result["precio_m2_mercado"] = precio_m2_mercado

        # Calculate estimated market price
        precio_mercado = precio_m2_mercado * subasta.superficie
        result["precio_mercado_estimado"] = precio_mercado

        # Calculate auction price per m²
        precio_m2_subasta = subasta.valor_subasta / subasta.superficie

        # Calculate discount
        descuento = ((precio_mercado - subasta.valor_subasta) / precio_mercado) * 100
        result["descuento_porcentaje"] = round(descuento, 1)

        # Calculate opportunity score (0-100)
        score = self._calculate_score(subasta, descuento)
        result["puntuacion_oportunidad"] = score

        # Generate analysis text
        result["analisis"] = self._generate_analysis(
            subasta, precio_mercado, precio_m2_mercado, precio_m2_subasta, descuento, score
        )

        return result

    def _calculate_score(self, subasta: Subasta, descuento: float) -> float:
        """Calculate opportunity score 0-100"""
        score = 50.0  # Base score

        # Discount factor (major component)
        if descuento >= 35:
            score += 30
        elif descuento >= 25:
            score += 20
        elif descuento >= 15:
            score += 10
        elif descuento >= 0:
            score += descuento / 3
        else:
            # Above market price
            score += descuento  # Negative adjustment

        # Occupancy factor
        if subasta.ocupado is False:
            score += 10  # Libre = bonus
        elif subasta.ocupado is True:
            score -= 10  # Ocupado = penalty

        # Charges factor
        if subasta.cargas:
            if subasta.valor_subasta:
                cargas_ratio = subasta.cargas / subasta.valor_subasta
                if cargas_ratio > 0.2:
                    score -= 15
                elif cargas_ratio > 0.1:
                    score -= 10
                else:
                    score -= 5

        # Bid activity factor
        if subasta.tiene_pujas:
            # Has competition - slightly negative for opportunity
            score -= min(subasta.numero_pujas * 2, 10)

        # Time factor
        if subasta.fecha_fin:
            dias_restantes = (subasta.fecha_fin - date.today()).days
            if dias_restantes > 10:
                score += 5  # Time to research
            elif dias_restantes < 3:
                score -= 5  # Limited time

        # Clamp score
        return max(0, min(100, score))

    def _generate_analysis(
        self,
        subasta: Subasta,
        precio_mercado: float,
        precio_m2_mercado: float,
        precio_m2_subasta: float,
        descuento: float,
        score: float
    ) -> str:
        """Generate text analysis"""
        lines = []

        # Price comparison
        if descuento >= 35:
            lines.append(f"🔥 OPORTUNIDAD EXCEPCIONAL: {descuento:.0f}% por debajo del mercado")
        elif descuento >= 25:
            lines.append(f"⭐ Buena oportunidad: {descuento:.0f}% por debajo del mercado")
        elif descuento >= 15:
            lines.append(f"👍 Precio interesante: {descuento:.0f}% por debajo del mercado")
        elif descuento >= 0:
            lines.append(f"Precio cercano al mercado: {descuento:.0f}% por debajo")
        else:
            lines.append(f"⚠️ Precio SUPERIOR al mercado: {abs(descuento):.0f}% más caro")

        lines.append(f"\nPrecio subasta: {subasta.valor_subasta:,.0f}€ ({precio_m2_subasta:,.0f}€/m²)")
        lines.append(f"Estimación mercado: {precio_mercado:,.0f}€ ({precio_m2_mercado:,.0f}€/m²)")

        # Warnings
        if subasta.ocupado is True:
            lines.append("\n⚠️ INMUEBLE OCUPADO - puede requerir desahucio")

        if subasta.cargas and subasta.cargas > 0:
            lines.append(f"\n⚠️ Cargas: {subasta.cargas:,.0f}€ a asumir por el comprador")

        if subasta.tiene_pujas:
            lines.append(f"\n📊 Competencia: {subasta.numero_pujas} pujas registradas")

        # Score interpretation
        if score >= 80:
            lines.append(f"\n🏆 Puntuación: {score:.0f}/100 - Muy recomendable")
        elif score >= 60:
            lines.append(f"\n✅ Puntuación: {score:.0f}/100 - Recomendable")
        elif score >= 40:
            lines.append(f"\nℹ️ Puntuación: {score:.0f}/100 - Evaluar con cuidado")
        else:
            lines.append(f"\n⛔ Puntuación: {score:.0f}/100 - No recomendable")

        return "\n".join(lines)

    def analyze_all_active(self) -> List[Dict[str, Any]]:
        """Analyze all active auctions"""
        subastas = self.db.get_active_subastas()
        results = []

        for subasta in subastas:
            analysis = self.analyze_subasta(subasta)

            # Update subasta with analysis
            subasta.precio_mercado_estimado = analysis["precio_mercado_estimado"]
            subasta.precio_m2_mercado = analysis["precio_m2_mercado"]
            subasta.descuento_porcentaje = analysis["descuento_porcentaje"]
            subasta.puntuacion_oportunidad = analysis["puntuacion_oportunidad"]

            self.db.save_subasta(subasta)

            results.append({
                "subasta": subasta,
                "analysis": analysis
            })

        return results

    def get_top_opportunities(self, limit: int = 10) -> List[Subasta]:
        """Get top opportunities by score"""
        self.analyze_all_active()
        return self.db.get_top_opportunities(limit)
