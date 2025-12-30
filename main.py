#!/usr/bin/env python3
"""
Mallorca Subastas - Main CLI
Real estate auction tracker for Mallorca, Balearic Islands
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from loguru import logger


def setup_logging():
    """Configure logging"""
    logger.remove()
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level="INFO"
    )
    logger.add(
        "logs/mallorca_subastas.log",
        rotation="10 MB",
        retention="1 week",
        level="DEBUG"
    )


def cmd_scrape(args):
    """Scrape auctions from BOE portal"""
    from src.scrapers.boe_scraper import BOEScraper

    logger.info("Starting BOE scraper for Illes Balears...")
    scraper = BOEScraper()

    # Scrape main portal
    count = scraper.scrape_province("07")  # Illes Balears
    logger.info(f"Scraped {count} auctions from BOE")

    # Scrape aggregator sites
    if not args.boe_only:
        count_agg = scraper.scrape_aggregator_sites()
        logger.info(f"Scraped {count_agg} results from aggregator sites")


def cmd_web(args):
    """Start web interface"""
    import subprocess

    port = args.port or 8502

    logger.info(f"Starting Streamlit web interface on port {port}...")
    subprocess.run([
        sys.executable, "-m", "streamlit", "run",
        "src/web/app.py",
        "--server.port", str(port),
        "--server.headless", "true"
    ])


def cmd_stats(args):
    """Show database statistics"""
    from src.storage.database import Database

    db = Database()
    stats = db.get_stats()

    print("\n📊 Mallorca Subastas - Estadísticas\n")
    print(f"Total subastas: {stats.get('total_subastas', 0)}")
    print(f"Subastas activas: {stats.get('activas', 0)}")
    print(f"Resultados históricos: {stats.get('total_adjudicaciones', 0)}")

    if stats.get("by_municipio"):
        print("\nPor municipio:")
        for mun, count in stats["by_municipio"].items():
            print(f"  - {mun}: {count}")

    if stats.get("by_estado"):
        print("\nPor estado:")
        for estado, count in stats["by_estado"].items():
            print(f"  - {estado}: {count}")


def cmd_init_market_prices(args):
    """Initialize market price references"""
    from src.storage.database import Database
    from config.settings import MARKET_PRICES_M2

    db = Database()

    # Save market prices to database
    for location, price in MARKET_PRICES_M2.items():
        if location != "default":
            db.save_market_price(
                municipio="Palma de Mallorca" if location.startswith("07") else location.title(),
                zona=location,
                precio_m2_venta=price,
                fuente="Idealista/INE"
            )

    logger.info("Market prices initialized")


def main():
    """Main entry point"""
    setup_logging()

    parser = argparse.ArgumentParser(
        description="Mallorca Subastas - Real estate auction tracker",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py scrape          # Scrape auctions from BOE
  python main.py web             # Start web interface
  python main.py stats           # Show statistics
  python main.py init-prices     # Initialize market prices
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Scrape command
    scrape_parser = subparsers.add_parser("scrape", help="Scrape auctions from BOE")
    scrape_parser.add_argument("--boe-only", action="store_true", help="Only scrape BOE portal")

    # Web command
    web_parser = subparsers.add_parser("web", help="Start web interface")
    web_parser.add_argument("--port", type=int, default=8502, help="Port for web server")

    # Stats command
    subparsers.add_parser("stats", help="Show database statistics")

    # Init prices command
    subparsers.add_parser("init-prices", help="Initialize market price references")

    args = parser.parse_args()

    if args.command == "scrape":
        cmd_scrape(args)
    elif args.command == "web":
        cmd_web(args)
    elif args.command == "stats":
        cmd_stats(args)
    elif args.command == "init-prices":
        cmd_init_market_prices(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
