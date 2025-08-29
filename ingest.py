import os
from datetime import datetime, timezone
import httpx
import psycopg
from dotenv import load_dotenv


load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")
USGS_FEED = os.getenv(
    "USGS_FEED",
    "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson",
)

def ms_to_dt(ms):
    return datetime.fromtimestamp(ms/1000, tz=timezone.utc) if ms is not None else None

def fetch_usgs():
    with httpx.Client(timeout=30) as client:
        r = client.get(USGS_FEED)
        r.raise_for_status()
        return r.json()

def upsert_events(data: dict) -> tuple[int, int]:
    features = data.get("features", [])
    fetched = len(features)
    upserted = 0

    with psycopg.connect(DATABASE_URL, autocommit=False) as conn:
        with conn.cursor() as cur:
            # start execution
            cur.execute(
                "INSERT INTO ingest_runs (status, items_fetched) VALUES (%s,%s) RETURNING id",
                ("started", fetched),
            )
            run_id = cur.fetchone()[0]
            try:
                for f in features:
                    usgs_id = f.get("id")
                    props = f.get("properties", {}) or {}
                    geom  = f.get("geometry", {}) or {}
                    lon, lat, depth_km = (geom.get("coordinates") or [None,None,None])[:3]

                    mag   = props.get("mag")
                    place = props.get("place")
                    time_utc = ms_to_dt(props.get("time"))
                    updated  = ms_to_dt(props.get("updated"))

                    # exist?
                    cur.execute("SELECT updated_at_source FROM quakes WHERE usgs_id=%s", (usgs_id,))
                    row = cur.fetchone()

                    if row is None:
                        # new
                        cur.execute("""
                            INSERT INTO quakes (usgs_id, mag, place, time_utc, latitude, longitude, depth_km, updated_at_source)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                        """, (usgs_id, mag, place, time_utc, lat, lon, depth_km, updated))
                        cur.execute("""
                            INSERT INTO quakes_history (usgs_id, mag, place, time_utc, latitude, longitude, depth_km, updated_at_source)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                        """, (usgs_id, mag, place, time_utc, lat, lon, depth_km, updated))
                        upserted += 1
                    else:
                        prev_updated = row[0]
                        if prev_updated != updated:
                            # close old version
                            cur.execute("""
                                UPDATE quakes_history SET valid_to = now()
                                WHERE usgs_id=%s AND valid_to IS NULL
                            """, (usgs_id,))
                            # new version
                            cur.execute("""
                                INSERT INTO quakes_history (usgs_id, mag, place, time_utc, latitude, longitude, depth_km, updated_at_source)
                                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                            """, (usgs_id, mag, place, time_utc, lat, lon, depth_km, updated))
                            # update current status
                            cur.execute("""
                                UPDATE quakes
                                SET mag=%s, place=%s, time_utc=%s, latitude=%s, longitude=%s,
                                    depth_km=%s, updated_at_source=%s, last_seen_at=now()
                                WHERE usgs_id=%s
                            """, (mag, place, time_utc, lat, lon, depth_km, updated, usgs_id))
                            upserted += 1
                        else:
                            # equal → change last_seen
                            cur.execute("UPDATE quakes SET last_seen_at=now() WHERE usgs_id=%s", (usgs_id,))

                # end of execution
                cur.execute("""
                    UPDATE ingest_runs
                    SET finished_at=now(), status=%s, items_upserted=%s
                    WHERE id=%s
                """, ("success", upserted, run_id))
                conn.commit()
            except Exception as e:
                conn.rollback()
                cur.execute("""
                    UPDATE ingest_runs
                    SET finished_at=now(), status=%s, error=%s
                    WHERE id=%s
                """, ("error", str(e), run_id))
                conn.commit()
                raise
    return fetched, upserted

if __name__ == "__main__":
    payload = fetch_usgs()
    fetched, upserted = upsert_events(payload)
    print(f"Fetched: {fetched} | Upserted: {upserted}")
