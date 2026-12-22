import os
import requests

SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
SUPABASE_KEY = os.environ["SUPABASE_SERVICE_KEY"]

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=minimal",
}

def fetch_brand_prices():
    # TODO: Hedef şarj ağlarının tarife/API kaynakları eklenecek
    return {
        "TESLA": {"ac": 10.50, "dc": 13.00},
        "ZES": {"ac": 9.95, "dc": 14.98},
        "ESARJ": {"ac": 10.99, "dc": 16.49},
        "TRUGO": {"ac": 9.95, "dc": 14.98},
    }

def get_ev_stations():
    url = f"{SUPABASE_URL}/rest/v1/ev_charging_stations"
    params = {"select": "id,brand,name,socket_types,power_kw,price_kwh"}
    r = requests.get(url, headers=HEADERS, params=params, timeout=20)
    r.raise_for_status()
    return r.json()

def update_station_price(station_id, price_kwh):
    url = f"{SUPABASE_URL}/rest/v1/ev_charging_stations"
    params = {"id": f"eq.{station_id}"}
    r = requests.patch(url, headers=HEADERS, params=params, json={"price_kwh": price_kwh}, timeout=20)
    if not r.ok:
        raise RuntimeError(f"PATCH hata ({r.status_code}) id={station_id}: {r.text}")

def main():
    prices = fetch_brand_prices()
    stations = get_ev_stations()
    updated = 0
    skipped = 0

    for st in stations:
        brand_raw = (st.get("brand") or "").upper()
        info = f"{st.get('socket_types') or ''} {st.get('power_kw') or ''}".upper()
        is_dc = ("DC" in info) or ("CCS" in info)

        matched = False
        for key, tariff in prices.items():
            if key in brand_raw:
                new_price = tariff["dc"] if is_dc else tariff["ac"]
                update_station_price(st["id"], new_price)
                updated += 1
                matched = True
                break

        if not matched:
            skipped += 1

    print(f"Toplam: {len(stations)} | Güncellenen: {updated} | Eşleşmeyen: {skipped}")

if __name__ == "__main__":
    main()
