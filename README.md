# Weather / Country / IP 비동기 수집 파이프라인

Open-Meteo(서울 날씨), countries.dev(한국 국가 정보), ip-api(IP 지역 정보) 세 API를
`asyncio` + `httpx`로 동시에 수집하고, `Pydantic v2`로 스키마를 검증한 뒤
CSV/Parquet 두 형식으로 저장하며 성능을 비교하는 파이프라인입니다.

## 1. 프로젝트 구조

```
weather_project/
├── requirements.txt
├── pyproject.toml          # ruff, pytest 설정
├── src/
│   ├── fetch.py            # asyncio.gather 기반 비동기 수집
│   ├── models.py           # Pydantic v2 검증 모델 (Open-Meteo / countries.dev / ip-api)
│   ├── storage.py          # CSV·Parquet 저장 + 읽기/쓰기 성능 측정
│   └── main.py              # 전체 파이프라인 실행
├── tests/
│   ├── fixtures/            # API 응답 샘플 JSON (오프라인 테스트용)
│   ├── test_models.py       # 스키마 검증 테스트
│   └── test_storage.py      # 저장 로직 테스트
└── data/                     # 실행 시 생성되는 결과물 (csv, parquet)
```

## 2. 환경 준비

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

`requirements.txt`:
```
httpx==0.27.2
pydantic==2.9.2
pandas==2.2.3
pyarrow==17.0.0
pytest==8.3.3
pytest-asyncio==0.24.0
ruff==0.7.4
```

## 3. 실행

```bash
python -m src.main
```

내부 동작:
1. `asyncio.gather()`로 3개 API를 동시 호출 (`src/fetch.py`)
2. 각 응답을 `WeatherHourRecord` / `CountryInfo` / `IPGeoInfo` Pydantic 모델로 검증
   - 예: 강수확률은 0~100 범위, 위도/경도는 각각 -90~90 / -180~180 범위로 검증
3. 검증 통과한 데이터를 하나의 테이블로 결합해 `data/weather_data.csv`,
   `data/weather_data.parquet`로 저장하고 읽기/쓰기 시간을 측정해 출력

## 4. 사용 API 및 검증 필드

| API | 용도 | 검증 필드 |
|---|---|---|
| Open-Meteo | 서울 3일 시간대별 기온·강수확률 | `time`(datetime), `temperature_2m`(-60~60℃), `precipitation_probability`(0~100%) |
| countries.dev | 한국 국가 정보 (`/alpha/KOR`) | `name`, `capital`, `population`(≥0), `alpha2`(2자), `alpha3`(3자) |
| ip-api | IP 기반 지역 정보 (`8.8.8.8`) | `query`, `status`, `lat`(-90~90), `lon`(-180~180) |

> countries.dev는 응답 스키마가 버전에 따라 다를 수 있어(`{"data": {...}}` 래핑 여부 등),
> `CountryInfo.from_countries_dev_payload()`에서 유연하게 파싱하도록 처리했습니다.

## 5. 테스트

```bash
python -m pytest -v
```

결과 (fixture 기반, 네트워크 불필요):
```
12 passed
```

- 정상 payload 파싱 검증
- 범위를 벗어난 값(강수확률 150%, 위도 999 등)에 대한 `ValidationError` 발생 검증
- CSV/Parquet 저장 후 파일 생성 및 성능 측정값 검증

## 6. 코드 스타일 검사 (ruff)

```bash
ruff check .
```

결과:
```
All checks passed!
```

최초 검사에서 발견되어 `--fix`로 자동 수정한 항목:
- `B905`: `zip()`에 `strict=` 파라미터 명시 (길이 불일치 방지)
- `UP037`: 불필요한 타입 힌트 문자열 인용 제거 (`from __future__ import annotations` 사용 시 불필요)

## 7. CSV vs Parquet 성능 비교 (샘플 실행 결과)

3개 시간대(레코드 3건) 기준 소규모 데이터 실행 결과:

| format | write(s) | read(s) | size(bytes) |
|---|---|---|---|
| csv | 0.0016 | 0.0014 | 397 |
| parquet | 0.0157 | 0.0076 | 7,850 |

**해석**: 데이터가 매우 작을 때는 Parquet의 컬럼 메타데이터·압축 스키마 오버헤드 때문에
CSV보다 오히려 쓰기/읽기 속도가 느리고 파일 크기도 큽니다. 하지만 이는 레코드 수가
적을 때 나타나는 고정 비용(fixed overhead)이며, `forecast_days`를 늘리거나(예: 16일)
여러 도시를 합쳐 수만~수십만 행 규모로 커지면 일반적으로:
- Parquet은 컬럼 지향 압축으로 파일 크기가 CSV보다 작아지고
- 읽기 속도(특히 특정 컬럼만 읽는 경우)가 CSV보다 빨라지는 역전 현상이 발생합니다.

즉, 소규모 데이터에서는 CSV가, 대규모/반복 조회 워크로드에서는 Parquet이 유리합니다.
실제 대량 데이터로 비교하려면 `forecast_days=16`으로 늘리거나 여러 좌표를 반복 수집해
`data/` 폴더에 누적한 뒤 `src/storage.py`의 `save_and_compare()`를 재실행하면 됩니다.

## 8. 에러 처리

- `src/fetch.py`: `asyncio.gather(..., return_exceptions=True)`로 개별 API 실패가
  전체 파이프라인을 중단시키지 않도록 처리하고, 실패한 API는 로그로 남깁니다.
- `src/main.py`: 3개 API 중 하나라도 실패하면 이후 검증·저장 단계를 진행하지 않고
  명확한 메시지와 함께 중단합니다.
- `src/models.py`: 스키마 검증 실패 시 `pydantic.ValidationError`를 그대로 전파해
  어떤 필드가 왜 실패했는지 알 수 있도록 합니다.

## 9. 참고 사항 (실행 환경 관련)

이 코드는 개발 환경의 네트워크 정책상 실제 외부 API(`api.open-meteo.com`,
`countries.dev`, `ip-api.com`)에 직접 접근할 수 없어, `python -m src.main`
자체는 실제 인터넷이 연결된 사용자 환경에서 실행해야 합니다. 대신 `tests/fixtures/`에
각 API의 실제 응답 구조를 반영한 샘플 JSON을 두어, 스키마 검증 로직과 저장 로직은
오프라인에서 `pytest`로 완전히 검증했습니다.
