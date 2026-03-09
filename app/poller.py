"""Background poller: every N minutes fetch latest observation per station and store (no duplicates)."""
import asyncio
import json
import logging

from app.db import (
    get_token,
    get_poll_interval_minutes,
    get_observed_station_ids,
    insert_observation,
)
from app.tempest import get_latest_station_observation

logger = logging.getLogger(__name__)
_poller_task: asyncio.Task | None = None

# Sleep in chunks of this many seconds so we re-read the interval and pick up changes quickly
_POLL_SLEEP_CHUNK_SEC = 30


async def _poll_once() -> None:
    token = await asyncio.to_thread(get_token)
    station_ids = await asyncio.to_thread(get_observed_station_ids)
    if not token or not station_ids:
        return
    for station_id in station_ids:
        try:
            data = await get_latest_station_observation(token, station_id)
            if not data or data.get("status", {}).get("status_code") != 0:
                continue
            obs_list = data.get("obs")
            if not obs_list or not isinstance(obs_list, list):
                continue
            ob = obs_list[0] if isinstance(obs_list[0], dict) else None
            if not ob:
                continue
            ts = ob.get("timestamp")
            if ts is None:
                continue
            observed_at_utc = int(ts) // 60 * 60
            payload = json.dumps(ob)
            await asyncio.to_thread(insert_observation, station_id, observed_at_utc, payload)
        except Exception as e:
            logger.debug("Poller station %s: %s", station_id, e)
            continue


async def _poller_loop() -> None:
    while True:
        try:
            await _poll_once()
            interval_sec = max(60, (await asyncio.to_thread(get_poll_interval_minutes)) * 60)
            # Sleep in chunks so interval changes take effect within _POLL_SLEEP_CHUNK_SEC
            elapsed = 0
            while elapsed < interval_sec:
                chunk = min(_POLL_SLEEP_CHUNK_SEC, interval_sec - elapsed)
                await asyncio.sleep(chunk)
                elapsed += chunk
                interval_sec = max(60, (await asyncio.to_thread(get_poll_interval_minutes)) * 60)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.exception("Poller error: %s", e)
            await asyncio.sleep(60)


def start_poller() -> asyncio.Task:
    global _poller_task
    _poller_task = asyncio.create_task(_poller_loop())
    return _poller_task


def stop_poller(task: asyncio.Task | None) -> None:
    if task and not task.done():
        task.cancel()
