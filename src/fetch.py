"""
asyncio + httpx 기반 비동기 수집 파이프라인

3개 API를 asyncio.gather()로 동시에 호출한다.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

OPEN_METEO_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=37.5665&longitude=126.9780"
    "&hourly=temperature_2m,precipitation_probability"
    "&forecast_days=3&timezone=Asia/Seoul"
)
COUNTRIES_DEV_URL = "https://countries.dev/alpha/KOR"
IP_API_URL = "http://ip-api.com/json/8.8.8.8"

DEFAULT_TIMEOUT = httpx.Timeout(10.0, connect=5.0)


class FetchError(RuntimeError):
    """API 호출 실패를 나타내는 커스텀 예외."""

    def __init__(self, source: str, original: Exception) -> None:
        self.source = source
        self.original = original
        super().__init__(f"[{source}] 요청 실패: {original!r}")


async def _get_json(client: httpx.AsyncClient, url: str, source: str) -> dict[str, Any]:
    try:
        resp = await client.get(url)
        resp.raise_for_status()
        return resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        # ValueError도 함께 잡는 이유: 200 응답이어도 본문이 JSON이 아니면
        # resp.json()이 httpx.HTTPError가 아닌 ValueError를 던진다.
        raise FetchError(source, exc) from exc


async def fetch_open_meteo(client: httpx.AsyncClient) -> dict[str, Any]:
    return await _get_json(client, OPEN_METEO_URL, "open-meteo")


async def fetch_country_info(client: httpx.AsyncClient) -> dict[str, Any]:
    return await _get_json(client, COUNTRIES_DEV_URL, "countries.dev")


async def fetch_ip_info(client: httpx.AsyncClient) -> dict[str, Any]:
    return await _get_json(client, IP_API_URL, "ip-api")


async def fetch_all() -> dict[str, dict[str, Any] | Exception]:
    """3개 API를 동시에 호출하고, 개별 실패는 예외 객체로 담아 반환한다.

    return_exceptions=True를 사용해 하나의 API가 실패해도
    나머지 결과는 정상적으로 수집되도록 한다.
    """
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
        results = await asyncio.gather(
            fetch_open_meteo(client),
            fetch_country_info(client),
            fetch_ip_info(client),
            return_exceptions=True,
        )

    keys = ["open_meteo", "countries_dev", "ip_api"]
    output: dict[str, dict[str, Any] | Exception] = {}
    for key, result in zip(keys, results, strict=False):
        if isinstance(result, Exception):
            logger.error("%s 수집 실패: %s", key, result)
        output[key] = result
    return output


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    data = asyncio.run(fetch_all())
    for k, v in data.items():
        status = "실패" if isinstance(v, Exception) else "성공"
        print(f"{k}: {status}")
