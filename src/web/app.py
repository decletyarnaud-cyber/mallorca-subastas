"""
Mallorca Subastas - Interface Web
Suivi des enchères immobilières à Mallorca, Îles Baléares
"""
import streamlit as st
import pandas as pd
from datetime import date, timedelta
from typing import Optional
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.storage.database import Database
from src.storage.models import AuctionStatus, PropertyType
from config.settings import MUNICIPALITIES, MARKET_PRICES_M2


# Page configuration
st.set_page_config(
    page_title="Mallorca Subastas",
    page_icon="🏝️",
    layout="wide",
    initial_sidebar_state="expanded"
)


@st.cache_resource
def get_database():
    """Get database instance (cached)"""
    return Database()


def format_price(price: Optional[float]) -> str:
    """Format price in euros"""
    if price is None:
        return "-"
    return f"{price:,.0f} €".replace(",", " ")


def format_price_m2(price: Optional[float]) -> str:
    """Format price per m²"""
    if price is None:
        return "-"
    return f"{price:,.0f} €/m²".replace(",", " ")


def calculate_discount(valor_subasta: float, valor_mercado: float) -> float:
    """Calculate discount percentage vs market price"""
    if not valor_mercado or valor_mercado == 0:
        return 0
    return ((valor_mercado - valor_subasta) / valor_mercado) * 100


def get_opportunity_badge(discount: float) -> str:
    """Get badge based on discount percentage"""
    if discount >= 35:
        return "🔥 Opportunité exceptionnelle"
    elif discount >= 25:
        return "⭐ Bonne opportunité"
    elif discount >= 15:
        return "👍 Intéressant"
    else:
        return ""


def main():
    """Main application"""

    # Sidebar
    with st.sidebar:
        st.image("https://upload.wikimedia.org/wikipedia/commons/thumb/5/5e/Flag_of_the_Balearic_Islands.svg/200px-Flag_of_the_Balearic_Islands.svg.png", width=100)
        st.title("🏝️ Mallorca Subastas")
        st.markdown("*Enchères immobilières à Mallorca*")

        st.markdown("---")

        # Navigation
        page = st.radio(
            "Navigation",
            ["🏠 Enchères Actives", "📊 Analyse des Prix", "📈 Résultats Adjudication", "⚙️ Réglages"],
            label_visibility="collapsed"
        )

        st.markdown("---")

        # Quick stats
        db = get_database()
        stats = db.get_stats()

        st.metric("Total Enchères", stats.get("total_subastas", 0))
        st.metric("Actives", stats.get("activas", 0))
        st.metric("Résultats historiques", stats.get("total_adjudicaciones", 0))

        st.markdown("---")
        st.markdown("""
        **Sources de données :**
        - [Portal Subastas BOE](https://subastas.boe.es)
        - [Idealista](https://www.idealista.com)
        """)

    # Main content
    if "Enchères Actives" in page:
        show_active_auctions()
    elif "Analyse des Prix" in page:
        show_price_analysis()
    elif "Résultats" in page:
        show_adjudication_results()
    elif "Réglages" in page:
        show_settings()


