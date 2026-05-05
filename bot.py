"""
Blinkit Stock Checker Bot
Monitors products and sends Telegram alerts when they come in stock.
"""
import os
import time
import asyncio
import threading
import requests
import httpx
from bs4 import BeautifulSoup
from flask import Flask, jsonify

# ─────────────────────────────────────────────────────────────
#  CONFIGURATION — Edit products here
# ─────────────────────────────────────────────────────────────

PRODUCTS = [
    {
        "name": "Hot Wheels Formula 1 Scuderia Ferrari HP Die-Cast Car",
        "url": "https://blinkit.com/prn/hot-wheels-formula-1-scuderia-ferrari-hp-die-cast-car/prid/772252",
        "pincode": "201013",
    },
    {
        "name": "Hot Wheels Ferrari Dino 206 GT Die-Cast Car",
        "url": "https://blinkit.com/prn/hot-wheels-ferrari-dino-206gt-die-cast-car/prid/771903",
        "pincode": "201013",
    },
    {
        "name": "Hot Wheels '16 Lamborghini Centenario Roadster Die-Cast Car",
        "url": "https://blinkit.com/prn/hot-wheels-16-lamborghini-centenario-roadster-die-cast-car/prid/772660",
        "pincode": "201013",
    },
    {
        "name": "Hot Wheels Porsche 911 Carrera Die-Cast Car",
        "url": "https://blinkit.com/prn/hot-wheels-porsche-911-carrera-die-cast-car/prid/771643",
        "pincode": "201013",
    },
    {
        "name": "Hot Wheels '20 Toyota GR Supra Die-Cast Car",
        "url": "https://blinkit.com/prn/hot-wheels-20-toyota-gr-supra-die-cast-car/prid/771926",
        "pincode": "201013",
    },
    {
        "name": "Hot Wheels 2020 Ford Mustang Shelby GT500 Die-Cast Car",
        "url": "https://blinkit.com/prn/hot-wheels-2020-ford-mustang-shelby-gt500-die-cast-car/prid/772615",
        "pincode": "201013",
    },
    {
        "name": "Hot Wheels 2024 Aston Martin Vantage GT3 Die-Cast Car",
        "url": "https://blinkit.com/prn/hot-wheels-2024-aston-martin-vantage-gt3-die-cast-car/prid/772621",
        "pincode": "201013",
    },
    {
        "name": "Hot Wheels Fast & Furious Lamborghini Aventador Coupe Die-Cast Car",
        "url": "https://blinkit.com/prn/hot-wheels-fast-furious-lamborghini-aventador-coupe-die-cast-car/prid/773341",
        "pincode": "201013",
    },
    {
        "name": "Hot Wheels 2019 Jeep Grand Cherokee Trackhawk Die-Cast Car",
        "url": "https://blinkit.com/prn/hot-wheels-2019-jeep-grand-cherokee-trackhawk-die-cast-car/prid/774058",
        "pincode": "201013",
    },
    {
        "name": "Hot Wheels BMW M3 Die-Cast Car",
        "url": "https://blinkit.com/prn/hot-wheels-bmw-m3-die-cast-car/prid/774048",
        "pincode": "201013",
    },
    {
        "name": "Hot Wheels 2016 Ford GT Race Course Die-Cast Car",
        "url": "https://blinkit.com/prn/hot-wheels-2016-ford-gt-race-course-die-cast-car/prid/772322",
        "pincode": "201013",
    },
]

CHECK_INTERVAL_SECONDS = 120  # 2 minutes

# ─────────────────────────────────────────────────────────────
#  TELEGRAM
# ─────────────────────────────────────────────────────────────

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID   = os.environ.get("TELEGRAM_CHAT_ID", "")


def send_telegram(text: str) -> bool:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("[ERROR] Telegram credentials not set.")
        return False
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        r = requests.post(url, json={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": text,
            "parse_mode": "HTML",
        }, timeout=10)
        r.raise_for_status()
        return True
    except Exception as e:
        print(f"[ERROR] Telegram: {e}")
        return False


