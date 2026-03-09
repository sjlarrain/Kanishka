"""Observations API: list, Excel export, historic backfill."""
import io
import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
import openpyxl

from app.db import (
    get_token,
    get_observed_station_ids,
    get_all_observations,
    insert_observations_batch,
)
from app.tempest import get_stations, get_device_observations

router = APIRouter()

# Device observation layouts: index -> column name (for unpacking raw obs arrays)
OBS_ST_HEADERS = [
    "epoch", "wind_lull", "wind_avg", "wind_gust", "wind_direction", "wind_sample_interval",
    "pressure", "air_temperature", "relative_humidity", "illuminance", "uv", "solar_radiation",
    "rain_accumulation", "precipitation_type", "strike_distance_km", "strike_count", "battery",
    "report_interval_min", "local_day_rain_mm", "nc_rain_mm", "local_day_nc_rain_mm", "precip_analysis_type",
]
OBS_SKY_HEADERS = [
    "epoch", "illuminance", "uv", "rain_accumulation", "wind_lull", "wind_avg", "wind_gust", "wind_direction",
    "battery", "report_interval_min", "solar_radiation", "local_day_rain_mm", "precipitation_type",
    "wind_sample_interval", "nc_rain_mm", "local_day_nc_rain_mm", "precip_analysis_type",
]
OBS_AIR_HEADERS = [
    "epoch", "station_pressure", "air_temperature", "relative_humidity",
    "lightning_strike_count", "lightning_strike_avg_distance_km", "battery", "report_interval_min",
]


def _flatten_observation(row: dict) -> dict[str, Any]:
    """Turn one DB row (station_id, observed_at_utc, payload) into a flat dict with clear column names."""
    out = {
        "station_id": row.get("station_id"),
        "observed_at_utc": row.get("observed_at_utc"),
        "datetime_utc": datetime.utcfromtimestamp(row["observed_at_utc"]).isoformat() if row.get("observed_at_utc") else "",
    }
    payload = row.get("payload") or {}
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError:
            return out
    if not isinstance(payload, dict):
        return out
    # Device format: { "type": "obs_st", "obs": [epoch, v1, v2, ...] }
    obs_arr = payload.get("obs")
    if isinstance(obs_arr, (list, tuple)) and len(obs_arr) > 0:
        obs_type = payload.get("type") or "obs_st"
        if obs_type == "obs_st":
            headers = OBS_ST_HEADERS
        elif obs_type == "obs_sky":
            headers = OBS_SKY_HEADERS
        elif obs_type == "obs_air":
            headers = OBS_AIR_HEADERS
        else:
            headers = [f"obs_{i}" for i in range(len(obs_arr))]
        for i, key in enumerate(headers):
            if i < len(obs_arr) and obs_arr[i] is not None:
                out[key] = obs_arr[i]
        return out
    # Station format: payload is already flat dict (timestamp, air_temperature, wind_avg, ...)
    for k, v in payload.items():
        if k in out:
            continue
        out[k] = v
    return out

# 5 days in seconds (Tempest API limit per request)
FIVE_DAYS_SEC = 5 * 24 * 3600


async def _station_to_device_map(token: str) -> dict[int, int]:
    """Resolve station_id -> primary device_id from GET /stations."""
    stations = await get_stations(token)
    out = {}
    for s in stations:
        sid = s.get("station_id")
        dids = s.get("device_ids") or []
        if sid is not None and dids:
            out[sid] = dids[0]
    return out


@router.get("")
async def list_observations(limit: int = 500):
    rows = get_all_observations(limit=limit)
    return {"observations": rows, "count": len(rows)}


