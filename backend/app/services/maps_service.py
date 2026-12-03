from copy import deepcopy
from threading import RLock
from typing import Any, Dict, List, Tuple

import requests
from cachetools import TTLCache


CLINIC_CACHE_TTL_SECONDS = 300
CLINIC_REQUEST_TIMEOUT_SECONDS = 12

# Nearby results change slowly, while conversations commonly reuse the same
# coordinates. Rounding to three decimals groups locations within roughly
# 100 metres without persisting a user's exact GPS coordinates.
_clinic_cache: TTLCache = TTLCache(maxsize=256, ttl=CLINIC_CACHE_TTL_SECONDS)
_clinic_cache_lock = RLock()


REGIONAL_HOTLINES = {
    "South Africa": {
        "National Emergency (Mobile)": "112",
        "Ambulance and Fire": "10177",
        "Police": "10111",
        "SADAG Mental Health Helpline": "0800 567 567",
        "Poison Control": "0861 555 777"
    },
    "Kenya": {
        "National Emergency": "999",
        "Police": "112",
        "Ambulance": "1199",
        "Red Cross": "1199"
    },
    "Uganda": {
        "National Emergency": "999",
        "Police": "112",
        "Ambulance (Red Cross)": "0414 258 564"
    }
}


def _clinic_cache_key(lat: float, lon: float, radius_meters: int) -> Tuple[float, float, int]:
    return (round(lat, 3), round(lon, 3), radius_meters)


def clear_clinic_cache() -> None:
    """Clear cached clinic results, primarily for tests and maintenance."""
    with _clinic_cache_lock:
        _clinic_cache.clear()


def get_nearest_clinics(lat: float, lon: float, radius_meters: int = 5000) -> List[Dict[str, Any]]:
    """
    Queries the free OpenStreetMap Overpass API to find hospitals and clinics 
    within a specific radius of the user's GPS coordinates.
    """
    cache_key = _clinic_cache_key(lat, lon, radius_meters)
    with _clinic_cache_lock:
        cached_clinics = _clinic_cache.get(cache_key)

    if cached_clinics is not None:
        return deepcopy(cached_clinics)

    overpass_url = "https://overpass-api.de/api/interpreter"
    overpass_query = f"""
    [out:json][timeout:10];
    (
      node["amenity"="clinic"](around:{radius_meters},{lat},{lon});
      node["amenity"="hospital"](around:{radius_meters},{lat},{lon});
    );
    out 5;
    """
    
    try:
        response = requests.post(
            overpass_url,
            data=overpass_query,
            timeout=CLINIC_REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        data = response.json()
        
        clinics = []
        for element in data.get("elements", []):
            tags = element.get("tags", {})
            name = tags.get("name", "Unnamed Medical Facility")
            
            street = tags.get("addr:street", "")
            city = tags.get("addr:city", "")
            address = f"{street}, {city}".strip(", ")

            hours = tags.get("opening_hours", "Hours not listed - Please call ahead")
            
            clinics.append({
                "name": name,
                "address": address if address else "Address not listed",
                "hours": hours,
                "latitude": element.get("lat"),
                "longitude": element.get("lon")
            })
            
        with _clinic_cache_lock:
            _clinic_cache[cache_key] = deepcopy(clinics)

        return clinics

    except Exception as e:
        print(f"Overpass API Error: {e}")
        return []

# --- Quick Test Block ---
if __name__ == "__main__":
    # Testing with coordinates roughly in Johannesburg
    test_lat, test_lon = -26.2041, 28.0473 
    print("--- Testing Map Service ---")
    results = get_nearest_clinics(test_lat, test_lon)
    
    for c in results:
        print(f" {c['name']} - {c['address']} - {c['hours']}")
