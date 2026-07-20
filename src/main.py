"""
전체 파이프라인 실행 엔트리포인트

1. asyncio.gather()로 3개 API 동시 수집
2. Pydantic v2 모델로 스키마 검증
3. CSV / Parquet 저장 및 성능 비교
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from pydantic import ValidationError

from src.fetch import fetch_all
from src.models import CountryInfo, IPGeoInfo, WeatherHourRecord
from src.storage import print_perf_table, save_and_compare

OUT_DIR = Path(__file__).resolve().parent.parent / "data"


async def run_pipeline() -> None:
    print("=== 1) 비동기 수집 시작 ===")
    raw = await fetch_all()

    for key, value in raw.items():
        if isinstance(value, Exception):
            print(f"[경고] {key} 수집 실패: {value}")

    # 하나라도 실패하면 전체를 중단한다: storage._records_to_dataframe가
    # 3개 소스를 하나의 행으로 조인하므로 부분 데이터로는 저장 단계를 진행할 수 없다.
    if isinstance(raw["open_meteo"], Exception) or isinstance(
        raw["countries_dev"], Exception
    ) or isinstance(raw["ip_api"], Exception):
        print("일부 API 수집에 실패하여 파이프라인을 중단합니다.")
        return

    print("=== 2) 스키마 검증 ===")
    try:
        weather_records = WeatherHourRecord.from_open_meteo_payload(raw["open_meteo"])
        country_info = CountryInfo.from_countries_dev_payload(raw["countries_dev"])
        ip_info = IPGeoInfo.from_ip_api_payload(raw["ip_api"])
    except (ValidationError, KeyError, ValueError) as exc:
        print(f"검증 실패: {exc}")
        return

    print(f"  - 날씨 레코드 {len(weather_records)}건 검증 통과")
    print(f"  - 국가 정보: {country_info.name}")
    print(f"  - IP 정보: {ip_info.query} -> {ip_info.city}")

    print("=== 3) 저장 및 성능 비교 ===")
    results = save_and_compare(weather_records, country_info, ip_info, OUT_DIR)
    print_perf_table(results)


if __name__ == "__main__":
    asyncio.run(run_pipeline())
