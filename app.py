"""
Price History Tracker — Flask Web Application
Tagline: Shop Smart. Save More. Buy with Confidence.
"""

import math
import os
import re
from datetime import datetime, timedelta
from functools import wraps
from typing import Optional
from urllib.parse import urlparse

from flask import (
    Flask,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

import config
import db
from detector import _parse_dt, analyze_product_pricing
from seed_data import seed_database
from simulate_prices import simulate_daily_update

app = Flask(
    __name__,
    template_folder=os.path.join(config.BASE_DIR, "templates"),
    static_folder=os.path.join(config.BASE_DIR, "static"),
)
app.config["SECRET_KEY"] = config.SECRET_KEY

CATEGORIES = [
    {"slug": "mobiles", "label": "Mobiles"},
    {"slug": "laptops", "label": "Laptops"},
    {"slug": "tvs", "label": "TVs"},
    {"slug": "groceries", "label": "Groceries"},
    {"slug": "retail", "label": "Retail & Audio"},
]


def _ensure_ready() -> None:
    """Ensure schema exists and seed sample data on first startup."""
    db.init_db()
    seed_database(force=False)


# Initialize database & sample seed data at startup
_ensure_ready()


@app.before_request
def load_logged_in_user() -> None:
    """Ensure DB is initialized and attach the logged-in user + alert count to flask.g."""
    if request.endpoint == "static":
        return
    if config.DB_BACKEND == "sqlite" and not os.path.exists(config.SQLITE_PATH):
        _ensure_ready()
    user_id = session.get("user_id")
    g.user = None
    g.unread_alerts_count = 0
    if user_id is not None:
        user = db.query_one(
            "SELECT id, username, email, created_at FROM users WHERE id = ?",
            (user_id,),
        )
        if user:
            g.user = user
            cnt_row = db.query_one(
                "SELECT COUNT(*) AS cnt FROM alerts WHERE user_id = ? AND is_triggered = 1 AND is_read = 0",
                (user_id,),
            )
            g.unread_alerts_count = cnt_row["cnt"] if cnt_row else 0
        else:
            session.clear()


@app.context_processor
def inject_globals() -> dict:
    """Inject shared template variables across all pages."""
    return {
        "current_user": getattr(g, "user", None),
        "unread_alerts_count": getattr(g, "unread_alerts_count", 0),
        "categories": CATEGORIES,
        "db_backend": config.DB_BACKEND.upper(),
    }


def login_required(view):
    """Redirect unauthenticated users to the login page."""
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            flash("Please log in to manage your watchlist and price alerts.", "warning")
            next_target = request.full_path if request.query_string else request.path
            return redirect(url_for("login", next=next_target))
        return view(*args, **kwargs)

    return wrapped_view


def _enrich_product(product: dict) -> dict:
    """Attach store prices and pricing analysis to a product dict."""
    pid = product["id"]
    store_prices = db.get_latest_store_prices(pid)
    history = db.query_all(
        """
        SELECT ph.store_id, s.name AS store_name, ph.price, ph.recorded_at
        FROM price_history ph
        JOIN stores s ON s.id = ph.store_id
        WHERE ph.product_id = ?
        ORDER BY ph.recorded_at ASC
        """,
        (pid,),
    )
    analysis = analyze_product_pricing(
        product["advertised_original_price"],
        store_prices,
        history,
    )
    enriched = dict(product)
    enriched["store_prices"] = store_prices
    enriched["analysis"] = analysis
    return enriched


def _safe_redirect_target(fallback_endpoint: str, **fallback_values) -> str:
    """Return a safe local redirect target from referrer, falling back to a local route."""
    ref = request.referrer
    if ref:
        parsed_ref = urlparse(ref)
        parsed_host = urlparse(request.host_url)
        if (not parsed_ref.netloc or parsed_ref.netloc == parsed_host.netloc) and parsed_ref.path.startswith("/"):
            return parsed_ref.path + (f"?{parsed_ref.query}" if parsed_ref.query else "")
    return url_for(fallback_endpoint, **fallback_values)


def _is_valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email))


# ---------------------------------------------------------------------------
# Public Pages
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    """Home page with hero, trending genuine & fake deals, and 3-step How It Works."""
    products = db.query_all("SELECT * FROM products ORDER BY id ASC")
    enriched = [_enrich_product(p) for p in products]

    # Pick trending genuine deals first, plus notable fake/misleading examples
    genuine_deals = [p for p in enriched if p["analysis"]["verdict"] == "genuine"]
    fake_deals = [p for p in enriched if p["analysis"]["verdict"] == "fake"]
    misleading_deals = [p for p in enriched if p["analysis"]["verdict"] == "misleading"]

    # Sort genuine deals by highest actual discount
    genuine_deals.sort(key=lambda p: p["analysis"]["actual_discount_pct"], reverse=True)
    trending = (genuine_deals[:4] + fake_deals[:2] + misleading_deals[:2])[:6]

    stats = {
        "total_products": len(enriched),
        "genuine_count": len(genuine_deals),
        "fake_count": len(fake_deals),
        "stores_count": 3,
    }
    return render_template("index.html", trending=trending, stats=stats)


