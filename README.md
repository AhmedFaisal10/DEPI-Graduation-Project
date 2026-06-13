# 📈 Financial Market Data Pipeline

> An end-to-end automated ETL pipeline that collects, processes, and visualizes financial market data from public APIs — built with Python, SQLite, and Streamlit.

![Python](https://img.shields.io/badge/Python-3.10-blue?logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Database-lightgrey?logo=sqlite)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-red?logo=streamlit)
![Pytest](https://img.shields.io/badge/Tests-26%2F26%20Passing-brightgreen?logo=pytest)
![Status](https://img.shields.io/badge/Pipeline-Automated%20Daily-success)

---

## 🎯 What This Project Does

Every day at **8:00 AM**, this pipeline automatically:

1. **Fetches** stock prices (AAPL, TSLA, MSFT, GOOGL) from Alpha Vantage API
2. **Fetches** crypto prices (BTC, ETH, BNB, ADA) from CoinGecko API
3. **Saves** raw JSON responses with timestamps for auditability
4. **Cleans** the data — removes duplicates, nulls, and invalid values
5. **Transforms** — calculates daily returns, moving averages, and volatility
6. **Loads** into a SQLite database (368+ records per run)
7. **Displays** everything in an interactive Streamlit dashboard

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    DATA SOURCES                              │
│   Alpha Vantage (Stocks)    CoinGecko (Crypto)              │
└──────────────┬──────────────────────┬───────────────────────┘
               │                      │
               ▼                      ▼
┌─────────────────────────────────────────────────────────────┐
│                  INGESTION LAYER                             │
│   HTTP Requests + Retry Logic → Raw JSON → data/raw/         │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│               TRANSFORMATION LAYER (Pandas)                  │
│   Clean → Validate → Daily Return % → Moving Avg → Volatility│
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                   STORAGE LAYER (SQLite)                     │
│   5 Tables + 8 Analytics Views + Indexes                     │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│              CONSUMPTION LAYER (Streamlit)                   │
│   Market Overview │ Price Charts │ Gainers & Losers          │
│   Volatility Analysis │ Pipeline Health Monitor              │
└─────────────────────────────────────────────────────────────┘
                               ▲
                               │
         Windows Task Scheduler (Daily 8:00 AM)
```

---

## 🛠️ Tech Stack

| Layer | Tool | Why |
|-------|------|-----|
| Language | Python 3.10 | Core ETL logic and automation |
| Data Processing | Pandas + NumPy | Cleaning, transformation, rolling calculations |
| Database | SQLite + SQLAlchemy | Zero-config relational DB with ORM abstraction |
| Stock Data | Alpha Vantage API | Free OHLCV data, no auth issues |
| Crypto Data | CoinGecko API | Free, reliable, no API key required |
| Dashboard | Streamlit + Plotly | Interactive browser-based visualization |
| Testing | Pytest | 26 automated unit tests |
| Automation | Windows Task Scheduler | Daily pipeline execution |
| Config | python-dotenv | Secrets and paths outside codebase |

---

## 📁 Project Structure

```
financial-market-data-pipeline/
│
├── 📂 data/
│   ├── raw/              ← Timestamped JSON from APIs (gitignored)
│   ├── processed/        ← Cleaned exports (gitignored)
│   └── analytics/        ← Analytics outputs
│
├── 📂 logs/              ← Rotating daily log files (gitignored)
│
├── 📂 sql/
│   ├── create_views.sql  ← 8 analytics SQL views
│   ├── analytics_queries.sql
│   └── init_views.py
│
├── 📂 src/
│   ├── ingestion/
│   │   ├── yahoo_client.py      ← Alpha Vantage stock fetcher
│   │   └── coingecko_client.py  ← CoinGecko crypto fetcher
│   ├── transformation/
│   │   ├── cleaner.py           ← Data validation & cleaning
│   │   └── transformer.py       ← Feature engineering
│   ├── database/
│   │   ├── schema.py            ← Table definitions (SQLAlchemy)
│   │   └── db_manager.py        ← All DB operations
│   ├── monitoring/
│   │   └── health_check.py      ← Pipeline health checks
│   └── utils/
│       ├── config.py            ← Centralized config loader
│       └── logger.py            ← Rotating file + console logger
│
├── 📂 dashboard/
│   └── app.py            ← Streamlit dashboard (5 pages)
│
├── 📂 tests/
│   ├── test_cleaner.py
│   ├── test_transformer.py
│   └── test_database.py
│
├── run_pipeline.py       ← ⭐ Main ETL entry point
├── setup_project.py      ← One-time initialization
├── schedule_windows.bat  ← Task Scheduler setup script
├── requirements.txt
├── .env                  ← Configuration (not committed)
├── .gitignore
└── README.md
```

---

## 🗄️ Database Schema

```sql
assets              → Master list of tracked assets (stocks + crypto)
market_prices       → Latest price snapshot per run
historical_prices   → Daily OHLCV + analytics (90 days)
ingestion_logs      → API call audit trail
pipeline_runs       → Full pipeline execution history
```

**Analytics columns calculated per asset:**

| Column | Formula |
|--------|---------|
| `daily_return_pct` | `(close_today - close_yesterday) / close_yesterday × 100` |
| `moving_avg_7d` | Rolling 7-day average of close price |
| `moving_avg_30d` | Rolling 30-day average of close price |
| `volatility_7d` | Rolling 7-day std deviation of daily returns |

---

## 🚀 Quick Start

### 1. Clone the repo
```bash
git clone https://github.com/YOUR_USERNAME/financial-market-data-pipeline.git
cd financial-market-data-pipeline
```

### 2. Create virtual environment
```bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment
```bash
# Copy .env.example to .env and fill in your Alpha Vantage key
copy .env.example .env
```

Get a free Alpha Vantage API key at: https://www.alphavantage.co/support/#api-key

### 5. Initialize project
```bash
python setup_project.py
```

### 6. Run the pipeline
```bash
python run_pipeline.py
```

### 7. Open dashboard
```bash
streamlit run dashboard/app.py
# Opens at http://localhost:8501
```

---

## 📊 Dashboard Pages

| Page | Content |
|------|---------|
| 📊 Market Overview | Latest prices table for all 8 assets |
| 📈 Price Charts | Interactive price + moving averages (select any asset) |
| 🏆 Gainers & Losers | 24h top performers with color-coded bar chart |
| ⚡ Volatility | Risk-return scatter plot and volatility ranking |
| 🔧 Pipeline Health | Run history, API success rate, data freshness |

---

## ⏰ Automation (Windows Task Scheduler)

```powershell
# Run as Administrator
$python = "C:\path\to\venv\Scripts\python.exe"
$script = "C:\path\to\financial-market-data-pipeline\run_pipeline.py"
$action = New-ScheduledTaskAction -Execute $python -Argument $script
$trigger = New-ScheduledTaskTrigger -Daily -At "08:00AM"
Register-ScheduledTask -TaskName "FinancialPipeline" -Action $action -Trigger $trigger -RunLevel Highest -Force
```

Or use the included batch file:
```bash
# Run as Administrator
schedule_windows.bat
```

---

## 🧪 Testing

```bash
# Run all 26 tests
pytest tests/ -v

# With coverage report
pytest tests/ -v --cov=src --cov-report=term-missing
```

**Test results:**
```
tests/test_cleaner.py      ........ (9 tests)
tests/test_database.py     ........ (8 tests)
tests/test_transformer.py  ......... (9 tests)
===== 26 passed in 3.08s =====
```

---

## 📈 Results

| Metric | Value |
|--------|-------|
| Assets Tracked | 8 (4 stocks + 4 crypto) |
| Records per Run | 368+ |
| Historical Days | 90 days |
| Tests Passing | 26/26 ✅ |
| Automation | Daily 8:00 AM ✅ |
| API Success Rate | ~100% |

---

## 🔧 Environment Variables

```env
# Alpha Vantage (free key from alphavantage.co)
ALPHA_VANTAGE_API_KEY=your_key_here

# Symbols to track
STOCK_SYMBOLS=AAPL,TSLA,MSFT,GOOGL
CRYPTO_SYMBOLS=bitcoin,ethereum,binancecoin,cardano

# Database path
DATABASE_PATH=data/financial_market.db

# Pipeline settings
REQUEST_TIMEOUT=30
MAX_RETRIES=3
HISTORY_DAYS=90
```

---

## 🗺️ Future Enhancements

- [ ] Add RSI, MACD, Bollinger Bands indicators
- [ ] Email/Telegram alerts on pipeline failure
- [ ] Migrate to PostgreSQL for scalability
- [ ] REST API layer with FastAPI
- [ ] Docker containerization
- [ ] Expand to 50+ stocks

---

## 👤 Author

**Ahmed Naser Faisal**
- 🎓 Computer & Systems Engineering Graduate
- 💼 Data Analyst → aspiring Data Engineer
- 🔗 [LinkedIn](https://linkedin.com/in/your-profile)
- 🐙 [GitHub](https://github.com/your-username)

---

## 📄 License

MIT License — free to use and modify.

---

*Built as a portfolio project demonstrating end-to-end data engineering skills.*
