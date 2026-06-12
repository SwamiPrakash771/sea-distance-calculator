import searoute


def calculate_sea_distance(origin_lon_lat: list, dest_lon_lat: list) -> dict:
    """
    Calculate the shortest sea route distance between two points.

    Args:
        origin_lon_lat : [longitude, latitude]
        dest_lon_lat   : [longitude, latitude]

    Returns:
        dict with distance_km, distance_nm, duration_hours, geometry (GeoJSON LineString)
    """
    route_km   = searoute.searoute(origin_lon_lat, dest_lon_lat, units="km",   speed_knot=24)
    route_nm   = searoute.searoute(origin_lon_lat, dest_lon_lat, units="naut", speed_knot=24)

    distance_km = route_km["properties"]["length"]
    distance_nm = route_nm["properties"]["length"]
    duration_h  = route_km["properties"]["duration_hours"]

    return {
        "distance_km":     round(distance_km, 2),
        "distance_nm":     round(distance_nm, 2),
        "duration_hours":  round(duration_h, 2),
        "geometry":        route_km["geometry"],
    }


SAMPLE_ROUTES = [
    {
        "label":  "Mumbai (India) → Rotterdam (Netherlands)",
        "origin": [72.8353, 18.9387],
        "dest":   [4.4792,  51.9225],
    },
    {
        "label":  "Shanghai (China) → Los Angeles (USA)",
        "origin": [121.4737, 31.2304],
        "dest":   [-118.2621, 33.7295],
    },
    {
        "label":  "New York (USA) → Southampton (UK)",
        "origin": [-74.0060, 40.6643],
        "dest":   [-1.4014,  50.8982],
    },
    {
        "label":  "Singapore → Dubai (UAE)",
        "origin": [103.8198, 1.3521],
        "dest":   [55.1713, 25.0657],
    },
]


def print_result(label: str, origin: list, dest: list, result: dict):
    print(f"\n  Route   : {label}")
    print(f"  From    : lon={origin[0]}, lat={origin[1]}")
    print(f"  To      : lon={dest[0]},  lat={dest[1]}")
    print(f"  Distance: {result['distance_km']:>10,.2f} km")
    print(f"          : {result['distance_nm']:>10,.2f} nautical miles")
    print(f"  ETA     : {result['duration_hours']:>10,.2f} hours  (@ 24 knots)")


def main():
    print("=" * 60)
    print("  Sea Route Distance Calculator  (searoute — marnet graph)")
    print("  Actual navigable sea paths, not straight-line Haversine")
    print("=" * 60)

    print("\n--- Sample Routes ---")
    for r in SAMPLE_ROUTES:
        result = calculate_sea_distance(r["origin"], r["dest"])
        print_result(r["label"], r["origin"], r["dest"], result)

    print("\n" + "=" * 60)
    print("  Custom Route  (Ctrl+C to exit)")
    print("=" * 60)

    try:
        while True:
            print()
            origin_lon = float(input("Origin  Longitude : "))
            origin_lat = float(input("Origin  Latitude  : "))
            dest_lon   = float(input("Dest    Longitude : "))
            dest_lat   = float(input("Dest    Latitude  : "))

            result = calculate_sea_distance(
                [origin_lon, origin_lat],
                [dest_lon,   dest_lat],
            )
            print_result("Custom route", [origin_lon, origin_lat], [dest_lon, dest_lat], result)
    except (KeyboardInterrupt, EOFError):
        print("\nDone.")


if __name__ == "__main__":
    main()