@app.route("/search")
def search():
    """Search and filter products by keyword, category, verdict, and sort order."""
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip().lower()
    verdict_filter = request.args.get("verdict", "").strip().lower()
    sort_by = request.args.get("sort", "relevance").strip().lower()

    sql = "SELECT * FROM products WHERE 1=1"
    params: list = []

    if q:
        sql += " AND (LOWER(name) LIKE ? OR LOWER(brand) LIKE ? OR LOWER(description) LIKE ?)"
        like_q = f"%{q.lower()}%"
        params.extend([like_q, like_q, like_q])

    valid_cats = {c["slug"] for c in CATEGORIES}
    if category in valid_cats:
        sql += " AND category = ?"
        params.append(category)
    else:
        category = ""

    sql += " ORDER BY id ASC"
    rows = db.query_all(sql, params)
    results = [_enrich_product(p) for p in rows]

    if verdict_filter in {"genuine", "misleading", "fake"}:
        results = [p for p in results if p["analysis"]["verdict"] == verdict_filter]
    else:
        verdict_filter = ""

    if sort_by == "price_asc":
        results.sort(key=lambda p: p["analysis"]["current_price"])
    elif sort_by == "price_desc":
        results.sort(key=lambda p: p["analysis"]["current_price"], reverse=True)
    elif sort_by == "discount_desc":
        results.sort(key=lambda p: p["analysis"]["actual_discount_pct"], reverse=True)

    return render_template(
        "search.html",
        products=results,
        q=q,
        selected_category=category,
        selected_verdict=verdict_filter,
        sort_by=sort_by,
    )


@app.route("/product/<int:product_id>")
def product_detail(product_id: int):
    """Product detail page with interactive Chart.js graph, detector, and comparison."""
    product = db.query_one("SELECT * FROM products WHERE id = ?", (product_id,))
    if not product:
        return render_template("error.html", code=404, message="Product not found."), 404

    enriched = _enrich_product(product)

    in_watchlist = False
    user_alerts: list[dict] = []
    if g.user:
        wl = db.query_one(
            "SELECT id FROM watchlist WHERE user_id = ? AND product_id = ?",
            (g.user["id"], product_id),
        )
        in_watchlist = wl is not None
        user_alerts = db.query_all(
            "SELECT * FROM alerts WHERE user_id = ? AND product_id = ? ORDER BY created_at DESC",
            (g.user["id"], product_id),
        )

    return render_template(
        "product.html",
        product=enriched,
        analysis=enriched["analysis"],
        store_prices=enriched["store_prices"],
        in_watchlist=in_watchlist,
        user_alerts=user_alerts,
    )


@app.route("/about")
def about():
    """About page explaining the problem, target users, and detection methodology."""
    return render_template("about.html")


# ---------------------------------------------------------------------------
# JSON API for Chart.js Price History Graph
# ---------------------------------------------------------------------------

@app.route("/api/products/<int:product_id>/history")
def api_product_history(product_id: int):
    """Return time-series price history formatted for Chart.js."""
    product = db.query_one("SELECT id, name FROM products WHERE id = ?", (product_id,))
    if not product:
        return jsonify({"error": "Product not found"}), 404

    range_param = request.args.get("range", "90d").lower()
    days_map = {"7d": 7, "30d": 30, "90d": 90, "3m": 90, "all": None}
    days_limit: Optional[int] = days_map.get(range_param, 90)

    rows = db.query_all(
        """
        SELECT ph.store_id, s.name AS store_name, s.badge_color, ph.price, ph.recorded_at
        FROM price_history ph
        JOIN stores s ON s.id = ph.store_id
        WHERE ph.product_id = ?
        ORDER BY ph.recorded_at ASC
        """,
        (product_id,),
    )
    if not rows:
        return jsonify({"labels": [], "datasets": [], "stats": {}})

    parsed = [(_parse_dt(r["recorded_at"]), r) for r in rows]
    latest_dt = max(dt for dt, _ in parsed)

    if days_limit is not None:
        cutoff = latest_dt - timedelta(days=days_limit)
        parsed = [(dt, r) for dt, r in parsed if dt >= cutoff]

    # Group by date label (YYYY-MM-DD)
    date_keys: list[str] = []
    date_set: set[str] = set()
    store_series: dict[str, dict] = {}
    daily_lowest: dict[str, float] = {}

    for dt, r in parsed:
        dkey = dt.strftime("%Y-%m-%d")
        if dkey not in date_set:
            date_set.add(dkey)
            date_keys.append(dkey)
        sname = r["store_name"]
        if sname not in store_series:
            store_series[sname] = {
                "label": sname,
                "color": r["badge_color"],
                "by_date": {},
            }
        price = float(r["price"])
        store_series[sname]["by_date"][dkey] = price
        if dkey not in daily_lowest or price < daily_lowest[dkey]:
            daily_lowest[dkey] = price

    lowest_points = [daily_lowest[d] for d in date_keys]
    min_p = min(lowest_points)
    max_p = max(
        p
        for s in store_series.values()
        for p in s["by_date"].values()
    )
    avg_p = round(sum(lowest_points) / len(lowest_points), 2)

    datasets = []
    for sname, sdata in store_series.items():
        datasets.append(
            {
                "label": sname,
                "color": sdata["color"],
                "data": [sdata["by_date"].get(d) for d in date_keys],
            }
        )

    pretty_labels = [datetime.strptime(d, "%Y-%m-%d").strftime("%d %b") for d in date_keys]

    return jsonify(
        {
            "labels": pretty_labels,
            "raw_dates": date_keys,
            "lowest_series": lowest_points,
            "datasets": datasets,
            "stats": {
                "lowest": round(min_p, 2),
                "highest": round(max_p, 2),
                "average": avg_p,
            },
        }
    )


