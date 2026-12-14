# Price History Tracker

**Shop Smart. Save More. Buy with Confidence.**

Price History Tracker is a full-stack web application built with **Flask**, **HTML/CSS/JavaScript**, **Chart.js**, and a **SQLite / MySQL** dual-compatible database layer. It helps online shoppers, students, and festive sale buyers verify whether an advertised discount is genuine or misleading before buying.

---

## Features

- **Product Search & Category Filtering:** Browse and search across Mobiles, Laptops, TVs, Groceries, and Retail with verdict and price sorting.
- **Interactive Price History Graphs (Chart.js):** Inspect price trends over **7 Days**, **30 Days**, **3 Months**, and **All Time**, with Lowest, Highest, and Average prices highlighted.
- **Genuine Discount Detector:** Automatically classifies deals as **Genuine Discount** (green), **Slightly Misleading** (yellow), or **Fake Discount** (red) using 60–90 day historical pricing and explains why.
- **Discount Percentage Analyzer:** Compares the store's advertised discount % against actual savings calculated from the 90-day median price.
- **Multi-Website Price Comparison:** Compares current prices across **Amazon**, **Flipkart**, and **Croma** with the cheapest option highlighted.
- **Best Time to Buy Advisor:** Recommends **Buy Now** or **Wait** based on the 7-day trend, 90-day average, and historical low.
- **Watchlist, Price Drop Alerts & User Accounts:** Register/login with hashed passwords, save items to a watchlist, set target prices, and receive in-app notifications when prices drop.
- **Daily Price Simulator & Dark Mode:** Includes `simulate_prices.py` (plus a dashboard demo button) to simulate daily price updates and trigger alerts, along with a persistent dark mode toggle.

---

## Project Structure

```text
price/
├── app.py                  # Flask server, routes, auth, API endpoints
├── config.py               # Single-switch database configuration (DB_BACKEND)
├── db.py                   # SQLite & MySQL unified database adapter
├── detector.py             # Genuine Discount Detector & Buy Now/Wait analyzer
├── schema.sql              # MySQL database schema
├── seed_data.py            # Seeds 18 products with 96 days of history & demo user
├── simulate_prices.py      # Simulates daily price updates & evaluates alerts
├── requirements.txt        # Python dependencies
├── static/
│   ├── css/style.css       # Mobile-first responsive styles + dark mode
│   ├── js/main.js          # Dark mode toggle, mobile nav, UI helpers
│   ├── js/product_chart.js # Chart.js line chart & time-range switching
│   └── images/             # Product category SVG illustrations
└── templates/              # Jinja2 HTML templates
```

---

## Local Setup (SQLite Default)

MySQL is not required to run locally — the app defaults to **SQLite** (`price_tracker.db`).

1. **Create and activate a virtual environment (recommended):**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Seed the database (18 products, 96 days of history, demo user):**
   ```powershell
   python seed_data.py
   ```

4. **Run the Flask web application:**
   ```powershell
   python app.py
   ```

5. **Open in your browser:**
   Visit [http://127.0.0.1:5000](http://127.0.0.1:5000)

   **Demo Account:**
   - Email: `demo@pricetracker.in`
   - Password: `Demo@123`

6. **Simulate a daily price update (optional):**
   ```powershell
   python simulate_prices.py
   ```

---

## Switching to MySQL

To switch from SQLite to MySQL:

1. Create the MySQL schema:
   ```powershell
   mysql -u root -p < schema.sql
   ```

2. In `config.py`, change the single configuration value:
   ```python
   DB_BACKEND = os.getenv("DB_BACKEND", "mysql").lower()
   ```
   (Or set the environment variable `$env:DB_BACKEND="mysql"` along with `MYSQL_HOST`, `MYSQL_USER`, `MYSQL_PASSWORD`, and `MYSQL_DATABASE`.)

3. Seed MySQL and start the app:
   ```powershell
   python seed_data.py
   python app.py
   ```
