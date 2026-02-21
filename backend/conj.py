# conj.py
# Enhanced collision detection and avoidance system
import math
import time
from typing import List, Dict, Tuple, Optional

def haversine_km(lat1, lon1, lat2, lon2):
    """Approx great-circle distance for lat/lon (km) – spherical Earth."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1))
         * math.cos(math.radians(lat2))
         * (math.sin(dlon / 2) ** 2))
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def euclidean_km_from_latlonalt(lat1, lon1, alt1_km, lat2, lon2, alt2_km):
    """Approx ECEF Euclidean distance (km) from lat/lon/alt."""
    R = 6371.0  # mean Earth radius in km

    def to_ecef(lat, lon, alt_km):
        phi = math.radians(lat)
        lam = math.radians(lon)
        r = R + alt_km
        x = r * math.cos(phi) * math.cos(lam)
        y = r * math.cos(phi) * math.sin(lam)
        z = r * math.sin(phi)
        return (x, y, z)

    x1, y1, z1 = to_ecef(lat1, lon1, alt1_km)
    x2, y2, z2 = to_ecef(lat2, lon2, alt2_km)
    return math.sqrt((x1 - x2) ** 2 + (y1 - y2) ** 2 + (z1 - z2) ** 2)

def calculate_relative_velocity(sat1: Dict, sat2: Dict, prev_positions: Dict) -> Optional[float]:
    """
    Calculate relative velocity between two satellites in km/s.
    Uses previous positions if available, otherwise estimates from orbital characteristics.
    """
    # Try to get previous positions for velocity calculation
    sat1_prev = prev_positions.get(sat1.get('satid'))
    sat2_prev = prev_positions.get(sat2.get('satid'))
    
    if sat1_prev and sat2_prev:
        # Calculate velocity from position change
        dt = sat1.get('last_update', 0) - sat1_prev.get('last_update', 0)
        if dt > 0:
            d1 = euclidean_km_from_latlonalt(
                sat1_prev['satlat'], sat1_prev['satlng'], sat1_prev.get('satalt', 0),
                sat1['satlat'], sat1['satlng'], sat1.get('satalt', 0)
            )
            d2 = euclidean_km_from_latlonalt(
                sat2_prev['satlat'], sat2_prev['satlng'], sat2_prev.get('satalt', 0),
                sat2['satlat'], sat2['satlng'], sat2.get('satalt', 0)
            )
            # Approximate relative velocity
            v1 = d1 / dt if dt > 0 else 0
            v2 = d2 / dt if dt > 0 else 0
            return abs(v1 - v2)
    
    # Fallback: estimate from orbital altitude
    alt1 = sat1.get('satalt', 0)
    alt2 = sat2.get('satalt', 0)
    # Orbital velocity approximation: v ≈ sqrt(GM/r) ≈ 7.8 km/s at LEO
    # Simplified: higher altitude = lower velocity
    v1_est = 7.8 * (6371.0 / (6371.0 + alt1)) ** 0.5 if alt1 > 0 else 7.8
    v2_est = 7.8 * (6371.0 / (6371.0 + alt2)) ** 0.5 if alt2 > 0 else 3.0  # GEO ~3 km/s
    return abs(v1_est - v2_est)

def estimate_time_to_collision(sat1: Dict, sat2: Dict, distance_km: float, 
                               relative_velocity_km_s: Optional[float] = None) -> Optional[float]:
    """Estimate time to collision in seconds."""
    if relative_velocity_km_s is None:
        relative_velocity_km_s = calculate_relative_velocity(sat1, sat2, {})
    
    if relative_velocity_km_s <= 0:
        return None
    
    # Simple linear approximation (assumes constant velocity)
    ttc = distance_km / relative_velocity_km_s
    return ttc if ttc > 0 else None

def calculate_collision_probability(distance_km: float, relative_velocity_km_s: Optional[float],
                                   sat1: Dict, sat2: Dict) -> float:
    """
    Calculate collision probability (0-1 scale).
    Simplified model based on distance and relative velocity.
    """
    # Critical distance thresholds
    CRITICAL_DISTANCE = 1.0  # km
    WARNING_DISTANCE = 5.0   # km
    
    if distance_km <= CRITICAL_DISTANCE:
        base_prob = 0.9
    elif distance_km <= WARNING_DISTANCE:
        base_prob = 0.5 - (distance_km - CRITICAL_DISTANCE) / (WARNING_DISTANCE - CRITICAL_DISTANCE) * 0.4
    else:
        base_prob = 0.1
    
    # Adjust based on relative velocity (higher velocity = higher risk)
    if relative_velocity_km_s:
        vel_factor = min(relative_velocity_km_s / 10.0, 1.0)  # Normalize to 10 km/s max
        base_prob = base_prob * (0.5 + 0.5 * vel_factor)
    
    return min(max(base_prob, 0.0), 1.0)

def get_severity_level(distance_km: float, ttc_seconds: Optional[float], 
                      collision_prob: float) -> str:
    """Determine collision severity level."""
    if distance_km < 0.5:
        return "imminent"
    elif distance_km < 1.0 or (ttc_seconds and ttc_seconds < 60):
        return "critical"
    elif distance_km < 2.0 or collision_prob > 0.5:
        return "warning"
    else:
        return "caution"

def suggest_avoidance_maneuver(sat1: Dict, sat2: Dict, distance_km: float) -> Dict:
    """
    Suggest avoidance maneuvers based on satellite characteristics.
    Returns a dict with maneuver recommendations.
    """
    alt1 = sat1.get('satalt', 0)
    alt2 = sat2.get('satalt', 0)
    alt_diff = abs(alt1 - alt2)
    
    maneuvers = []
    priority = "medium"
    
    # Altitude-based avoidance
    if alt_diff < 10:  # Similar altitudes - high risk
        if sat1.get('category') == 'LEO' and sat2.get('category') == 'LEO':
            # Suggest altitude change for LEO satellites
            recommended_alt_change = max(5.0, distance_km * 0.5)
            maneuvers.append({
                "type": "altitude_change",
                "satellite": sat1.get('satname', 'Unknown'),
                "recommendation": f"Increase altitude by {recommended_alt_change:.1f} km",
                "delta_v_estimate": f"{recommended_alt_change * 0.01:.3f} km/s"
            })
            priority = "high"
        elif sat1.get('category') == 'GEO' or sat2.get('category') == 'GEO':
            # GEO satellites - suggest station keeping adjustment
            maneuvers.append({
                "type": "station_keeping",
                "satellite": sat1.get('satname', 'Unknown'),
                "recommendation": "Adjust station-keeping parameters",
                "delta_v_estimate": "0.001 km/s"
            })
            priority = "high"
    
    # Plane change for crossing orbits
    if alt_diff < 50:
        maneuvers.append({
            "type": "plane_change",
            "satellite": sat1.get('satname', 'Unknown'),
            "recommendation": "Consider orbital plane adjustment",
            "delta_v_estimate": "0.1-0.5 km/s"
        })
    
    # Emergency evasive action
    if distance_km < 1.0:
        maneuvers.append({
            "type": "emergency_maneuver",
            "satellite": sat1.get('satname', 'Unknown'),
            "recommendation": "Execute emergency evasive maneuver immediately",
            "delta_v_estimate": "0.5-1.0 km/s",
            "urgency": "immediate"
        })
        priority = "critical"
    
    return {
        "maneuvers": maneuvers,
        "priority": priority,
        "recommended_action": maneuvers[0] if maneuvers else None
    }

# Store previous positions for velocity calculation
_prev_positions: Dict[int, Dict] = {}

def find_close_pairs(sat_list, threshold_km=5.0, prev_positions=None):
    """
    Enhanced collision detection with severity assessment.
    sat_list: list of dicts with keys: satid, satname, satlat, satlng, satalt (km), category, last_update
    prev_positions: optional dict of previous positions for velocity calculation
    returns list of collision alerts with detailed information
    """
    global _prev_positions
    if prev_positions is None:
        prev_positions = _prev_positions
    if not isinstance(prev_positions, dict):
        prev_positions = {}
    
    pairs = []
    n = len(sat_list)
    current_time = time.time()
    
    for i in range(n):
        a = sat_list[i]
        if a.get('satlat') is None or a.get('satlng') is None:
            continue
        for j in range(i + 1, n):
            b = sat_list[j]
            if b.get('satlat') is None or b.get('satlng') is None:
                continue
            
            d = euclidean_km_from_latlonalt(
                a['satlat'], a['satlng'], float(a.get('satalt', 0.0)),
                b['satlat'], b['satlng'], float(b.get('satalt', 0.0))
            )
            
            if d <= threshold_km:
                # Calculate enhanced collision metrics
                rel_vel = calculate_relative_velocity(a, b, prev_positions)
                ttc = estimate_time_to_collision(a, b, d, rel_vel)
                collision_prob = calculate_collision_probability(d, rel_vel, a, b)
                severity = get_severity_level(d, ttc, collision_prob)
                avoidance = suggest_avoidance_maneuver(a, b, d)
                
                pairs.append({
                    "sat_a": a,
                    "sat_b": b,
                    "distance_km": d,
                    "relative_velocity_km_s": rel_vel,
                    "time_to_collision_seconds": ttc,
                    "collision_probability": collision_prob,
                    "severity": severity,
                    "avoidance": avoidance,
                    "timestamp": current_time
                })
    
    # Update previous positions for next calculation
    _prev_positions = {sat.get('satid'): sat.copy() for sat in sat_list if sat.get('satid')}
    
    return pairs