"""
CSV / Parquet 저장 및 성능 비교 로직 테스트
(실제 파일 시스템에 임시 저장 후 검증)
"""

import json
from pathlib import Path

from src.models import CountryInfo, IPGeoInfo, WeatherHourRecord
from src.storage import save_and_compare

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict:
    with open(FIXTURES / name, encoding="utf-8") as f:
        return json.load(f)


def test_save_and_compare_creates_both_files(tmp_path):
    weather = WeatherHourRecord.from_open_meteo_payload(
        load_fixture("open_meteo_sample.json")
    )
    country = CountryInfo.from_countries_dev_payload(load_fixture("countries_sample.json"))
    ip_info = IPGeoInfo.from_ip_api_payload(load_fixture("ip_api_sample.json"))

    results = save_and_compare(weather, country, ip_info, tmp_path)

    csv_file = tmp_path / "weather_data.csv"
    parquet_file = tmp_path / "weather_data.parquet"

    assert csv_file.exists()
    assert parquet_file.exists()
    assert csv_file.stat().st_size > 0
    assert parquet_file.stat().st_size > 0

    fmts = {r.fmt for r in results}
    assert fmts == {"csv", "parquet"}
    for r in results:
        assert r.write_seconds >= 0
        assert r.read_seconds >= 0
        assert r.file_size_bytes > 0
