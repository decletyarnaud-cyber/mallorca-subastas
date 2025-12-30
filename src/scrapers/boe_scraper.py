"""
Scraper for Portal de Subastas BOE (subastas.boe.es)
Official Spanish government auction portal
"""
import re
import time
from datetime import datetime, date, timedelta
from typing import List, Optional, Dict, Any
from urllib.parse import urljoin, urlencode
from bs4 import BeautifulSoup
import requests
from loguru import logger

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config.settings import BOE_PORTAL, SCRAPING, MUNICIPALITIES
from src.storage.models import Subasta, PropertyType, AuctionStatus, AuctionType
from src.storage.database import Database


class BOEScraper:
    """
    Scraper for BOE Auction Portal (subastas.boe.es)

    The BOE portal organizes auctions by:
    - Province (we focus on 07 = Illes Balears)
    - Asset type (inmuebles = real estate)
    - Status (open, closed, etc.)
    """

    BASE_URL = "https://subastas.boe.es"

    # Property type mapping from BOE to our model
    PROPERTY_TYPE_MAP = {
        "vivienda": PropertyType.VIVIENDA,
        "piso": PropertyType.PISO,
        "apartamento": PropertyType.APARTAMENTO,
        "casa": PropertyType.CASA,
        "chalet": PropertyType.CHALET,
        "adosado": PropertyType.ADOSADO,
        "ático": PropertyType.ATICO,
        "atico": PropertyType.ATICO,
        "dúplex": PropertyType.DUPLEX,
        "duplex": PropertyType.DUPLEX,
        "estudio": PropertyType.ESTUDIO,
        "local": PropertyType.LOCAL,
        "oficina": PropertyType.OFICINA,
        "garaje": PropertyType.GARAJE,
        "parking": PropertyType.GARAJE,
        "trastero": PropertyType.TRASTERO,
        "solar": PropertyType.SOLAR,
        "finca": PropertyType.FINCA,
        "nave": PropertyType.NAVE,
    }

    def __init__(self, db: Optional[Database] = None):
        self.db = db or Database()
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": SCRAPING["user_agent"],
            "Accept-Language": "es-ES,es;q=0.9",
        })

    def scrape_province(self, province_code: str = "07") -> int:
        """
        Scrape all real estate auctions for a province

        Args:
            province_code: Province code (07 = Illes Balears)

        Returns:
            Number of auctions scraped
        """
        logger.info(f"Scraping auctions for province {province_code}")

        # BOE search URL for real estate auctions
        search_url = f"{self.BASE_URL}/subastas_ava.php"

        params = {
            "campo[0]": "SUBASTA.PROVINCIA",
            "dato[0]": province_code,
            "campo[1]": "BIEN.TIPO",
            "dato[1]": "I",  # I = Inmuebles (real estate)
            "page_hits": 50,  # Results per page
            "sort_field[0]": "SUBASTA.FECHA_FIN_YMD",
            "sort_order[0]": "asc",
        }

        total_scraped = 0
        page = 1

        while True:
            params["page"] = page
            logger.info(f"Fetching page {page}...")

            try:
                response = self.session.get(search_url, params=params, timeout=SCRAPING["timeout"])
                response.raise_for_status()

                soup = BeautifulSoup(response.text, "html.parser")
                auction_links = self._extract_auction_links(soup)

                if not auction_links:
                    logger.info(f"No more auctions found on page {page}")
                    break

                for link in auction_links:
                    try:
                        subasta = self._scrape_auction_detail(link)
                        if subasta:
                            self.db.save_subasta(subasta)
                            total_scraped += 1
                            logger.debug(f"Saved: {subasta.direccion}")
                    except Exception as e:
                        logger.error(f"Error scraping {link}: {e}")

                    time.sleep(SCRAPING["delay_between_requests"])

                page += 1

            except Exception as e:
                logger.error(f"Error fetching page {page}: {e}")
                break

        logger.info(f"Scraped {total_scraped} auctions from province {province_code}")
        return total_scraped

    def _extract_auction_links(self, soup: BeautifulSoup) -> List[str]:
        """Extract auction detail page links from search results"""
        links = []

        # BOE uses specific class for auction result items
        result_items = soup.find_all("div", class_=re.compile(r"resultado|subasta|listado", re.I))
        if not result_items:
            result_items = soup.find_all("tr", class_=re.compile(r"resultado", re.I))

        for item in result_items:
            link = item.find("a", href=re.compile(r"detalleSubasta|idSubasta", re.I))
            if link and link.get("href"):
                full_url = urljoin(self.BASE_URL, link["href"])
                links.append(full_url)

        # Also try generic links containing subasta ID
        if not links:
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if "idSubasta=" in href or "detalleSubasta" in href:
                    full_url = urljoin(self.BASE_URL, href)
                    if full_url not in links:
                        links.append(full_url)

        return links

    def _scrape_auction_detail(self, url: str) -> Optional[Subasta]:
        """Scrape details from an auction page"""
        try:
            response = self.session.get(url, timeout=SCRAPING["timeout"])
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

            subasta = Subasta(url=url)

            # Extract BOE ID from URL or page
            id_match = re.search(r"idSubasta=([A-Z0-9-]+)", url)
            if id_match:
                subasta.boe_id = id_match.group(1)

            # Parse the page content
            self._parse_location(soup, subasta)
            self._parse_property_details(soup, subasta)
            self._parse_auction_details(soup, subasta)
            self._parse_prices(soup, subasta)
            self._parse_status(soup, subasta)
            self._parse_dates(soup, subasta)
            self._parse_media(soup, subasta)

            return subasta

        except Exception as e:
            logger.error(f"Error scraping auction detail {url}: {e}")
            return None

    def _parse_location(self, soup: BeautifulSoup, subasta: Subasta):
        """Extract location information"""
        text = soup.get_text(" ", strip=True)

        # Look for address patterns
        address_patterns = [
            r"(?:Dirección|Ubicación|Situado en)[:\s]*([^,\n]+(?:,\s*\d+)?)",
            r"(?:Calle|C/|Avda\.|Avenida|Plaza|Paseo)[^,\n]+\d*",
        ]

        for pattern in address_patterns:
            match = re.search(pattern, text, re.I)
            if match:
                subasta.direccion = match.group(1).strip() if match.lastindex else match.group(0).strip()
                break

        # Extract postal code
        cp_match = re.search(r"\b(07\d{3})\b", text)
        if cp_match:
            subasta.codigo_postal = cp_match.group(1)

        # Extract municipality
        for code, name in MUNICIPALITIES.items():
            if name.lower() in text.lower():
                subasta.municipio = name
                break

        # Default to Palma if in Baleares but not found
        if not subasta.municipio and "Baleares" in text or "Mallorca" in text:
            subasta.municipio = "Palma de Mallorca"

    def _parse_property_details(self, soup: BeautifulSoup, subasta: Subasta):
        """Extract property details"""
        text = soup.get_text(" ", strip=True).lower()

        # Determine property type
        for keyword, ptype in self.PROPERTY_TYPE_MAP.items():
            if keyword in text:
                subasta.tipo_bien = ptype
                break

        # Extract surface area
        surface_patterns = [
            r"(\d+[,.]?\d*)\s*(?:m²|m2|metros?\s*cuadrados?)",
            r"superficie[:\s]*(\d+[,.]?\d*)",
        ]
        for pattern in surface_patterns:
            match = re.search(pattern, text)
            if match:
                subasta.superficie = float(match.group(1).replace(",", "."))
                break

        # Extract rooms
        hab_match = re.search(r"(\d+)\s*(?:habitacion|dormitorio)", text)
        if hab_match:
            subasta.habitaciones = int(hab_match.group(1))

        bano_match = re.search(r"(\d+)\s*(?:baño|aseo)", text)
        if bano_match:
            subasta.banos = int(bano_match.group(1))

        # Extract floor
        planta_match = re.search(r"planta\s*(\d+|baja|primera|segunda|tercera|cuarta|quinta|ático)", text)
        if planta_match:
            subasta.planta = planta_match.group(1).capitalize()

        # Extract cadastral reference
        catastro_match = re.search(r"(?:referencia\s*catastral|catastro)[:\s]*([A-Z0-9]{20})", text, re.I)
        if catastro_match:
            subasta.referencia_catastral = catastro_match.group(1)

        # Extract description
        desc_elem = soup.find("div", class_=re.compile(r"descripcion|detalle", re.I))
        if desc_elem:
            subasta.descripcion = desc_elem.get_text(" ", strip=True)[:1000]

    def _parse_auction_details(self, soup: BeautifulSoup, subasta: Subasta):
        """Extract auction procedure details"""
        text = soup.get_text(" ", strip=True)

        # Determine auction type
        if "judicial" in text.lower():
            subasta.tipo_subasta = AuctionType.JUDICIAL
        elif "notari" in text.lower():
            subasta.tipo_subasta = AuctionType.NOTARIAL
        elif "hacienda" in text.lower() or "aeat" in text.lower():
            subasta.tipo_subasta = AuctionType.HACIENDA

        # Extract court name
        juzgado_match = re.search(r"(?:Juzgado|Tribunal)[^\.]+", text)
        if juzgado_match:
            subasta.juzgado = juzgado_match.group(0).strip()

        # Extract case number
        proc_match = re.search(r"(?:procedimiento|autos)[:\s]*(\d+/\d+)", text, re.I)
        if proc_match:
            subasta.numero_procedimiento = proc_match.group(1)

        # Check if occupied
        if "ocupado" in text.lower() or "inquilino" in text.lower():
            subasta.ocupado = True
        elif "libre" in text.lower() or "desocupado" in text.lower():
            subasta.ocupado = False

    def _parse_prices(self, soup: BeautifulSoup, subasta: Subasta):
        """Extract price information"""
        text = soup.get_text(" ", strip=True)

        # Appraisal value (valor de tasación)
        tasacion_match = re.search(r"(?:tasaci[oó]n|valoraci[oó]n)[:\s]*(\d[\d\.,]*)\s*€?", text, re.I)
        if tasacion_match:
            subasta.valor_tasacion = self._parse_price(tasacion_match.group(1))

        # Starting price (valor de subasta)
        subasta_match = re.search(r"(?:valor\s*subasta|precio\s*salida)[:\s]*(\d[\d\.,]*)\s*€?", text, re.I)
        if subasta_match:
            subasta.valor_subasta = self._parse_price(subasta_match.group(1))

        # If no starting price but we have appraisal, estimate at 70%
        if not subasta.valor_subasta and subasta.valor_tasacion:
            subasta.valor_subasta = subasta.valor_tasacion * 0.7

        # Deposit required
        deposito_match = re.search(r"dep[oó]sito[:\s]*(\d[\d\.,]*)\s*€?", text, re.I)
        if deposito_match:
            subasta.deposito_requerido = self._parse_price(deposito_match.group(1))

        # Final price (if auction completed)
        adjudicacion_match = re.search(r"(?:adjudicad[oa]|rematado)[:\s]*(\d[\d\.,]*)\s*€?", text, re.I)
        if adjudicacion_match:
            subasta.precio_adjudicacion = self._parse_price(adjudicacion_match.group(1))

        # Existing charges
        cargas_match = re.search(r"cargas[:\s]*(\d[\d\.,]*)\s*€?", text, re.I)
        if cargas_match:
            subasta.cargas = self._parse_price(cargas_match.group(1))

    def _parse_price(self, price_str: str) -> float:
        """Parse price string to float"""
        # Remove spaces and thousands separators, convert decimal comma
        clean = price_str.replace(" ", "").replace(".", "").replace(",", ".")
        try:
            return float(clean)
        except ValueError:
            return 0.0

    def _parse_status(self, soup: BeautifulSoup, subasta: Subasta):
        """Extract auction status"""
        text = soup.get_text(" ", strip=True).lower()

        if "finalizada" in text or "cerrada" in text:
            subasta.estado = AuctionStatus.FINALIZADA
        elif "celebr" in text:
            subasta.estado = AuctionStatus.CELEBRANDOSE
        elif "cancelada" in text or "anulada" in text:
            subasta.estado = AuctionStatus.CANCELADA
        elif "suspendida" in text:
            subasta.estado = AuctionStatus.SUSPENDIDA
        elif "desierta" in text:
            subasta.estado = AuctionStatus.DESIERTA
        else:
            subasta.estado = AuctionStatus.ABIERTA

        # Check for bids
        if "con pujas" in text or "puja más alta" in text:
            subasta.tiene_pujas = True

        pujas_match = re.search(r"(\d+)\s*pujas?", text)
        if pujas_match:
            subasta.numero_pujas = int(pujas_match.group(1))

        puja_alta_match = re.search(r"puja\s*(?:más\s*)?alta[:\s]*(\d[\d\.,]*)", text)
        if puja_alta_match:
            subasta.puja_mas_alta = self._parse_price(puja_alta_match.group(1))

    def _parse_dates(self, soup: BeautifulSoup, subasta: Subasta):
        """Extract auction dates"""
        text = soup.get_text(" ", strip=True)

        # Date patterns
        date_pattern = r"(\d{1,2})[/\-](\d{1,2})[/\-](\d{2,4})"

        # Start date
        inicio_match = re.search(r"inicio[:\s]*" + date_pattern, text, re.I)
        if inicio_match:
            subasta.fecha_inicio = self._parse_date(inicio_match.groups())

        # End date
        fin_match = re.search(r"(?:fin|cierre|conclusi[oó]n)[:\s]*" + date_pattern, text, re.I)
        if fin_match:
            subasta.fecha_fin = self._parse_date(fin_match.groups())

        # Publication date
        pub_match = re.search(r"publicaci[oó]n[:\s]*" + date_pattern, text, re.I)
        if pub_match:
            subasta.fecha_publicacion = self._parse_date(pub_match.groups())

    def _parse_date(self, groups: tuple) -> Optional[date]:
        """Parse date from regex groups (day, month, year)"""
        try:
            day, month, year = groups
            if len(year) == 2:
                year = "20" + year
            return date(int(year), int(month), int(day))
        except (ValueError, TypeError):
            return None

    def _parse_media(self, soup: BeautifulSoup, subasta: Subasta):
        """Extract photos and documents"""
        # Photos
        for img in soup.find_all("img", src=True):
            src = img["src"]
            if any(ext in src.lower() for ext in [".jpg", ".jpeg", ".png", ".gif"]):
                if "logo" not in src.lower() and "icon" not in src.lower():
                    full_url = urljoin(self.BASE_URL, src)
                    if full_url not in subasta.fotos:
                        subasta.fotos.append(full_url)

        # Documents (PDF links)
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if ".pdf" in href.lower():
                full_url = urljoin(self.BASE_URL, href)
                if full_url not in subasta.documentos:
                    subasta.documentos.append(full_url)

    def scrape_aggregator_sites(self) -> int:
        """Scrape from aggregator sites like AlertaSubastas, GoSubastas"""
        total = 0

        # AlertaSubastas
        total += self._scrape_alertasubastas()

        return total

    def _scrape_alertasubastas(self) -> int:
        """Scrape from alertasubastas.com"""
        logger.info("Scraping AlertaSubastas...")

        url = "https://alertasubastas.com/subastas-boe-judiciales-vivienda/palma-illes-balear"

        try:
            response = self.session.get(url, timeout=SCRAPING["timeout"])
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

            # Parse results and extract adjudication data
            count = 0
            results = soup.find_all("div", class_=re.compile(r"resultado|subasta", re.I))

            for result in results:
                text = result.get_text(" ", strip=True)

                # Check if finalized with price
                if "Finalizada" in text:
                    price_match = re.search(r"(\d[\d\.,]*)\s*€", text)
                    if price_match:
                        precio = self._parse_price(price_match.group(1))

                        # Extract location
                        cp_match = re.search(r"\b(07\d{3})\b", text)
                        codigo_postal = cp_match.group(1) if cp_match else None

                        municipio = "Palma de Mallorca"
                        for name in MUNICIPALITIES.values():
                            if name.lower() in text.lower():
                                municipio = name
                                break

                        # Save as adjudication
                        self.db.save_adjudicacion(
                            source="AlertaSubastas",
                            precio_adjudicacion=precio,
                            codigo_postal=codigo_postal,
                            municipio=municipio,
                            tipo_bien="Vivienda",
                        )
                        count += 1

            logger.info(f"Scraped {count} adjudication results from AlertaSubastas")
            return count

        except Exception as e:
            logger.error(f"Error scraping AlertaSubastas: {e}")
            return 0


def main():
    """Run the BOE scraper"""
    scraper = BOEScraper()

    # Scrape Illes Balears
    scraper.scrape_province("07")

    # Also scrape aggregator sites
    scraper.scrape_aggregator_sites()


if __name__ == "__main__":
    main()
