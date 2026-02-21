# main.py — FastAPI backend for Satellite Traffic Dashboard

import asyncio
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Set, Tuple, List

import aiohttp
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from n2yo_client import above, positions, tle
from conj import find_close_pairs

# ---------- API key (env var preferred; hardcoded fallback) ----------
HARDCODED_KEY = "NJ9UH2-T5984Q-U9FMPB-5K2Q"  # <- replace with a valid key when you have it
N2YO_API_KEY = (os.getenv("N2YO_API_KEY") or HARDCODED_KEY).strip()

# ---------- Config ----------
API_POLL_INTERVAL = 5
ABOVE_POLL_INTERVAL = 60  # Increased from 30 to reduce API load during init
POSITIONS_SECONDS = 60
LEO_MAX_ALT = 2000.0
GEO_CATEGORY = 10
PROXIMITY_THRESHOLD_KM = 5.0

# /above radius in KM (for N2YO)
ABOVE_SEARCH_RADIUS_KM = 3000
# Reduced to just 1 seed location for fast startup (will expand after init)
ABOVE_SEEDS: List[Tuple[float, float]] = [
    (0.0, 0.0),  # Equator, Prime Meridian (covers most major satellites quickly)
]

# DEMO mode: simulate satellites without any API
DEMO_MODE = os.getenv("DEMO_MODE", "1") == "1"  # Default to demo mode for faster startup

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR.parent / "frontend"

app = FastAPI(title="Sat Traffic Backend")
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

tracked: Dict[int, dict] = {}
clients: Set[WebSocket] = set()
_last_n2yo_error: str | None = None

# ----------------------------
# Routes
# ----------------------------
@app.get("/")
async def index():
    return FileResponse(str(FRONTEND_DIR / "index.html"))

@app.get("/health")
async def health():
    return {
        "ok": True,
        "tracked": len(tracked),
        "clients": len(clients),
        "has_api_key": bool(N2YO_API_KEY),
        "demo_mode": DEMO_MODE,
        "n2yo_error": _last_n2yo_error,
    }

@app.get("/debug/n2yo")
async def debug_n2yo(lat: float = 0.0, lng: float = 0.0, radius_km: int = ABOVE_SEARCH_RADIUS_KM):
    if DEMO_MODE:
        return {"error": "DEMO_MODE enabled — N2YO disabled"}
    if not N2YO_API_KEY:
        return {"error": "N2YO_API_KEY not set"}
    try:
        async with aiohttp.ClientSession() as s:
            geo = await above(s, N2YO_API_KEY, lat, lng, 0, radius_km, category=GEO_CATEGORY)
            allr = await above(s, N2YO_API_KEY, lat, lng, 0, radius_km, category=0)
        def shape(resp):
            if isinstance(resp, dict):
                return {
                    "error": resp.get("error"),
                    "info": resp.get("info"),
                    "above_count": len(resp.get("above", [])) if "above" in resp else None,
                    "sample": resp.get("above", [])[:3] if "above" in resp else None,
                }
            return {"raw_type": str(type(resp))}
        return JSONResponse({"lat": lat, "lng": lng, "radius_km": radius_km, "geo": shape(geo), "all": shape(allr)})
    except Exception as e:
        return {"error": str(e)}

@app.get("/debug/tle")
async def debug_tle(satid: int = 25544):
    if DEMO_MODE:
        return {"error": "DEMO_MODE enabled — N2YO disabled"}
    if not N2YO_API_KEY:
        return {"error": "N2YO_API_KEY not set"}
    try:
        async with aiohttp.ClientSession() as s:
            t = await tle(s, N2YO_API_KEY, satid)
        return JSONResponse(t)
    except Exception as e:
        return {"error": str(e)}

@app.get("/debug/positions")
async def debug_positions(satid: int = 25544, seconds: int = 60):
    if DEMO_MODE:
        return {"error": "DEMO_MODE enabled — N2YO disabled"}
    if not N2YO_API_KEY:
        return {"error": "N2YO_API_KEY not set"}
    try:
        async with aiohttp.ClientSession() as s:
            p = await positions(s, N2YO_API_KEY, satid, 0.0, 0.0, 0, seconds)
        return JSONResponse({
            "error": p.get("error"),
            "info": p.get("info"),
            "positions_count": len(p.get("positions", [])) if isinstance(p, dict) else None,
            "sample": p.get("positions", [])[:2] if isinstance(p, dict) else None
        })
    except Exception as e:
        return {"error": str(e)}