def show_active_auctions():
    """Display active auctions"""
    st.header("🏠 Enchères Actives à Mallorca")

    db = get_database()

    # Filters
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        municipio_filter = st.selectbox(
            "Municipalité",
            ["Toutes"] + list(MUNICIPALITIES.values()),
            key="municipio_filter"
        )

    with col2:
        tipo_filter = st.selectbox(
            "Type de bien",
            ["Tous", "Vivienda", "Piso", "Casa", "Chalet", "Apartamento", "Local", "Garaje"],
            key="tipo_filter"
        )

    with col3:
        precio_max = st.number_input(
            "Prix maximum (€)",
            min_value=0,
            max_value=5000000,
            value=500000,
            step=50000,
            key="precio_max"
        )

    with col4:
        ordenar = st.selectbox(
            "Trier par",
            ["Date fin (prochaines)", "Prix (croissant)", "Décote (décroissant)"],
            key="ordenar"
        )

    # Get auctions
    subastas = db.get_active_subastas()

    # Apply filters
    filtered = []
    for s in subastas:
        if municipio_filter != "Toutes" and s.municipio != municipio_filter:
            continue
        if tipo_filter != "Tous" and s.tipo_bien.value != tipo_filter:
            continue
        if s.valor_subasta and s.valor_subasta > precio_max:
            continue
        filtered.append(s)

    # Display results
    st.markdown(f"**{len(filtered)} enchères trouvées**")

    if not filtered:
        st.info("Aucune enchère active correspondant aux filtres. Exécutez le scraper pour obtenir des données.")

        with st.expander("Comment obtenir des données"):
            st.code("""
# Exécuter le scraper BOE
python -m src.scrapers.boe_scraper

# Ou depuis le répertoire du projet
cd /Users/ade/Documents/mallorca-subastas
python main.py scrape
            """)
        return

    # Display auctions as cards
    for subasta in filtered:
        with st.container():
            col1, col2, col3 = st.columns([3, 2, 1])

            with col1:
                st.markdown(f"### {subasta.tipo_bien.value}")
                st.markdown(f"📍 **{subasta.direccion or 'Adresse non disponible'}**")
                st.markdown(f"*{subasta.municipio}, {subasta.codigo_postal or ''}*")

                if subasta.superficie:
                    st.markdown(f"📐 {subasta.superficie:.0f} m²")
                if subasta.habitaciones:
                    st.markdown(f"🛏️ {subasta.habitaciones} chambres")

            with col2:
                st.markdown("**Prix :**")
                st.markdown(f"- Estimation : {format_price(subasta.valor_tasacion)}")
                st.markdown(f"- **Mise à prix : {format_price(subasta.valor_subasta)}**")
                if subasta.deposito_requerido:
                    st.markdown(f"- Dépôt : {format_price(subasta.deposito_requerido)}")

                # Calculate discount vs market
                market_price = MARKET_PRICES_M2.get("default", 4000)
                if subasta.superficie and subasta.valor_subasta:
                    precio_m2_subasta = subasta.valor_subasta / subasta.superficie
                    descuento = calculate_discount(precio_m2_subasta, market_price)
                    badge = get_opportunity_badge(descuento)
                    if badge:
                        st.markdown(f"**{badge}**")
                        st.markdown(f"*{descuento:.0f}% sous le marché*")

            with col3:
                if subasta.fecha_fin:
                    dias_restantes = (subasta.fecha_fin - date.today()).days
                    if dias_restantes > 0:
                        st.metric("Clôture dans", f"{dias_restantes} jours")
                    else:
                        st.warning("Clôturée")

                st.markdown(f"Statut : **{subasta.estado.value}**")

                if subasta.tiene_pujas:
                    st.success(f"✓ {subasta.numero_pujas} enchères")
                else:
                    st.info("Sans enchères")

                if subasta.url:
                    st.link_button("Voir sur BOE", subasta.url)

            st.markdown("---")


def show_price_analysis():
    """Display price analysis by municipality"""
    st.header("📊 Analyse des Prix par Zone")
    st.markdown("*Comparaison des prix d'enchère vs marché à Mallorca*")

    db = get_database()

    # Market price reference
    st.subheader("Prix de marché de référence (€/m²)")

    market_data = []
    for location, price in MARKET_PRICES_M2.items():
        if location != "default":
            market_data.append({
                "Zone": location,
                "Prix €/m²": format_price_m2(price),
            })

    if market_data:
        df = pd.DataFrame(market_data)
        st.dataframe(df, width="stretch", hide_index=True)

    st.markdown("---")

    # Auction prices vs market
    st.subheader("Prix d'enchère vs marché")

    subastas = db.get_all_subastas(limit=500)

    if subastas:
        comparison_data = []
        for s in subastas:
            if s.superficie and s.valor_subasta and s.superficie > 0:
                precio_m2 = s.valor_subasta / s.superficie
                market = MARKET_PRICES_M2.get("default", 4000)
                descuento = calculate_discount(precio_m2, market)

                comparison_data.append({
                    "Municipalité": s.municipio,
                    "Type": s.tipo_bien.value,
                    "Surface": f"{s.superficie:.0f} m²",
                    "Prix enchère": format_price(s.valor_subasta),
                    "€/m² enchère": format_price_m2(precio_m2),
                    "€/m² marché": format_price_m2(market),
                    "Décote": f"{descuento:.1f}%",
                })

        if comparison_data:
            df = pd.DataFrame(comparison_data)
            st.dataframe(df, width="stretch", hide_index=True)
    else:
        st.info("Aucune donnée d'enchère. Exécutez le scraper pour obtenir des données.")


