import os
import requests
from datetime import datetime, timezone

SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
SUPABASE_KEY = os.environ["SUPABASE_SERVICE_KEY"]

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=minimal",
}

def fetch_brand_prices():
    """
    Burada şarj ağlarının resmi tarife sayfalarından veya JSON API'lerinden
    güncel kWh fiyatları çekilir. Örnek yapı:
    """
    # TODO: İlk adımda hedeflediğimiz şarj ağlarının canlı URL/API'lerini buraya bağlayacağız.
    # Örnek çıktı formatı (TL/kWh):
    return {
        "ZES": {"ac": 8.99, "dc": 10.99},
        "ESARJ": {"ac": 9.40, "dc": 11.90},
        "TRUGO": {"ac": 8.49, "dc": 10.60},
        "VOLTRUN": {"ac": 8.75, "dc": 11.50},
    }

def get_ev_stations():
    url = f"{SUPABASE_URL}/rest/v1/ev_charging_stations?select=id,brand,name,socket_types,power_kw"
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    return r.json()

def update_station_price(station_id, price_kwh):
    url = f"{SUPABASE_URL}/rest/v1/ev_charging_stations?id=eq.{station_id}"
    payload = {
        "price_kwh": price_kwh,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    r = requests.patch(url, headers=HEADERS, json=payload, timeout=20)
    r.raise_for_status()

def main():
    prices = fetch_brand_prices()
    stations = get_ev_stations()
    updated = 0

    for st in stations:
        brand_raw = (st.get("brand") or "").upper()
        info = f"{st.get('socket_types') or ''} {st.get('power_kw') or ''}".upper()
        is_dc = ("DC" in info) or ("CCS" in info)

        for key, tariff in prices.items():
            if key in brand_raw:
                new_price = tariff["dc"] if is_dc else tariff["ac"]
                update_station_price(st["id"], new_price)
                updated += 1
                break

    print(f"Güncellenen şarj istasyonu sayısı: {updated}")

if __name__ == "__main__":
    main()
