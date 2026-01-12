from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from skyfield.api import load, EarthSatellite
import requests
import os
from contextlib import asynccontextmanager

# TLEデータのキャッシュ
TLE_DATA = {}

# 【重要】通信エラー時のための非常用データ (ISS)
FALLBACK_TLE_ISS = [
    "ISS (ZARYA)",
    "1 25544U 98067A   23343.50488647  .00013959  00000+0  25332-3 0  9990",
    "2 25544  51.6416 325.2931 0005527 186.9942 278.4735 15.49575979428512"
]

STATIONS_URL = "https://celestrak.org/NORAD/elements/gp.php?GROUP=stations&FORMAT=tle"

def load_tles():
    print("Trying to fetch TLE data...")
    ts = load.timescale()

    try:
        # ブラウザのふりをするヘッダー
        headers = { "User-Agent": "Mozilla/5.0" }
        response = requests.get(STATIONS_URL, headers=headers, timeout=5)
        response.raise_for_status()
        
        lines = response.text.strip().splitlines()
        i = 0
        while i < len(lines):
            if i + 2 >= len(lines): break
            name = lines[i].strip()
            # Skyfieldで計算用オブジェクトを作成
            satellite = EarthSatellite(lines[i+1], lines[i+2], name, ts)
            TLE_DATA[name.upper()] = satellite
            i += 3
        # 最新版のメッセージはこれです
        print(f"Network Load Success: {len(TLE_DATA)} satellites.")

    except Exception as e:
        # 通信失敗時（ブロック中など）はバックアップデータを使用
        print(f"!! Network Blocked ({e}). Using FALLBACK TLE. !!")
        
        name = FALLBACK_TLE_ISS[0]
        line1 = FALLBACK_TLE_ISS[1]
        line2 = FALLBACK_TLE_ISS[2]
        
        satellite = EarthSatellite(line1, line2, name, ts)
        TLE_DATA[name.upper()] = satellite
        print(f"Force Loaded: {name}")

# 新しい起動管理の仕組み (Lifespan)
@asynccontextmanager
async def lifespan(app: FastAPI):
    load_tles()
    yield

app = FastAPI(lifespan=lifespan)

# 静的ファイルの配信設定
current_dir = os.path.dirname(os.path.abspath(__file__))
static_dir = os.path.join(current_dir, "static")
app.mount("/static", StaticFiles(directory=static_dir, html=True), name="static")

def get_satellite(sat_name: str):
    sat_name = sat_name.upper()
    
    if sat_name in TLE_DATA:
        return TLE_DATA[sat_name]
        
    # 部分一致検索
    for key in TLE_DATA:
        if sat_name in key:
            return TLE_DATA[key]
            
    # 見つからない場合
    print(f"DEBUG: '{sat_name}' not found. Loaded: {list(TLE_DATA.keys())}")
    raise HTTPException(status_code=404, detail="Satellite not found")

@app.get("/api/position/{sat_name}")
def get_position(sat_name: str):
    satellite = get_satellite(sat_name)
    ts = load.timescale()
    t = ts.now()
    geocentric = satellite.at(t)
    subpoint = geocentric.subpoint()

    return {
        "name": satellite.name,
        "latitude": subpoint.latitude.degrees,
        "longitude": subpoint.longitude.degrees,
        "altitude_km": subpoint.elevation.km,
        "timestamp": t.utc_iso()
    }

@app.get("/api/orbit/{sat_name}")
def get_orbit(sat_name: str):
    satellite = get_satellite(sat_name)
    ts = load.timescale()
    
    now = ts.now()
    start_time = now.utc_datetime()
    
    coordinates = []
    # 92分(約1周分)の軌道を計算
    duration_minutes = 92
    
    times = ts.utc(start_time.year, start_time.month, start_time.day, start_time.hour, 
                   range(start_time.minute, start_time.minute + duration_minutes, 2))
    
    geocentrics = satellite.at(times)
    subpoints = geocentrics.subpoint()
    
    lats = subpoints.latitude.degrees
    lons = subpoints.longitude.degrees
    
    for lat, lon in zip(lats, lons):
        coordinates.append([lat, lon])

    return {"orbit": coordinates}