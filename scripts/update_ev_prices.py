def update_station_price(station_id, price_kwh):
    url = f"{SUPABASE_URL}/rest/v1/ev_charging_stations"
    params = {"id": f"eq.{station_id}"}

    payload = {
        "price_kwh": price_kwh,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    r = requests.patch(url, headers=HEADERS, params=params, json=payload, timeout=20)

    # Tabloda updated_at yoksa veya tipi farklıysa sadece price_kwh ile dene
    if r.status_code == 400 and "updated_at" in r.text:
        r = requests.patch(url, headers=HEADERS, params=params, json={"price_kwh": price_kwh}, timeout=20)

    if not r.ok:
        raise RuntimeError(f"PATCH hata ({r.status_code}) id={station_id}: {r.text}")