def show_adjudication_results():
    """Display historical adjudication results"""
    st.header("📈 Résultats d'Adjudication")
    st.markdown("*Prix réels de vente aux enchères passées*")

    db = get_database()

    # Stats by municipality
    stats = db.get_adjudicacion_stats_by_municipio()

    if stats:
        st.subheader("Statistiques par municipalité")

        data = []
        for s in stats:
            data.append({
                "Municipalité": s["municipio"] or "Non spécifié",
                "Nb ventes": s["nb_ventas"],
                "Prix moyen": format_price(s["precio_medio"]),
                "€/m² moyen": format_price_m2(s["precio_m2_medio"]) if s.get("precio_m2_medio") else "-",
                "% estimation": f"{s['porcentaje_medio']:.1f}%" if s.get("porcentaje_medio") else "-",
            })

        df = pd.DataFrame(data)
        st.dataframe(df, width="stretch", hide_index=True)
    else:
        st.warning("Aucun résultat d'adjudication enregistré.")

    # Manual entry form
    st.markdown("---")
    st.subheader("➕ Ajouter un résultat d'adjudication")

    with st.expander("Formulaire de saisie manuelle"):
        col1, col2 = st.columns(2)

        with col1:
            adj_fecha = st.date_input("Date d'adjudication")
            adj_direccion = st.text_input("Adresse")
            adj_municipio = st.selectbox("Municipalité", list(MUNICIPALITIES.values()))
            adj_cp = st.text_input("Code postal", max_chars=5)

        with col2:
            adj_tipo = st.selectbox("Type de bien", ["Vivienda", "Piso", "Casa", "Chalet", "Local", "Garaje"])
            adj_superficie = st.number_input("Surface (m²)", min_value=0.0, step=1.0)
            adj_tasacion = st.number_input("Valeur estimation (€)", min_value=0.0, step=1000.0)
            adj_precio = st.number_input("Prix d'adjudication (€)", min_value=0.0, step=1000.0)

        if st.button("Enregistrer le résultat"):
            if adj_municipio and adj_precio > 0:
                result = db.save_adjudicacion(
                    source="Saisie manuelle",
                    precio_adjudicacion=adj_precio,
                    codigo_postal=adj_cp if adj_cp else None,
                    municipio=adj_municipio,
                    fecha_adjudicacion=adj_fecha,
                    direccion=adj_direccion if adj_direccion else None,
                    tipo_bien=adj_tipo,
                    superficie=adj_superficie if adj_superficie > 0 else None,
                    valor_tasacion=adj_tasacion if adj_tasacion > 0 else None,
                )
                if result:
                    st.success("Résultat enregistré avec succès")
                    st.rerun()
                else:
                    st.warning("Le résultat existe déjà ou une erreur s'est produite")
            else:
                st.error("Complétez au moins la municipalité et le prix")


def show_settings():
    """Display settings and methodology"""
    st.header("⚙️ Configuration et Méthodologie")

    st.subheader("📚 Sources de données")

    st.markdown("""
    ### Portail des Enchères BOE

    Le [Portail des Enchères du BOE](https://subastas.boe.es) est la plateforme officielle du gouvernement espagnol
    pour toutes les enchères judiciaires et institutionnelles.

    **Informations disponibles :**
    - Adresse et localisation du bien
    - Valeur d'estimation et prix de départ
    - Dates de début et fin de l'enchère
    - Statut de l'enchère (ouverte, en cours, terminée)
    - Nombre d'offres et offre la plus haute
    - Tribunal et numéro de procédure
    - Documentation (édits, expertises)

    **Limitations :**
    - Les résultats d'adjudication ne sont pas toujours publiés
    - Certaines enchères ont des informations incomplètes
    - Les photos ne sont pas toujours disponibles

    ---

    ### Prix de marché

    Les prix de référence proviennent de :
    - **Idealista** - Portail immobilier leader en Espagne
    - **INE** - Institut National de Statistique
    - **Notaires** - Statistiques de transactions

    **Prix actuels à Mallorca :**
    - Palma de Mallorca : ~4 700 €/m² (moyenne)
    - Calvià : ~6 500 €/m²
    - Zones rurales : ~2 500-3 000 €/m²

    ---

    ### Comment participer aux enchères BOE

    1. **Inscription** : Obtenir un certificat numérique ou Cl@ve
    2. **Dépôt** : Consigner 5% de la valeur de l'enchère (min 76h avant clôture)
    3. **Enchérir** : Faire des offres en ligne pendant la période d'enchère
    4. **Adjudication** : Si vous gagnez, payer les 95% restants en 20-40 jours
    5. **Formalisation** : Acte notarié et enregistrement

    **Frais supplémentaires :**
    - ITP (Impôt Transmissions Patrimoniales) : 8-10%
    - Notaire et registre : ~1-2%
    - Éventuelles charges en cours
    """)

    st.markdown("---")

    st.subheader("🔧 Exécuter le scraper")

    st.code("""
# Scraper le portail BOE pour les Îles Baléares
cd /Users/ade/Documents/mallorca-subastas
python main.py scrape

# Ou directement
python -m src.scrapers.boe_scraper
    """)

    if st.button("Informations base de données"):
        db = get_database()
        stats = db.get_stats()
        st.json(stats)


if __name__ == "__main__":
    main()
