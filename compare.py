"""
Compare sea route distances computed by searoute vs scgraph (marnet graph),
and the straight-line Haversine great-circle distance.

Haversine = shortest path over the Earth's surface ignoring land/water.
searoute / scgraph = navigable sea route on the marnet maritime graph.
"""

import math
import searoute
from scgraph.geographs.marnet import marnet_geograph

ROUTES = [
    {
        "label":  "Gulf of Oman to Abu Dhabi",
        "origin": [58.5922, 23.6139],   # Muscat anchorage, Gulf of Oman  [lon, lat]
        "dest":   [54.3705, 24.4539],   # Abu Dhabi port
    },
    {
        "label":  "Mumbai to Rotterdam",
        "origin": [72.8353, 18.9387],
        "dest":   [4.4792,  51.9225],
    },
    {
        "label":  "Shanghai to Los Angeles",
        "origin": [121.4737, 31.2304],
        "dest":   [-118.2621, 33.7295],
    },
    {
        "label":  "New York to Southampton",
        "origin": [-74.0060, 40.6643],
        "dest":   [-1.4014,  50.8982],
    },
    {
        "label":  "Singapore to Dubai",
        "origin": [103.8198, 1.3521],
        "dest":   [55.1713, 25.0657],
    },
]


def haversine_km(origin_lon_lat, dest_lon_lat):
    """Great-circle distance via Haversine formula (ignores land)."""
    R = 6371.0
    lon1, lat1 = math.radians(origin_lon_lat[0]), math.radians(origin_lon_lat[1])
    lon2, lat2 = math.radians(dest_lon_lat[0]),   math.radians(dest_lon_lat[1])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return R * 2 * math.asin(math.sqrt(a))


def searoute_calc(origin_lon_lat, dest_lon_lat):
    r = searoute.searoute(origin_lon_lat, dest_lon_lat, units="km", speed_knot=24)
    return r["properties"]["length"]


def scgraph_calc(origin_lon_lat, dest_lon_lat):
    result = marnet_geograph.get_shortest_path(
        origin_node={"latitude": origin_lon_lat[1], "longitude": origin_lon_lat[0]},
        destination_node={"latitude": dest_lon_lat[1], "longitude": dest_lon_lat[0]},
        output_units="km",
    )
    return result["length"]


def main():
    col_w = 26
    header = (
        f"{'Route':<{col_w}}"
        f"{'Haversine (km)':>16}"
        f"{'searoute (km)':>15}"
        f"{'scgraph (km)':>14}"
        f"{'SR vs HV':>11}"
        f"{'SC vs HV':>11}"
    )
    sep = "=" * len(header)

    print(sep)
    print("  Sea Distance 3-way Comparison")
    print("  Haversine = straight-line great-circle (ignores land)")
    print("  searoute / scgraph = actual navigable sea route")
    print(sep)
    print(header)
    print("-" * len(header))

    for r in ROUTES:
        hv_km = haversine_km(r["origin"], r["dest"])
        sr_km = searoute_calc(r["origin"], r["dest"])
        sc_km = scgraph_calc(r["origin"], r["dest"])
        sr_overhead = ((sr_km - hv_km) / hv_km) * 100
        sc_overhead = ((sc_km - hv_km) / hv_km) * 100
        print(
            f"{r['label']:<{col_w}}"
            f"{hv_km:>16,.1f}"
            f"{sr_km:>15,.1f}"
            f"{sc_km:>14,.1f}"
            f"{sr_overhead:>+10.1f}%"
            f"{sc_overhead:>+10.1f}%"
        )

    print(sep)
    print()
    print("SR vs HV / SC vs HV = how much longer the sea route is vs straight-line.")
    print("A large % means the route detours significantly (straits, coastlines).")


if __name__ == "__main__":
    main()
