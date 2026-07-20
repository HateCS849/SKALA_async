"""
Pydantic v2 데이터 검증 모델

3개 API 응답에서 필요한 필드를 추출하여 타입/범위를 검증한다.
  1. Open-Meteo   -> WeatherHourRecord (시간별 기온/강수확률, 평탄화된 레코드)
  2. Countries.dev -> CountryInfo (국가 정보)
  3. ip-api        -> IPGeoInfo (IP 기반 지역 정보)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---------------------------------------------------------------------------
# 1) Open-Meteo (서울 3일 시간대별 기온·강수확률)
# ---------------------------------------------------------------------------
class WeatherHourRecord(BaseModel):
    """Open-Meteo hourly 응답을 시간 단위로 평탄화(long format)한 레코드."""

    model_config = ConfigDict(extra="ignore")

    city: str = Field(default="Seoul", description="관측 지역")
    time: datetime = Field(..., description="관측 시각 (Asia/Seoul)")
    temperature_2m: float = Field(
        ..., ge=-60.0, le=60.0, description="2m 기온(섭씨), 물리적으로 타당한 범위로 검증"
    )
    precipitation_probability: int = Field(
        ..., ge=0, le=100, description="강수 확률(%), 0~100 범위 검증"
    )

    @staticmethod
    def from_open_meteo_payload(payload: dict[str, Any]) -> list[WeatherHourRecord]:
        """Open-Meteo 원본 JSON(hourly 배열 구조)을 레코드 리스트로 변환."""
        hourly = payload["hourly"]
        times = hourly["time"]
        temps = hourly["temperature_2m"]
        precips = hourly["precipitation_probability"]

        if not (len(times) == len(temps) == len(precips)):
            raise ValueError("hourly 배열들의 길이가 서로 다릅니다.")

        return [
            WeatherHourRecord(
                time=t,
                temperature_2m=temp,
                precipitation_probability=precip,
            )
            for t, temp, precip in zip(times, temps, precips, strict=False)
        ]


# ---------------------------------------------------------------------------
# 2) Countries.dev (한국 국가 정보)
# ---------------------------------------------------------------------------
class CountryInfo(BaseModel):
    """countries.dev /alpha/KOR 응답에서 필요한 필드만 추출."""

    model_config = ConfigDict(extra="ignore")

    name: str = Field(..., min_length=1)
    official_name: str | None = Field(default=None)
    capital: str | None = Field(default=None)
    region: str | None = Field(default=None)
    subregion: str | None = Field(default=None)
    population: int = Field(..., ge=0)
    area: float | None = Field(default=None, ge=0)
    alpha2: str | None = Field(default=None, min_length=2, max_length=2)
    alpha3: str | None = Field(default=None, min_length=3, max_length=3)

    @field_validator("alpha2", "alpha3")
    @classmethod
    def upper_code(cls, v: str | None) -> str | None:
        # countries.dev가 cca2/cca3를 소문자로 내려주는 경우가 있어 항상 대문자로 정규화.
        return v.upper() if v else v

    @staticmethod
    def from_countries_dev_payload(payload: dict[str, Any]) -> CountryInfo:
        """countries.dev 응답 구조는 버전에 따라 다를 수 있어 유연하게 파싱."""
        data = payload.get("data", payload)  # {"data": {...}} 또는 최상위 dict 둘 다 대응

        name = data.get("name")
        if isinstance(name, dict):
            official_name = name.get("official")
            common_name = name.get("common", official_name)
        else:
            common_name = name
            official_name = data.get("officialName")

        capital = data.get("capital")
        if isinstance(capital, list):
            capital = capital[0] if capital else None

        cca2 = data.get("cca2") or data.get("alpha2")
        cca3 = data.get("cca3") or data.get("alpha3")

        return CountryInfo(
            name=common_name,
            official_name=official_name,
            capital=capital,
            region=data.get("region"),
            subregion=data.get("subregion"),
            population=data.get("population", 0),
            area=data.get("area"),
            alpha2=cca2,
            alpha3=cca3,
        )


# ---------------------------------------------------------------------------
# 3) ip-api (IP 기반 지역 정보)
# ---------------------------------------------------------------------------
class IPGeoInfo(BaseModel):
    """ip-api.com /json/{ip} 응답에서 필요한 필드만 추출."""

    model_config = ConfigDict(extra="ignore")

    query: str = Field(..., description="조회한 IP 주소")
    status: str = Field(..., description="success / fail")
    country: str | None = None
    country_code: str | None = Field(default=None, min_length=2, max_length=2)
    region_name: str | None = None
    city: str | None = None
    isp: str | None = None
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)

    @staticmethod
    def from_ip_api_payload(payload: dict[str, Any]) -> IPGeoInfo:
        return IPGeoInfo(
            query=payload["query"],
            status=payload["status"],
            country=payload.get("country"),
            country_code=payload.get("countryCode"),
            region_name=payload.get("regionName"),
            city=payload.get("city"),
            isp=payload.get("isp"),
            lat=payload["lat"],
            lon=payload["lon"],
        )
