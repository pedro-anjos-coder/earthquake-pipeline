# 🌍 Earthquake Data Pipeline

A simplified real-time data pipeline for monitoring global earthquakes.  
It ingests earthquake data from the [USGS Earthquake API](https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php), stores it in PostgreSQL, and exposes an API for querying recent earthquakes.  
Optionally, data can also be visualized on a map using Leaflet, and spatial queries are optimized with **PostGIS**.

---

## 📦 Features
- ✅ Ingest earthquake data from USGS (JSON feed).
- ✅ Transform into structured format: magnitude, location, time, depth, latitude, longitude.
- ✅ Store in PostgreSQL with audit trail:
    - `quakes` → current state of earthquakes.
    - `quakes_history` → change log / versioning.
    - `ingest_runs` → ingestion process logs.
- ✅ FastAPI endpoints:
    - `/health` → check DB connectivity.
    - `/recent` → query recent earthquakes by hours.
    - `/earthquakes` → filter by magnitude, time range, bounding box.
    - `/geojson` → earthquakes as GeoJSON (for map visualization).
    - `/ingest` → manually trigger ingestion.
- ✅ Optional:  
    - Interactive map (Leaflet) showing recent quakes.  
    - **PostGIS** column `geom` with spatial index (GIST).  
    - Basic API key authentication (`x-api-key` header).

---

## ⚙️ Setup

### 1. Requirements
    - Python 3.11+  
    - PostgreSQL 17 (with [pgAdmin4](https://www.pgadmin.org/))  
    - (Optional) [PostGIS extension](https://postgis.net/)

### 2. Database
Create a new database (example: `quake`) and apply the schema:

```bash
psql -d quake -f schema.sql

```

### 3.Environment 

-Create and activate a Python virtual environment:

    python -m venv .venv
    # On Windows PowerShell:
    .\.venv\Scripts\Activate.ps1

-Install dependencies:

    pip install -r requirements.txt

### 4. Configuration

Copy `.env.example` to `.env` and adjust:

    DATABASE_URL=postgresql://quake:quake@localhost:5432/quake
    USGS_FEED=https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson
    API_KEY=changeme


## 🚀 Usage

### Ingest data

Run the ingestion manually:

    python ingest.py

Or trigger via API:

    POST /ingest

### Start API 

    uvicorn app:app --reload

Visit http://localhost:8000/docs for Swagger UI.


## Example Endpoints

### Recent quakes in last 24h:

    GET /recent?hours=24&limit=100


### Stronger than magnitude 4:

    GET /earthquakes?min_mag=4&limit=10

### Bounding box query (Portugal):

    GET /earthquakes?bbox=-10,36,-5,43&min_mag=2.5&limit=50

### GeoJSON for visualization:

    GET /geojson?limit=500

### With API key:

    curl -H "x-api-key: changeme" "http://localhost:8000/recent?hours=6"


## 🗺️ Visualization

### Start a simple web server:

    py -m http.server 8080


### Open in browser:

    http://localhost:8080/viz/map.html


## 🗄️ PostGIS (optional)

### Enable spatial features:

```bash

    CREATE EXTENSION IF NOT EXISTS postgis;

    ALTER TABLE quakes
    ADD COLUMN geom geometry(Point,4326)
    GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude),4326)) STORED;

    CREATE INDEX quakes_gix ON quakes USING GIST (geom);

```

### Now bounding box queries use:

    geom && ST_MakeEnvelope(minLon, minLat, maxLon, maxLat, 4326)

## 🔐 API Key Authentication (optional)

### If API_KEY is set in .env, endpoints require a header:

    x-api-key: <your-key>


### Example:

    curl -H "x-api-key: changeme" "http://localhost:8000/recent?hours=12"

## 📊 Performance Notes

- Indexes on time_utc, mag, and spatial geom (GIST).

- quakes_history ensures audit trail without slowing queries.

- API limits with limit/offset to avoid heavy queries.

- (Future work) add caching, partitioning, or async ingestion.

## ⚠️ Assumptions & Limitations

- Only USGS feed is ingested (global but not complete).

- No Docker setup (runs locally with PostgreSQL).

- Ingestion is manual (could be scheduled with cron/Task Scheduler).

- No advanced auth/encryption beyond simple API key.

## 📂 Project Structure

earthquake-pipeline/
│
├── app.py            # FastAPI application (API endpoints)
├── ingest.py         # Script to fetch & ingest USGS data
├── schema.sql        # Database schema
├── requirements.txt  # Python dependencies
├── .env              # Environment variables (local only, not committed)
├── viz/              # Visualization files (map, HTML, etc.)
│   └── map.html
└── README.md         # Project documentation

## 🙌 Credits 

- Case study solution developed for Beyond Gravity Downstream.
- Data source: USGS Earthquake Hazards Program