# ---------------------------------------------------------------------------
# Authentication Routes
# ---------------------------------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():
    """Create a new user account with hashed password."""
    if g.user:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        error = None
        if len(username) < 3 or len(username) > 40 or not re.match(r"^[A-Za-z0-9_]+$", username):
            error = "Username must be 3-40 characters using only letters, numbers, or underscores."
        elif not _is_valid_email(email):
            error = "Please enter a valid email address."
        elif len(password) < 6:
            error = "Password must be at least 6 characters long."
        elif password != confirm_password:
            error = "Passwords do not match."
        else:
            existing = db.query_one(
                "SELECT id FROM users WHERE username = ? OR email = ?",
                (username, email),
            )
            if existing:
                error = "An account with that username or email already exists."

        if error:
            flash(error, "danger")
            return render_template("register.html", username=username, email=email)

        uid = db.execute_write(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, generate_password_hash(password)),
        )
        session["user_id"] = uid
        flash(f"Welcome, {username}! Your account is ready.", "success")
        return redirect(url_for("dashboard"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing user."""
    if g.user:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")
        next_url = request.form.get("next", "").strip()

        if not identifier or not password:
            flash("Please enter your username/email and password.", "danger")
            return render_template("login.html", identifier=identifier)

        user = db.query_one(
            "SELECT * FROM users WHERE username = ? OR email = ?",
            (identifier, identifier.lower()),
        )
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid username/email or password.", "danger")
            return render_template("login.html", identifier=identifier)

        session.clear()
        session["user_id"] = user["id"]
        flash(f"Logged in as {user['username']}.", "success")

        if next_url and next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        return redirect(url_for("dashboard"))

    return render_template("login.html", next_url=request.args.get("next", ""))


@app.route("/logout", methods=["POST", "GET"])
def logout():
    """End user session."""
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Watchlist & Price Drop Alerts Dashboard
# ---------------------------------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    """User Watchlist and Price Drop Alerts dashboard."""
    uid = g.user["id"]

    # Ensure alerts reflect latest prices
    db.check_and_trigger_alerts()

    wl_rows = db.query_all(
        """
        SELECT w.id AS watchlist_id, w.saved_price, w.created_at AS saved_at, p.*
        FROM watchlist w
        JOIN products p ON p.id = w.product_id
        WHERE w.user_id = ?
        ORDER BY w.created_at DESC
        """,
        (uid,),
    )
    watchlist_items = []
    for row in wl_rows:
        enriched = _enrich_product(row)
        saved_p = float(row["saved_price"])
        curr_p = enriched["analysis"]["current_price"]
        diff = round(curr_p - saved_p, 2)
        diff_pct = round((diff / saved_p) * 100, 1) if saved_p > 0 else 0.0
        enriched["saved_price"] = saved_p
        enriched["price_change"] = diff
        enriched["price_change_pct"] = diff_pct
        enriched["saved_at"] = row["saved_at"]
        watchlist_items.append(enriched)

    alert_rows = db.query_all(
        """
        SELECT a.*, p.name AS product_name, p.image_url, p.category, p.advertised_original_price
        FROM alerts a
        JOIN products p ON p.id = a.product_id
        WHERE a.user_id = ?
        ORDER BY a.is_triggered DESC, a.created_at DESC
        """,
        (uid,),
    )
    alerts = []
    for a in alert_rows:
        store_prices = db.get_latest_store_prices(a["product_id"])
        curr_p = min(float(sp["price"]) for sp in store_prices) if store_prices else float(a["advertised_original_price"])
        a_dict = dict(a)
        a_dict["current_price"] = curr_p
        alerts.append(a_dict)

    triggered_unread = [a for a in alerts if a["is_triggered"] and not a["is_read"]]

    return render_template(
        "dashboard.html",
        watchlist_items=watchlist_items,
        alerts=alerts,
        triggered_unread=triggered_unread,
    )


@app.route("/watchlist/add/<int:product_id>", methods=["POST"])
@login_required
def watchlist_add(product_id: int):
    """Save a product to the user's watchlist."""
    product = db.query_one("SELECT id, name FROM products WHERE id = ?", (product_id,))
    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("search"))

    existing = db.query_one(
        "SELECT id FROM watchlist WHERE user_id = ? AND product_id = ?",
        (g.user["id"], product_id),
    )
    if existing:
        flash(f"{product['name']} is already in your watchlist.", "info")
    else:
        store_prices = db.get_latest_store_prices(product_id)
        curr_p = min(float(sp["price"]) for sp in store_prices) if store_prices else 0.0
        db.execute_write(
            "INSERT INTO watchlist (user_id, product_id, saved_price) VALUES (?, ?, ?)",
            (g.user["id"], product_id, curr_p),
        )
        flash(f"Added {product['name']} to your watchlist!", "success")

    return redirect(_safe_redirect_target("product_detail", product_id=product_id))


@app.route("/watchlist/remove/<int:product_id>", methods=["POST"])
@login_required
def watchlist_remove(product_id: int):
    """Remove a product from the user's watchlist."""
    db.execute_write(
        "DELETE FROM watchlist WHERE user_id = ? AND product_id = ?",
        (g.user["id"], product_id),
    )
    flash("Removed item from your watchlist.", "info")
    return redirect(_safe_redirect_target("dashboard"))


@app.route("/alerts/create/<int:product_id>", methods=["POST"])
@login_required
def alert_create(product_id: int):
    """Create a price drop alert for a product."""
    product = db.query_one("SELECT id, name FROM products WHERE id = ?", (product_id,))
    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("search"))

    raw_target = request.form.get("target_price", "").strip()
    try:
        target_price = float(raw_target)
    except ValueError:
        flash("Please enter a valid numeric target price.", "danger")
        return redirect(url_for("product_detail", product_id=product_id))

    if not math.isfinite(target_price) or target_price <= 0 or target_price > 10_000_000:
        flash("Target price must be between Rs. 1 and Rs. 1,00,00,000.", "danger")
        return redirect(url_for("product_detail", product_id=product_id))

    db.execute_write(
        "INSERT INTO alerts (user_id, product_id, target_price) VALUES (?, ?, ?)",
        (g.user["id"], product_id, round(target_price, 2)),
    )
    triggered_now = db.check_and_trigger_alerts(product_id=product_id)
    if triggered_now > 0:
        flash(
            f"Alert created for Rs. {target_price:,.0f} — and the current price already meets your target!",
            "success",
        )
    else:
        flash(
            f"Price alert set! We'll notify you when {product['name']} drops to Rs. {target_price:,.0f}.",
            "success",
        )
    return redirect(_safe_redirect_target("product_detail", product_id=product_id))


