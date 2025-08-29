-- Core tables
CREATE TABLE IF NOT EXISTS quakes (
  usgs_id TEXT PRIMARY KEY,
  mag DOUBLE PRECISION,
  place TEXT,
  time_utc TIMESTAMPTZ,
  latitude DOUBLE PRECISION,
  longitude DOUBLE PRECISION,
  depth_km DOUBLE PRECISION,
  updated_at_source TIMESTAMPTZ,
  first_seen_at TIMESTAMPTZ DEFAULT now(),
  last_seen_at  TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_quakes_time ON quakes(time_utc DESC);
CREATE INDEX IF NOT EXISTS idx_quakes_mag  ON quakes(mag);
CREATE INDEX IF NOT EXISTS idx_quakes_latlon ON quakes(latitude, longitude);

-- History for audit trail
CREATE TABLE IF NOT EXISTS quakes_history (
  hist_id BIGSERIAL PRIMARY KEY,
  usgs_id TEXT NOT NULL REFERENCES quakes(usgs_id) ON DELETE CASCADE,
  valid_from TIMESTAMPTZ DEFAULT now(),
  valid_to   TIMESTAMPTZ,
  mag DOUBLE PRECISION,
  place TEXT,
  time_utc TIMESTAMPTZ,
  latitude DOUBLE PRECISION,
  longitude DOUBLE PRECISION,
  depth_km DOUBLE PRECISION,
  updated_at_source TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS quakes_hist_idx ON quakes_history(usgs_id, valid_from DESC);

-- Ingestion runs log
CREATE TABLE IF NOT EXISTS ingest_runs (
  id BIGSERIAL PRIMARY KEY,
  source TEXT DEFAULT 'USGS',
  started_at TIMESTAMPTZ DEFAULT now(),
  finished_at TIMESTAMPTZ,
  status TEXT,                 
  items_fetched INT,
  items_upserted INT,
  error TEXT
);

-- Optional: PostGIS
CREATE EXTENSION IF NOT EXISTS postgis;
ALTER TABLE quakes DROP COLUMN IF EXISTS geom;
ALTER TABLE quakes
  ADD COLUMN geom geometry(Point,4326)
  GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude),4326)) STORED;
CREATE INDEX IF NOT EXISTS quakes_gix ON quakes USING GIST (geom);
