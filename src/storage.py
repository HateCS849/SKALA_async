"""
CSV / Parquet 저장 및 읽기·쓰기 성능 비교 모듈
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from src.models import CountryInfo, IPGeoInfo, WeatherHourRecord


@dataclass
class PerfResult:
    fmt: str
    write_seconds: float
    read_seconds: float
    file_size_bytes: int


def _records_to_dataframe(
    weather: list[WeatherHourRecord],
    country: CountryInfo,
    ip_info: IPGeoInfo,
) -> pd.DataFrame:
    """검증 통과한 3개 소스 데이터를 하나의 평탄화된 테이블로 결합."""
    rows: list[dict[str, Any]] = []
    for w in weather:
        row = w.model_dump()
        row.update(
            {
                "country_name": country.name,
                "country_capital": country.capital,
                "country_population": country.population,
                "ip_query": ip_info.query,
                "ip_city": ip_info.city,
                "ip_lat": ip_info.lat,
                "ip_lon": ip_info.lon,
            }
        )
        rows.append(row)
    return pd.DataFrame(rows)


def save_and_compare(
    weather: list[WeatherHourRecord],
    country: CountryInfo,
    ip_info: IPGeoInfo,
    out_dir: Path,
) -> list[PerfResult]:
    """CSV와 Parquet 두 형식으로 저장하고 읽기/쓰기 시간을 측정하여 비교한다."""
    out_dir.mkdir(parents=True, exist_ok=True)
    df = _records_to_dataframe(weather, country, ip_info)

    csv_path = out_dir / "weather_data.csv"
    parquet_path = out_dir / "weather_data.parquet"

    results: list[PerfResult] = []

    # time.perf_counter()는 시스템 시각 변경(NTP 보정 등)에 영향받지 않는
    # 단조 증가 카운터라 벤치마크 측정에 time.time()보다 적합하다.
    # --- CSV ---
    t0 = time.perf_counter()
    df.to_csv(csv_path, index=False)
    write_csv = time.perf_counter() - t0

    t0 = time.perf_counter()
    _ = pd.read_csv(csv_path)
    read_csv = time.perf_counter() - t0

    results.append(
        PerfResult(
            fmt="csv",
            write_seconds=write_csv,
            read_seconds=read_csv,
            file_size_bytes=csv_path.stat().st_size,
        )
    )

    # --- Parquet ---
    t0 = time.perf_counter()
    df.to_parquet(parquet_path, index=False, engine="pyarrow")
    write_parquet = time.perf_counter() - t0

    t0 = time.perf_counter()
    _ = pd.read_parquet(parquet_path, engine="pyarrow")
    read_parquet = time.perf_counter() - t0

    results.append(
        PerfResult(
            fmt="parquet",
            write_seconds=write_parquet,
            read_seconds=read_parquet,
            file_size_bytes=parquet_path.stat().st_size,
        )
    )

    return results


def print_perf_table(results: list[PerfResult]) -> None:
    print(f"{'format':<10}{'write(s)':<12}{'read(s)':<12}{'size(bytes)':<14}")
    for r in results:
        print(f"{r.fmt:<10}{r.write_seconds:<12.6f}{r.read_seconds:<12.6f}{r.file_size_bytes:<14}")
