import os
import re
import requests

SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
SUPABASE_KEY = os.environ["SUPABASE_SERVICE_KEY"]

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=minimal",
}

# Varsayılan yedek tarifeler (TL/kWh) - canlı kaynak çekilemeyen veya az sayılı ağlar için
DEFAULT_AC_PRICE = 9.95
DEFAULT_DC_PRICE = 14.98

# Marka bazlı AC/DC tarifeler (TL/kWh) - ihtiyacına göre buradaki değerleri güncelle
BRAND_TARIFFS = {
    "ZES": {"ac": 9.95, "dc": 14.98},
    "TRUGO": {"ac": 9.95, "dc": 14.98},
    "WAT": {"ac": 9.95, "dc": 13.99},
    "WAT MOBILITE": {"ac": 9.95, "dc": 13.99},
    "ESARJ": {"ac": 10.99, "dc": 16.49},
    "TESLA": {"ac": 10.50, "dc": 13.00},
    "OVOLT": {"ac": 9.95, "dc": 14.50},
    "ASTOR": {"ac": 9.95, "dc": 13.90},
    "SHELL": {"ac": 10.50, "dc": 15.90},
    "EN YAKIT": {"ac": 9.95, "dc": 13.90},
    "G-CHARGE": {"ac": 9.95, "dc": 14.50},
    "CV": {"ac": 9.95, "dc": 14.50},
    "D-CHARGE": {"ac": 9.95, "dc": 14.50},
    "E-POWER": {"ac": 9.95, "dc": 14.50},
    "TUNCMAITIK": {"ac": 9.95, "dc": 14.50},
    "TUNCMATIK": {"ac": 9.95, "dc": 14.50},
    "NEVA SARJ": {"ac": 9.95, "dc": 14.50},
    "SHARZ.NET": {"ac": 9.95, "dc": 14.90},
    "BIOGREEN": {"ac": 9.95, "dc": 14.50},
    "ZEPLIN": {"ac": 9.95, "dc": 14.50},
    "GE CHARGE": {"ac": 9.95, "dc": 14.50},
    "POWERSARJ": {"ac": 9.95, "dc": 14.50},
    "ENERTURK RHG ENERJI": {"ac": 9.95, "dc": 14.50},
    "MIGGO": {"ac": 9.95, "dc": 14.50},
    "5 SARJ": {"ac": 9.95, "dc": 14.50},
    "VOLTUP": {"ac": 9.95, "dc": 14.50},
    "RST CHARGEPOINT": {"ac": 9.95, "dc": 14.50},
    "CTG ELEKTRIK": {"ac": 9.95, "dc": 14.50},
    "OTOJET": {"ac": 9.95, "dc": 14.50},
    "ELARIS": {"ac": 9.95, "dc": 14.50},
    "AOS": {"ac": 9.95, "dc": 14.50},
}

def normalize_brand(name: str) -> str:
    s = (name or "").strip().upper()
    replacements = {
        "İ": "I", "İ": "I", "Ş": "S", "Ğ": "G",
        "Ü": "U", "Ö": "O", "Ç": "C",
    }
    for src, dst in replacements.items():
        s = s.replace(src, dst)
    s = re.sub(r"\s+", " ", s)
    return s

def fetch_live_overrides() -> dict:
    """
    İleride erişilebilen resmi JSON/HTML tarife kaynakları varsa
    BURAYA ekleyip BRAND_TARIFFS üzerine yazdırabilirsin.
    Ağ erişimi/CORS/bot koruması olan sayfalarda sessizce boş döner.
    """
    overrides = {}
    return overrides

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
    tariffs = {k: dict(v) for k, v in BRAND_TARIFFS.items()}
    for brand_key, override in fetch_live_overrides().items():
        norm_key = normalize_brand(brand_key)
        if norm_key in tariffs:
            tariffs[norm_key].update(override)
        else:
            tariffs[norm_key] = override

    stations = get_ev_stations()
    updated = 0
    fallback_used = 0

    for st in stations:
        norm_brand = normalize_brand(st.get("brand") or "")
        info = normalize_brand(f"{st.get('socket_types') or ''} {st.get('power_kw') or ''}")
        is_dc = ("DC" in info) or ("CCS" in info) or ("SUPERCHARGER" in info)

        matched_tariff = None
        if norm_brand in tariffs:
            matched_tariff = tariffs[norm_brand]
        else:
            for key, tariff in tariffs.items():
                if key in norm_brand:
                    matched_tariff = tariff
                    break

        if matched_tariff:
            new_price = matched_tariff["dc"] if is_dc else matched_tariff["ac"]
        else:
            new_price = DEFAULT_DC_PRICE if is_dc else DEFAULT_AC_PRICE
            fallback_used += 1

        update_station_price(st["id"], new_price)
        updated += 1

    print(f"Toplam: {len(stations)} | Güncellenen: {updated} | Yedek tarife: {fallback_used}")

if __name__ == "__main__":
    main()
