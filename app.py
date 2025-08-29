import os
from datetime import datetime
from typing import Optional, Any
import psycopg
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from ingest import fetch_usgs, upsert_events
from fastapi import Depends, Header, HTTPException
API_KEY = os.getenv("API_KEY")

def require_api_key(x_api_key: str = Header(None)):
    if not API_KEY:  # em dev, se não puseres API_KEY, não bloqueia
        return
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")

#load variables (.env)
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

#Create App

app = FastAPI(title="Earthquake Pipeline API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials = True,
    allow_methods=["*"], allow_headers = ["*"],
)


#JSON friendly
def fetch_rows(sql: str, params: list[Any] | tuple[Any,...] = ()):
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            cols = [c[0] for c in cur.description]
            out = []
            for row in cur.fetchall():
                out.append({cols[i]: row[i] for i in range(len(cols))})
            return out
        
#Verify if DB response
@app.get("/health")
def health():
    try:
        fetch_rows("SELECT 1;")
        return {"ok": True}
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code = 500)


@app.get("/recent", dependencies=[Depends(require_api_key)])
def recent(
    hours: int = Query(24, ge=1, le=168, description="Quantas horas para trás"),
    min_mag: Optional[float] = Query(None, ge=0),
    limit: int = Query(200, ge=1, le=1000),
):
    """
    Last N hours. Returns magnitude, location, time, depth
    """

    where = ["time_utc >= now() - (%s || ' hours')::interval"]
    params: list[Any] = [hours]

    if min_mag is not None:
        where.append("mag >= %s")
        params.append(min_mag)

    sql = f"""
        SELECT
            usgs_id,
            mag       AS magnitude,
            place     AS location,
            time_utc  AS time,
            depth_km  AS depth,
            latitude,
            longitude
        FROM quakes
        WHERE {' AND '.join(where)}
        ORDER BY time_utc DESC
        LIMIT %s
    """

    params.append(limit)

    return fetch_rows(sql, params)



@app.get("/earthquakes", dependencies=[Depends(require_api_key)])
def earthquakes(
    min_mag: Optional[float] = Query(None, ge=0),
    max_mag: Optional[float] = Query(None, ge=0),
    start_time: Optional[datetime] = Query(None, description="ex: 2025-08-28T00:00:00Z"),
    end_time: Optional[datetime]   = Query(None, description="ex: 2025-08-28T23:59:59Z"),
    bbox: Optional[str] = Query(None, description="minLon,minLat,maxLon,maxLat"),
    limit: int = Query(200, ge=1, le=1000),
):
    where = []
    params: list[Any] = []

    if min_mag is not None:
        where.append("mag >= %s"); params.append(min_mag)
    if max_mag is not None:
        where.append("mag <= %s"); params.append(max_mag)
    if start_time is not None:
        where.append("time_utc >= %s"); params.append(start_time)
    if end_time is not None:
        where.append("time_utc <= %s"); params.append(end_time)

    if bbox:
        try:
            minLon, minLat, maxLon, maxLat = [float(x) for x in bbox.split(",")]
    
            where.append("geom && ST_MakeEnvelope(%s,%s,%s,%s,4326)")
            params.extend([minLon, minLat, maxLon, maxLat])
        except Exception:
            return JSONResponse({"error": "bbox inválido. Use minLon,minLat,maxLon,maxLat"}, status_code=400)

    sql = """
        SELECT
            usgs_id,
            mag       AS magnitude,
            place     AS location,
            time_utc  AS time,
            depth_km  AS depth,
            latitude,
            longitude
        FROM quakes
    """
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY time_utc DESC LIMIT %s"
    params.append(limit)

    return fetch_rows(sql, params)


@app.post("/ingest")
def trigger_ingest():
    data = fetch_usgs()
    fetched, upserted = upsert_events(data)
    return {"status": "ok", "fetched": fetched, "upserted": upserted}

#Map Visualization
@app.get("/geojson", dependencies=[Depends(require_api_key)])
def geojson(limit: int = 1000):
    rows = fetch_rows("""
        SELECT usgs_id, mag, place, time_utc, depth_km, latitude, longitude
        FROM quakes
        ORDER BY time_utc DESC
        LIMIT %s
    """, [limit])

    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "usgs_id": r["usgs_id"],
                    "magnitude": r["mag"],
                    "place": r["place"],
                    "time": r["time_utc"].isoformat() if r["time_utc"] else None,
                    "depth_km": r["depth_km"],
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [r["longitude"], r["latitude"]],
                },
            } for r in rows
        ],
    }


