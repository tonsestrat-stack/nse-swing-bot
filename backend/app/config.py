import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
# Also allow reading from parent workspace .env if present
load_dotenv(BASE_DIR.parent / ".env")


class Settings:
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    MARKET_CACHE_TTL: int = int(os.getenv("MARKET_CACHE_TTL", "300"))
    RSS_CACHE_TTL: int = int(os.getenv("RSS_CACHE_TTL", "600"))
    PICKS_CACHE_TTL: int = int(os.getenv("PICKS_CACHE_TTL", "300"))
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]


settings = Settings()

# Curated high-liquidity NSE swing trading universe (Nifty 50 + high-beta liquid leaders)
# Format: symbol (without .NS) -> (Company Name, Sector, Search Aliases)
NSE_SWING_UNIVERSE: dict[str, dict[str, object]] = {
    "RELIANCE": {"name": "Reliance Industries", "sector": "Energy & Conglomerate", "aliases": ["Reliance", "RIL"]},
    "TCS": {"name": "Tata Consultancy Services", "sector": "IT Services", "aliases": ["TCS", "Tata Consultancy"]},
    "HDFCBANK": {"name": "HDFC Bank", "sector": "Banking", "aliases": ["HDFC Bank"]},
    "ICICIBANK": {"name": "ICICI Bank", "sector": "Banking", "aliases": ["ICICI Bank"]},
    "INFY": {"name": "Infosys", "sector": "IT Services", "aliases": ["Infosys"]},
    "SBIN": {"name": "State Bank of India", "sector": "Banking", "aliases": ["SBI", "State Bank"]},
    "BHARTIARTL": {"name": "Bharti Airtel", "sector": "Telecom", "aliases": ["Airtel", "Bharti Airtel"]},
    "LT": {"name": "Larsen & Toubro", "sector": "Infrastructure", "aliases": ["L&T", "Larsen"]},
    "ITC": {"name": "ITC Limited", "sector": "FMCG", "aliases": ["ITC"]},
    "AXISBANK": {"name": "Axis Bank", "sector": "Banking", "aliases": ["Axis Bank"]},
    "KOTAKBANK": {"name": "Kotak Mahindra Bank", "sector": "Banking", "aliases": ["Kotak Bank", "Kotak Mahindra"]},
    "BAJFINANCE": {"name": "Bajaj Finance", "sector": "NBFC", "aliases": ["Bajaj Finance"]},
    "M&M": {"name": "Mahindra & Mahindra", "sector": "Auto", "aliases": ["Mahindra", "M&M"]},
    "MARUTI": {"name": "Maruti Suzuki", "sector": "Auto", "aliases": ["Maruti", "Maruti Suzuki"]},
    "SUNPHARMA": {"name": "Sun Pharmaceutical", "sector": "Pharma", "aliases": ["Sun Pharma"]},
    "TITAN": {"name": "Titan Company", "sector": "Consumer Discretionary", "aliases": ["Titan"]},
    "TATASTEEL": {"name": "Tata Steel", "sector": "Metals", "aliases": ["Tata Steel"]},
    "HINDALCO": {"name": "Hindalco Industries", "sector": "Metals", "aliases": ["Hindalco"]},
    "NTPC": {"name": "NTPC Limited", "sector": "Power", "aliases": ["NTPC"]},
    "POWERGRID": {"name": "Power Grid Corp", "sector": "Power", "aliases": ["Power Grid", "PowerGrid"]},
    "ADANIPORTS": {"name": "Adani Ports & SEZ", "sector": "Infrastructure", "aliases": ["Adani Ports"]},
    "BEL": {"name": "Bharat Electronics", "sector": "Defence", "aliases": ["BEL", "Bharat Electronics"]},
    "HAL": {"name": "Hindustan Aeronautics", "sector": "Defence", "aliases": ["HAL", "Hindustan Aeronautics"]},
    "TRENT": {"name": "Trent Limited", "sector": "Retail", "aliases": ["Trent", "Zudio"]},
    "DLF": {"name": "DLF Limited", "sector": "Real Estate", "aliases": ["DLF"]},
    "INDIGO": {"name": "InterGlobe Aviation", "sector": "Aviation", "aliases": ["IndiGo", "InterGlobe"]},
    "TVSMOTOR": {"name": "TVS Motor Company", "sector": "Auto", "aliases": ["TVS Motor"]},
    "CHOLAFIN": {"name": "Cholamandalam Investment", "sector": "NBFC", "aliases": ["Cholamandalam", "Chola"]},
    "SIEMENS": {"name": "Siemens India", "sector": "Capital Goods", "aliases": ["Siemens"]},
    "LUPIN": {"name": "Lupin Limited", "sector": "Pharma", "aliases": ["Lupin"]},
    "CIPLA": {"name": "Cipla Limited", "sector": "Pharma", "aliases": ["Cipla"]},
    "DRREDDY": {"name": "Dr. Reddy's Laboratories", "sector": "Pharma", "aliases": ["Dr Reddy", "Dr. Reddy"]},
    "TECHM": {"name": "Tech Mahindra", "sector": "IT Services", "aliases": ["Tech Mahindra"]},
    "HCLTECH": {"name": "HCL Technologies", "sector": "IT Services", "aliases": ["HCL Tech", "HCLTech"]},
    "ETERNAL": {"name": "Eternal (Zomato)", "sector": "Consumer Tech", "aliases": ["Zomato", "Eternal", "Blinkit"]},
}

RSS_FEEDS: list[dict[str, str]] = [
    {"source": "Moneycontrol", "category": "Market Reports", "url": "https://www.moneycontrol.com/rss/marketreports.xml"},
    {"source": "Moneycontrol", "category": "Buzzing Stocks", "url": "https://www.moneycontrol.com/rss/buzzingstocks.xml"},
    {"source": "Moneycontrol", "category": "Business", "url": "https://www.moneycontrol.com/rss/business.xml"},
    {"source": "Economic Times", "category": "Markets", "url": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"},
    {"source": "Economic Times", "category": "Stocks", "url": "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms"},
    {"source": "Economic Times", "category": "Brokerage Recos", "url": "https://economictimes.indiatimes.com/markets/stocks/recos/rssfeeds/3053611.cms"},
]
