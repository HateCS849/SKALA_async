"""
Pydantic v2 스키마 검증 테스트

- 정상 fixture 데이터가 올바르게 파싱되는지
- 범위를 벗어난 값이 ValidationError를 발생시키는지
검증한다.
"""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.models import CountryInfo, IPGeoInfo, WeatherHourRecord

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict:
    with open(FIXTURES / name, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# WeatherHourRecord (Open-Meteo)
# ---------------------------------------------------------------------------
class TestWeatherHourRecord:
    def test_parses_valid_payload(self):
        payload = load_fixture("open_meteo_sample.json")
        records = WeatherHourRecord.from_open_meteo_payload(payload)

        assert len(records) == 3
        assert records[0].temperature_2m == 24.5
        assert records[0].precipitation_probability == 10
        assert records[0].city == "Seoul"

    def test_rejects_precipitation_probability_out_of_range(self):
        with pytest.raises(ValidationError):
            WeatherHourRecord(
                time="2026-07-20T00:00",
                temperature_2m=25.0,
                precipitation_probability=150,  # invalid: > 100
            )

    def test_rejects_negative_precipitation_probability(self):
        with pytest.raises(ValidationError):
            WeatherHourRecord(
                time="2026-07-20T00:00",
                temperature_2m=25.0,
                precipitation_probability=-5,  # invalid: < 0
            )

    def test_rejects_unrealistic_temperature(self):
        with pytest.raises(ValidationError):
            WeatherHourRecord(
                time="2026-07-20T00:00",
                temperature_2m=999.0,  # invalid: 물리적으로 불가능
                precipitation_probability=10,
            )

    def test_rejects_mismatched_array_lengths(self):
        payload = load_fixture("open_meteo_sample.json")
        payload["hourly"]["temperature_2m"] = [24.5, 23.8]  # 길이 불일치
        with pytest.raises(ValueError):
            WeatherHourRecord.from_open_meteo_payload(payload)


# ---------------------------------------------------------------------------
# CountryInfo (countries.dev)
# ---------------------------------------------------------------------------
class TestCountryInfo:
    def test_parses_valid_payload(self):
        payload = load_fixture("countries_sample.json")
        country = CountryInfo.from_countries_dev_payload(payload)

        assert country.name == "South Korea"
        assert country.capital == "Seoul"
        assert country.population == 51780579
        assert country.alpha2 == "KR"
        assert country.alpha3 == "KOR"

    def test_rejects_negative_population(self):
        with pytest.raises(ValidationError):
            CountryInfo(name="South Korea", population=-1)

    def test_rejects_invalid_alpha2_length(self):
        with pytest.raises(ValidationError):
            CountryInfo(name="South Korea", population=1000, alpha2="KOR")  # 3자, 2자여야 함


# ---------------------------------------------------------------------------
# IPGeoInfo (ip-api)
# ---------------------------------------------------------------------------
class TestIPGeoInfo:
    def test_parses_valid_payload(self):
        payload = load_fixture("ip_api_sample.json")
        info = IPGeoInfo.from_ip_api_payload(payload)

        assert info.query == "8.8.8.8"
        assert info.status == "success"
        assert info.city == "Ashburn"
        assert -90.0 <= info.lat <= 90.0
        assert -180.0 <= info.lon <= 180.0

    def test_rejects_latitude_out_of_range(self):
        with pytest.raises(ValidationError):
            IPGeoInfo(query="8.8.8.8", status="success", lat=999.0, lon=0.0)

    def test_rejects_longitude_out_of_range(self):
        with pytest.raises(ValidationError):
            IPGeoInfo(query="8.8.8.8", status="success", lat=0.0, lon=-999.0)
