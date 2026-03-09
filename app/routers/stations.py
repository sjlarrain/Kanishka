"""Stations API: list observed, add, remove. At least one station required."""
from fastapi import APIRouter, HTTPException

from app.db import (
    get_observed_station_ids,
    set_observed_station_ids,
    get_observed_station_names,
    set_observed_station_names,
    get_token,
)
from app.tempest import get_stations, get_station

router = APIRouter()


@router.get("/observed")
async def list_observed():
    ids = get_observed_station_ids()
    names = get_observed_station_names()
    stations = [{"station_id": sid, "name": names.get(sid) or f"Station {sid}"} for sid in ids]
    return {"station_ids": ids, "stations": stations}


@router.post("/observed")
async def add_observed(body: dict):
    try:
        station_id = int(body.get("station_id"))
    except (TypeError, ValueError):
        raise HTTPException(400, "station_id must be an integer")
    ids = get_observed_station_ids()
    if station_id in ids:
        names = get_observed_station_names()
        return {"ok": True, "duplicate": True, "message": "Duplicate: this station is already in the list.", "station_ids": ids, "station": {"station_id": station_id, "name": names.get(station_id) or f"Station {station_id}"}}
    token = get_token()
    if not token:
        raise HTTPException(400, "Token not set. Save your API token in Settings first.")
    station_data = await get_station(token, station_id)
    if not station_data:
        raise HTTPException(404, "Station not found or not accessible with your token. Check the station ID.")
    locs = station_data.get("locations") or []
    first = locs[0] if locs else station_data
    name = first.get("name") or (first.get("station_meta") or {}).get("name") or station_data.get("name") or f"Station {station_id}"
    ids.append(station_id)
    set_observed_station_ids(ids)
    names = get_observed_station_names()
    names[station_id] = name
    set_observed_station_names(names)
    return {"ok": True, "station_ids": ids, "station": {"station_id": station_id, "name": name}}


@router.delete("/observed/{station_id:int}")
async def remove_observed(station_id: int):
    ids = get_observed_station_ids()
    if station_id not in ids:
        raise HTTPException(404, "Station not in observed list")
    if len(ids) <= 1:
        raise HTTPException(400, "At least one station must remain observed")
    ids = [x for x in ids if x != station_id]
    set_observed_station_ids(ids)
    names = get_observed_station_names()
    names.pop(station_id, None)
    set_observed_station_names(names)
    return {"ok": True, "station_ids": ids}


@router.delete("/observed")
async def clear_all_observed():
    """Remove all observed stations so you can add a new set of IDs."""
    set_observed_station_ids([])
    set_observed_station_names({})
    return {"ok": True, "station_ids": [], "message": "All stations removed. You can add new ones."}


@router.get("/mine")
async def list_my_stations():
    """Proxy to Tempest GET /stations (for dropdown when adding)."""
    token = get_token()
    if not token:
        raise HTTPException(400, "Token not set. Save your API token in Settings first.")
    try:
        stations = await get_stations(token)
        return {"stations": stations}
    except Exception as e:
        raise HTTPException(502, f"Tempest API error: {e}")