def notify_startup():
    lines = "\n".join(f"  • {p['name']}" for p in PRODUCTS)
    send_telegram(
        f"🤖 <b>Blinkit Stock Bot Started</b>\n\n"
        f"Monitoring <b>{len(PRODUCTS)}</b> product(s):\n{lines}\n\n"
        f"Check interval: every <b>{CHECK_INTERVAL_SECONDS // 60} minutes</b>\n"
        f"You'll be notified as soon as any item is in stock!"
    )


def notify_in_stock(name: str, url: str, pincode: str):
    send_telegram(
        f"🟢 <b>IN STOCK on Blinkit!</b>\n\n"
        f"📦 <b>{name}</b>\n"
        f"📍 Pincode: <b>{pincode}</b>\n\n"
        f'<a href="{url}">👉 Buy it now on Blinkit</a>'
    )


# ─────────────────────────────────────────────────────────────
#  STOCK CHECKER
# ─────────────────────────────────────────────────────────────

IN_STOCK_SIGNALS     = ["add to cart", "add to basket", '"in_stock":true', '"availability":"instock"']
OUT_OF_STOCK_SIGNALS = ["out of stock", "notify me", '"in_stock":false', '"availability":"outofstock"']

BASE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
    "Referer": "https://blinkit.com/",
    "gr-city-id": "307",
    "gr-lat": "28.5355",
    "gr-lng": "77.391",
}


def is_in_stock(url: str, pincode: str) -> bool:
    headers = {**BASE_HEADERS, "gr-pincode": pincode}
    with httpx.Client(timeout=30, follow_redirects=True, headers=headers) as client:
        response = client.get(url)
        response.raise_for_status()
    html = response.text.lower()
    soup = BeautifulSoup(response.text, "lxml")
    for script in soup.find_all("script", type="application/ld+json"):
        content = (script.string or "").lower()
        if "instock" in content:
            return True
        if "outofstock" in content:
            return False
    found_in  = any(s in html for s in IN_STOCK_SIGNALS)
    found_out = any(s in html for s in OUT_OF_STOCK_SIGNALS)
    return found_in and not found_out


# ─────────────────────────────────────────────────────────────
#  BOT LOOP
# ─────────────────────────────────────────────────────────────

_status = {"started_at": None, "checks": 0, "last_check": None}


async def bot_loop():
    print("=" * 60)
    print(f"  Blinkit Stock Bot — {len(PRODUCTS)} products — every {CHECK_INTERVAL_SECONDS // 60} min")
    print("=" * 60)
    notify_startup()
    _status["started_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    check_count = 0

    while True:
        check_count += 1
        _status["checks"] = check_count
        _status["last_check"] = time.strftime("%Y-%m-%d %H:%M:%S")
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        next_t = time.strftime("%H:%M:%S", time.localtime(time.time() + CHECK_INTERVAL_SECONDS))
        print(f"\n[{ts}] ── Check #{check_count} ──")

        for p in PRODUCTS:
            short = p["name"][:45] + ("…" if len(p["name"]) > 45 else "")
            print(f"  Checking: {short}")
            try:
                if is_in_stock(p["url"], p["pincode"]):
                    print(f"  ✅ IN STOCK!")
                    notify_in_stock(p["name"], p["url"], p["pincode"])
                else:
                    print(f"  ❌ Out of stock.")
            except Exception as e:
                print(f"  [ERROR] {e}")

        print(f"[{ts}] Next check at {next_t}.")
        await asyncio.sleep(CHECK_INTERVAL_SECONDS)


def start_bot_thread():
    asyncio.run(bot_loop())


# ─────────────────────────────────────────────────────────────
#  WEB SERVER (required by Railway / Replit)
# ─────────────────────────────────────────────────────────────

app = Flask(__name__)


@app.route("/healthz")
def healthz():
    return jsonify({"status": "ok", **_status}), 200


@app.route("/")
def index():
    return jsonify({
        "name": "Blinkit Stock Checker Bot",
        "products": len(PRODUCTS),
        **_status,
    }), 200


if __name__ == "__main__":
    thread = threading.Thread(target=start_bot_thread, daemon=True)
    thread.start()
    port = int(os.environ.get("PORT", 8080))
    print(f"[INFO] Server on port {port}")
    app.run(host="0.0.0.0", port=port)