def _parse_date_to_utc_range(date_from: str | None, date_to: str | None) -> tuple[int | None, int | None]:
    """Parse YYYY-MM-DD to start-of-day and end-of-day UTC timestamps."""
    start_ts, end_ts = None, None
    if date_from:
        try:
            dt = datetime.strptime(date_from.strip()[:10], "%Y-%m-%d")
            start_ts = int(dt.replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
        except (ValueError, IndexError):
            pass
    if date_to:
        try:
            dt = datetime.strptime(date_to.strip()[:10], "%Y-%m-%d")
            end_ts = int(dt.replace(hour=23, minute=59, second=59, microsecond=999999).timestamp())
        except (ValueError, IndexError):
            pass
    return start_ts, end_ts


@router.get("/export")
@router.get("/excel")
async def export_excel(
    station_ids: str | None = Query(None, description="Comma-separated station IDs to include; omit for all"),
    date_from: str | None = Query(None, description="Filter from date (YYYY-MM-DD)"),
    date_to: str | None = Query(None, description="Filter to date (YYYY-MM-DD)"),
):
    """Download stored observations as .xlsx. Optionally filter by station_ids and date range."""
    sid_list = None
    if station_ids:
        try:
            sid_list = [int(x.strip()) for x in station_ids.split(",") if x.strip()]
        except ValueError:
            raise HTTPException(400, "station_ids must be comma-separated integers")
        if not sid_list:
            sid_list = None
    time_start_utc, time_end_utc = _parse_date_to_utc_range(date_from, date_to)
    rows = get_all_observations(
        limit=100_000, station_ids=sid_list, time_start_utc=time_start_utc, time_end_utc=time_end_utc
    )
    flat_rows = [_flatten_observation(r) for r in rows]
    headers_set = set()
    for fr in flat_rows:
        headers_set.update(fr.keys())
    headers = ["station_id", "observed_at_utc", "datetime_utc"]
    for h in sorted(headers_set):
        if h not in headers:
            headers.append(h)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Observations"
    for col, h in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=h)
    for row_idx, fr in enumerate(flat_rows, 2):
        for col, key in enumerate(headers, 1):
            val = fr.get(key)
            if isinstance(val, (int, float)):
                ws.cell(row=row_idx, column=col, value=val)
            elif val is not None:
                ws.cell(row=row_idx, column=col, value=str(val))
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = f"tempest_observations_{datetime.utcnow().strftime('%Y%m%d_%H%M')}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/backfill")
async def backfill(body: dict):
    """Pull historic observations: time_start, time_end (ISO or epoch), periodicity_minutes, optional station_ids."""
    token = get_token()
    if not token:
        raise HTTPException(400, "Token not set")
    station_ids = body.get("station_ids") or get_observed_station_ids()
    if not station_ids:
        raise HTTPException(400, "No stations to backfill. Add at least one observed station.")
    try:
        time_start = body["time_start"]
        time_end = body["time_end"]
    except KeyError:
        raise HTTPException(400, "time_start and time_end are required")
    periodicity_minutes = int(body.get("periodicity_minutes") or 15)
    if periodicity_minutes < 1:
        periodicity_minutes = 1

    def parse_ts(v: Any) -> int:
        if isinstance(v, (int, float)):
            return int(v)
        if isinstance(v, str):
            try:
                return int(datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp())
            except ValueError:
                pass
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y-%m-%dT%H:%M"):
                try:
                    return int(datetime.strptime(v[:19], fmt).timestamp())
                except (ValueError, IndexError):
                    continue
            raise ValueError(f"Invalid time format: {v}")
        raise ValueError(f"Invalid time: {v}")

    try:
        start_ts = parse_ts(time_start)
        end_ts = parse_ts(time_end)
    except Exception as e:
        raise HTTPException(400, f"Invalid time_start/time_end: {e}")

    if start_ts >= end_ts:
        raise HTTPException(400, "time_start must be before time_end")

    station_to_device = await _station_to_device_map(token)
    to_fetch = [(sid, station_to_device.get(sid)) for sid in station_ids]
    to_fetch = [(s, d) for s, d in to_fetch if d is not None]
    if not to_fetch:
        raise HTTPException(400, "Could not resolve device_id for any station. Check token and station IDs.")

    total_inserted = 0
    total_duplicates = 0
    period_sec = periodicity_minutes * 60

    for station_id, device_id in to_fetch:
        t0 = start_ts
        while t0 < end_ts:
            t1 = min(t0 + FIVE_DAYS_SEC, end_ts)
            try:
                data = await get_device_observations(token, device_id, t0, t1)
            except Exception as e:
                raise HTTPException(502, f"Tempest API error: {e}")
            # Device obs response: obs array of arrays (type obs_st etc). Each inner array is [epoch, v1, v2, ...]
            obs_raw = data.get("obs") or []
            type_ = data.get("type") or "obs_st"
            rows_to_insert = []
            for ob in obs_raw:
                if not isinstance(ob, (list, tuple)) or len(ob) < 1:
                    continue
                epoch = int(ob[0])
                if periodicity_minutes > 1 and (epoch - start_ts) % period_sec != 0:
                    continue
                observed_at_utc = epoch // 60 * 60
                payload = json.dumps({"type": type_, "obs": ob, "timestamp": epoch})
                rows_to_insert.append((station_id, observed_at_utc, payload))
            inserted, skipped = insert_observations_batch(rows_to_insert)
            total_inserted += inserted
            total_duplicates += skipped
            t0 = t1

    return {
        "ok": True,
        "inserted": total_inserted,
        "duplicates_skipped": total_duplicates,
    }
