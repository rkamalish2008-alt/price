# Price History Tracker

**Shop Smart. Save More. Buy with Confidence.**

A full-stack web application built with **Flask**, **HTML/CSS/JavaScript**, **Chart.js**, and **SQLite / MySQL** that helps shoppers verify whether online discounts are genuine or inflated marketing traps.

## Features
- **Product Search & Category Browsing:** Filter across Mobiles, Laptops, TVs, Groceries, and Retail & Audio.
- **Interactive Price History Graph (Chart.js):** Toggle 7 Days, 30 Days, 3 Months, and All Time views with Lowest, Average, and Highest markers.
- **Genuine Discount Detector:** Audits advertised original prices against 60–90 day price history to label deals **Genuine Discount** (green), **Slightly Misleading** (yellow), or **Fake Discount** (red) with clear explanations.
- **Discount Percentage Analyzer:** Compares advertised % off against actual savings vs. the 90-day median.
- **Multi-Website Price Comparison:** Compares Amazon, Flipkart, and Croma with the cheapest store highlighted.
- **Best Time to Buy:** Recommends **Buy Now** or **Wait** from price trends, averages, and historical lows.
- **User Accounts, Watchlist & Price Drop Alerts:** Password-hashed session auth, saved watchlists with price-change tracking, and automated price drop notifications.
- **Daily Price Simulator:** Run `python simulate_prices.py` (or use the footer button) to simulate live daily price updates and trigger alerts.

## Project Structure
```text
price/
├── app.py                  # Flask server, routes, auth, APIs
├── config.py               # Single-switch DB_BACKEND ("sqlite" | "mysql")
├── db.py                   # SQLite & MySQL unified database layer
├── detector.py             # Genuine Discount Detector & Buy/Wait engine
├── schema.sql              # MySQL database schema
├── seed_data.py            # Seeds 3 stores, 18 products, 100d history, demo user
├── simulate_prices.py      # Daily price update & alert trigger script
├── requirements.txt        # Python dependencies
├── static/
│   ├── css/style.css       # Mobile-first light/dark theme stylesheet
│   ├── js/main.js          # Dark mode toggle & UI interactions
│   ├── js/chart.js         # Chart.js graph controller
│   └── images/             # Local SVG product illustrations
└── templates/              # Jinja2 HTML pages
```

## Setup & Run (SQLite — Default)
1. Create a virtual environment and install dependencies:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Seed the database (optional—`app.py` also auto-seeds on first launch):
   ```powershell
   python seed_data.py
   ```
3. Run the web server:
   ```powershell
   python app.py
   ```
4. Open `http://127.0.0.1:5000` in your browser.
   - **Demo Login:** username `demo` / password `demo1234`

## Switching to MySQL
1. Run `schema.sql` in your MySQL server to create the `price_tracker` database and tables.
2. In `config.py`, change `DB_BACKEND` from `"sqlite"` to `"mysql"` (or set environment variable `DB_BACKEND=mysql` along with `MYSQL_HOST`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`).
3. Run `python seed_data.py` and `python app.py`.

## Deploying to Vercel
This repository is ready for Vercel's Python runtime (`api/index.py`, `vercel.json`, `.python-version`):
1. Import `https://github.com/rkamalish2008-alt/price-history-tracker` in the Vercel dashboard (or run `vercel --prod` with Vercel CLI).
2. In default `sqlite` mode on Vercel, the app automatically stores and seeds the database in `/tmp/price_tracker.db` (note: serverless `/tmp` storage is ephemeral across cold starts).
3. For persistent production storage on Vercel, set `SECRET_KEY` and `DB_BACKEND=mysql` along with `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, and `MYSQL_DATABASE` in Vercel Environment Variables.

## Simulating Daily Price Updates
Run the simulator script anytime to append new store prices and trigger alerts:
```powershell
python simulate_prices.py
```
