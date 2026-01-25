from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from skyfield.api import load, EarthSatellite
import requests
import os
from contextlib import asynccontextmanager

# TLEデータのキャッシュ
TLE_DATA = {}

STATIONS_URL = "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=tle"

def load_tles():
    print("Trying to fetch ALL active TLE data from CelesTrak...")
    ts = load.timescale()

    try:
        headers = { "User-Agent": "Mozilla/5.0" }
        # データ量が多いのでタイムアウトを少し長めに設定 (10秒)
        response = requests.get(STATIONS_URL, headers=headers, timeout=10)
        response.raise_for_status()
        
        lines = response.text.strip().splitlines()
        i = 0
        count = 0
        
        # 取得した全データを解析してメモリに格納
        while i < len(lines):
            if i + 2 >= len(lines): break
            name = lines[i].strip()
            line1 = lines[i+1].strip()
            line2 = lines[i+2].strip()
            
            try:
                # Skyfieldで計算用オブジェクトを作成
                satellite = EarthSatellite(line1, line2, name, ts)
                TLE_DATA[name.upper()] = satellite
                count += 1
            except Exception as e:
                # 特定の衛星で計算エラーが出ても無視して次へ
                pass
                
            i += 3
            
        print(f"Network Load Success: {count} satellites loaded.")

    except Exception as e:
        print(f"!! Network Error !! Failed to load TLE data: {e}")
        print("Please check your internet connection and restart.")

# 起動時にデータを読み込む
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
    # データ量が多いのでリスト表示はせず、エラーのみ返す
    print(f"DEBUG: '{sat_name}' not found in loaded data.")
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
    
    duration_minutes = 1440 
    
    times = ts.utc(start_time.year, start_time.month, start_time.day, start_time.hour, 
                   range(start_time.minute, start_time.minute + duration_minutes, 5))
    
    geocentrics = satellite.at(times)
    subpoints = geocentrics.subpoint()
    
    lats = subpoints.latitude.degrees
    lons = subpoints.longitude.degrees
    
    for lat, lon in zip(lats, lons):
        coordinates.append([lat, lon])

    return {"orbit": coordinates}