@app.route("/alerts/delete/<int:alert_id>", methods=["POST"])
@login_required
def alert_delete(alert_id: int):
    """Delete an alert belonging to the logged-in user."""
    db.execute_write(
        "DELETE FROM alerts WHERE id = ? AND user_id = ?",
        (alert_id, g.user["id"]),
    )
    flash("Price alert deleted.", "info")
    return redirect(_safe_redirect_target("dashboard"))


@app.route("/alerts/mark-read", methods=["POST"])
@login_required
def alerts_mark_read():
    """Mark all triggered alerts for the current user as read."""
    db.execute_write(
        "UPDATE alerts SET is_read = 1 WHERE user_id = ? AND is_triggered = 1",
        (g.user["id"],),
    )
    flash("All notifications marked as read.", "info")
    return redirect(url_for("dashboard"))


@app.route("/demo/simulate", methods=["POST"])
def demo_simulate():
    """Run one simulated daily price update tick from the UI for live demonstration."""
    summary = simulate_daily_update()
    flash(
        f"Simulated today's price updates across {summary['products_updated']} products "
        f"({summary['alerts_triggered']} new alerts triggered).",
        "info",
    )
    return redirect(_safe_redirect_target("index"))


# ---------------------------------------------------------------------------
# Error Handlers
# ---------------------------------------------------------------------------

@app.errorhandler(404)
def page_not_found(_err):
    return render_template("error.html", code=404, message="The page you requested could not be found."), 404


@app.errorhandler(500)
def internal_error(_err):
    return render_template("error.html", code=500, message="Something went wrong on our end. Please try again."), 500


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