@app.websocket("/ws/stream")
async def stream(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    print("WS client connected")
    try:
        while True:
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        print("WS client disconnected")
        clients.discard(ws)

# ----------------------------
# N2YO-backed background tasks
# ----------------------------
async def broadcast_snapshot():
    prev_positions = {}
    while True:
        try:
            sats = list(tracked.values())
            # Enhanced collision detection with avoidance system
            collision_alerts = find_close_pairs(sats, PROXIMITY_THRESHOLD_KM, prev_positions)
            
            # Format alerts for frontend
            alert_pairs = []
            for alert in collision_alerts:
                alert_pairs.append({
                    "a": alert["sat_a"].get("satname", "Unknown"),
                    "b": alert["sat_b"].get("satname", "Unknown"),
                    "a_id": alert["sat_a"].get("satid"),
                    "b_id": alert["sat_b"].get("satid"),
                    "dist_km": float(alert["distance_km"]),
                    "relative_velocity_km_s": alert["relative_velocity_km_s"],
                    "time_to_collision_seconds": alert["time_to_collision_seconds"],
                    "collision_probability": float(alert["collision_probability"]),
                    "severity": alert["severity"],
                    "avoidance": alert["avoidance"]
                })
            
            # Count by severity
            severity_counts = {
                "imminent": sum(1 for a in collision_alerts if a["severity"] == "imminent"),
                "critical": sum(1 for a in collision_alerts if a["severity"] == "critical"),
                "warning": sum(1 for a in collision_alerts if a["severity"] == "warning"),
                "caution": sum(1 for a in collision_alerts if a["severity"] == "caution"),
            }
            
            payload = {
                "ts": datetime.utcnow().isoformat() + "Z",
                "sats": sats,
                "counts": {
                    "total": len(sats),
                    "leo": sum(1 for s in sats if s.get("category") == "LEO"),
                    "geo": sum(1 for s in sats if s.get("category") == "GEO"),
                    "alerts": len(alert_pairs),
                    "severity": severity_counts,
                },
                "alerts": alert_pairs,
            }
            
            # Store current positions for next velocity calculation
            prev_positions = {sat.get('satid'): sat.copy() for sat in sats if sat.get('satid')}
            
            dead = []
            for ws in set(clients):
                try:
                    await ws.send_json({"type": "snapshot", "data": payload})
                except Exception:
                    dead.append(ws)
            for d in dead:
                clients.discard(d)
        except Exception as e:
            print("broadcast error:", e)
            import traceback
            traceback.print_exc()
        await asyncio.sleep(1.0)

async def tracker_loop(api_key: str):
    async with aiohttp.ClientSession() as session:
        while True:
            try:
                global _last_n2yo_error
                _last_n2yo_error = None
                now = time.time()
                for lat, lng in ABOVE_SEEDS:
                    # GEO
                    geo_resp = await above(session, api_key, lat, lng, 0, ABOVE_SEARCH_RADIUS_KM, category=GEO_CATEGORY)
                    if isinstance(geo_resp, dict) and geo_resp.get("error"):
                        _last_n2yo_error = geo_resp.get("error")
                    for item in geo_resp.get("above", []) if isinstance(geo_resp, dict) else []:
                        satid = int(item["satid"])
                        tracked.setdefault(satid, {})
                        tracked[satid].update({
                            "satid": satid,
                            "satname": item.get("satname"),
                            "satlat": float(item.get("satlat")) if item.get("satlat") is not None else None,
                            "satlng": float(item.get("satlng")) if item.get("satlng") is not None else None,
                            "satalt": float(item.get("satalt", 0.0)),
                            "category": "GEO",
                            "last_update": now,
                        })
                    await asyncio.sleep(0.2)

                    # ALL 12 LEO
                    all_resp = await above(session, api_key, lat, lng, 0, ABOVE_SEARCH_RADIUS_KM, category=0)
                    if isinstance(all_resp, dict) and all_resp.get("error"):
                        _last_n2yo_error = all_resp.get("error")
                    for item in all_resp.get("above", []) if isinstance(all_resp, dict) else []:
                        alt = float(item.get("satalt", 0.0))
                        if alt < LEO_MAX_ALT:
                            satid = int(item["satid"])
                            tracked.setdefault(satid, {})
                            tracked[satid].update({
                                "satid": satid,
                                "satname": item.get("satname"),
                                "satlat": float(item.get("satlat")) if item.get("satlat") is not None else None,
                                "satlng": float(item.get("satlng")) if item.get("satlng") is not None else None,
                                "satalt": alt,
                                "category": "LEO",
                                "last_update": now,
                            })
                    await asyncio.sleep(0.2)

                print(f"tracker_loop: tracked={len(tracked)}; n2yo_error={_last_n2yo_error}")
            except Exception as e:
                print("Error refreshing above lists:", e)
            await asyncio.sleep(ABOVE_POLL_INTERVAL)

async def positions_loop(api_key: str):
    async with aiohttp.ClientSession() as session:
        print(f"positions_loop: Starting with API key: {api_key[:10]}...")
        consecutive_errors = 0
        max_consecutive_errors = 5
        
        while True:
            try:
                sats = list(tracked.keys())
                if not sats:
                    print("positions_loop: No satellites tracked yet, waiting...")
                    await asyncio.sleep(API_POLL_INTERVAL)
                    continue
                
                # Reduce max fetch to avoid rate limits - prioritize recently added satellites
                max_fetch = min(50, len(sats))  # Reduced from 200 to 50
                now = time.time()
                updated_count = 0
                error_count = 0
                
                # Sort by last_update to prioritize satellites that need updates
                sats_to_update = sorted(sats, key=lambda sid: tracked.get(sid, {}).get("last_update", 0))[:max_fetch]
                
                for satid in sats_to_update:
                    # Skip if we're hitting rate limits
                    if consecutive_errors >= max_consecutive_errors:
                        print(f"positions_loop: Too many errors, stopping updates this cycle")
                        break
                    
                    try:
                        resp = await positions(session, api_key, satid, 0.0, 0.0, 0, POSITIONS_SECONDS)
                        if isinstance(resp, dict):
                            if resp.get("error"):
                                global _last_n2yo_error
                                _last_n2yo_error = resp.get("error")
                                error_msg = str(_last_n2yo_error).lower()
                                if "exceeded" in error_msg or "rate" in error_msg or "limit" in error_msg:
                                    consecutive_errors += 1
                                    print(f"Rate limit in positions_loop, stopping updates")
                                    break
                                error_count += 1
                            else:
                                consecutive_errors = 0  # Reset on success
                                pos_arr = resp.get("positions", [])
                                if pos_arr:
                                    latest = pos_arr[0]
                                    tracked[satid].update({
                                        "satlat": float(latest.get("satlatitude")) if latest.get("satlatitude") is not None else None,
                                        "satlng": float(latest.get("satlongitude")) if latest.get("satlongitude") is not None else None,
                                        "satalt": float(latest.get("sataltitude", 0.0)),
                                        "last_update": now,
                                    })
                                    updated_count += 1
                        await asyncio.sleep(0.2)  # Increased delay to respect rate limits
                    except Exception as e:
                        consecutive_errors += 1
                        if consecutive_errors < 3:  # Only log first few errors
                            print(f"positions error for {satid}: {e}")
                        error_count += 1
                        if consecutive_errors >= max_consecutive_errors:
                            break
                
                if updated_count > 0:
                    print(f"positions_loop: Updated {updated_count}/{len(sats_to_update)} satellites, errors: {error_count}")
            except Exception as e:
                consecutive_errors += 1
                print(f"positions loop error: {e}")
                import traceback
                traceback.print_exc()
            
            # Adaptive sleep - longer if errors
            sleep_time = API_POLL_INTERVAL * (2 if consecutive_errors > 0 else 1)
            await asyncio.sleep(sleep_time)

# ----------------------------
# DEMO simulator (no external APIs)
# ----------------------------
def _ensure_demo_catalog():
    if tracked:
        return
    now = time.time()
    # 12 GEO evenly spaced
    for i in range(12):
        satid = 900000 + i
        tracked[satid] = {
            "satid": satid,
            "satname": f"GEO-{i+1:02d}",
            "satlat": 0.0,
            "satlng": i * 30.0,    # degrees
            "satalt": 35786.0,     # km
            "category": "GEO",
            "last_update": now,
        }
    # 30 LEO with different inclinations
    for i in range(30):
        satid = 910000 + i
        tracked[satid] = {
            "satid": satid,
            "satname": f"LEO-{i+1:02d}",
            "satlat": (i % 6) * 10 - 25,   # -25..25 deg
            "satlng": (i * 12) % 360,
            "satalt": 550.0,
            "category": "LEO",
            "last_update": now,
        }

async def demo_loop():
    _ensure_demo_catalog()
    omega_geo = 360.0 / (24 * 3600)         # deg per second
    omega_leo = 360.0 / (95 * 60)           # ~95 min orbit
    demo_sat_ids = set(range(900000, 900012)) | set(range(910000, 910030))  # Demo satellite IDs
    
    while True:
        now = time.time()
        # Check if real API satellites have started arriving
        real_sats_count = sum(1 for sid in tracked.keys() if sid not in demo_sat_ids)
        
        # Only update demo satellites if no real satellites yet, or continue updating demo alongside real
        # For now, we'll keep updating demo satellites but they'll be gradually replaced by real ones
        for sid, s in list(tracked.items()):
            if sid in demo_sat_ids:  # Only update demo satellites
                if s["category"] == "GEO":
                    s["satlng"] = (s["satlng"] + omega_geo) % 360.0
                    s["satlat"] = 0.0
                else:
                    # simple circular-ish motion
                    t = now % (95 * 60)
                    s["satlng"] = (s["satlng"] + omega_leo) % 360.0
                    # small latitude oscillation
                    s["satlat"] = 30.0 * __import__("math").sin(2 * __import__("math").pi * t / (95 * 60))
                s["last_update"] = now
        
        # Optionally: remove demo satellites once real ones start coming in
        # if real_sats_count > 10:
        #     for sid in list(demo_sat_ids):
        #         if sid in tracked:
        #             del tracked[sid]
        #     print(f"Removed demo satellites, now using {real_sats_count} real satellites")
        #     break  # Exit demo loop once real data is loaded
        
        await asyncio.sleep(1.0)

# ----------------------------
# Lifecycle
# ----------------------------
@app.on_event("startup")
async def startup_event():
    print("=" * 60)
    print("STARTUP: Initializing Satellite Traffic Dashboard")
    print("=" * 60)
    
    if not FRONTEND_DIR.exists():
        print(f"WARNING: frontend directory not found at: {FRONTEND_DIR}")

    asyncio.create_task(broadcast_snapshot())
    print("STARTUP: Broadcast snapshot task started")

    # Always start with demo mode for immediate connection
    print("STARTUP: Starting with DEMO MODE (simulated satellites for fast startup).")
    _ensure_demo_catalog()
    print(f"STARTUP: Demo catalog initialized with {len(tracked)} satellites")
    asyncio.create_task(demo_loop())
    print("STARTUP: Demo loop task started")

    # Then load real satellites from API if available
    if N2YO_API_KEY:
        print(f"STARTUP: N2YO API key found: {N2YO_API_KEY[:10]}...")
        print("STARTUP: Loading real satellites from N2YO API in background...")
        asyncio.create_task(tracker_loop(N2YO_API_KEY))
        asyncio.create_task(positions_loop(N2YO_API_KEY))
        print("STARTUP: API tracker and positions loops started")
    else:
        print("WARNING: N2YO_API_KEY missing. Running in demo mode only.")
    
    print("=" * 60)
    print("STARTUP: Initialization complete")
    print("=" * 60)

# ----------------------------
# Entrypoint
# ----------------------------
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)