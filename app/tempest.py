"""Tempest API client. Base: https://swd.weatherflow.com/swd/rest. Auth: token as query param."""
import httpx

BASE_URL = "https://swd.weatherflow.com/swd/rest"


def _params(token: str, **extra) -> dict:
    return {"token": token, **extra}


async def get_stations(token: str) -> list[dict]:
    """GET /stations — list user's stations (station_id, device_id, etc.)."""
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{BASE_URL}/stations", params=_params(token))
        r.raise_for_status()
        data = r.json()
    # Response: { "status", "locations": [ { "station_id", "name", "devices": [ { "device_id" } ], "station_items": [ { "device_id" } ] } ] }
    out = []
    for loc in data.get("locations", data.get("stations", [])):
        sid = loc.get("station_id")
        devices = []
        for d in loc.get("devices", []):
            did = d.get("device_id")
            if did is not None:
                devices.append(did)
        if not devices and loc.get("station_items"):
            for item in loc["station_items"]:
                did = item.get("device_id")
                if did is not None:
                    devices.append(did)
        out.append({"station_id": sid, "name": loc.get("name"), "device_ids": devices})
    return out


async def get_station(token: str, station_id: int) -> dict | None:
    """GET /stations/{station_id}."""
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{BASE_URL}/stations/{station_id}", params=_params(token))
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()


async def get_latest_station_observation(token: str, station_id: int) -> dict | None:
    """GET /observations/station/{station_id} — latest federated observation."""
    async with httpx.AsyncClient() as client:
        r = await client.get(
            f"{BASE_URL}/observations/station/{station_id}",
            params=_params(token),
        )
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()


async def get_device_observations(
    token: str, device_id: int, time_start: int, time_end: int
) -> dict:
    """GET /observations/device/{device_id}?time_start=&time_end= — historic (max 5 days)."""
    async with httpx.AsyncClient() as client:
        r = await client.get(
            f"{BASE_URL}/observations/device/{device_id}",
            params=_params(token, time_start=time_start, time_end=time_end),
        )
        r.raise_for_status()
        return r.json()
