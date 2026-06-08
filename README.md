# 작물 병해충 기상 시계열 데이터셋

기상 데이터(기온, 강수량, 풍속)와 병해충 발생 데이터를 결합한 시계열 데이터셋입니다.
작물별 병해충 발생 위험 예측 모델 학습에 활용합니다.

---

## 프로젝트 구조

```
series-data/
├── data/
│   ├── pest/                   # 병해충 원본 데이터
│   │   ├── pest_raw.csv        # 전체 병해충 통합 원본
│   │   ├── pest_논벼.csv       # 작물별 분리 원본
│   │   ├── pest_고추노지.csv
│   │   ├── pest_고추시설.csv
│   │   ├── pest_사과.csv
│   │   ├── pest_배.csv
│   │   ├── pest_복숭아.csv
│   │   ├── pest_포도.csv
│   │   ├── pest_감.csv
│   │   └── pest_콩.csv
│   ├── weather/                # 기상 원본 데이터
│   │   ├── aws_2018.csv        # 연도별 AWS 일 기상 자료
│   │   ├── aws_2019.csv
│   │   ├── aws_2020.csv
│   │   ├── aws_2021.csv
│   │   ├── aws_2022.csv
│   │   ├── aws_2023.csv
│   │   ├── aws_2024.csv
│   │   ├── aws_2025.csv
│   │   └── aws_daily_all.csv   # 2018~2025 통합본
│   └── merged/                 # 정제 및 병합 결과
│       ├── pest_clean.csv      # 병해충 정제본
│       ├── weather_clean.csv   # 기상 정제본
│       ├── region_map.csv      # 시군구 ↔ AWS 지점 매핑 테이블
│       └── region_matching.csv # 최종 병합 파일 (모델 입력용)
└── scripts/                    # 데이터 수집 및 처리 스크립트
    ├── 01_collect_pest.py
    ├── 02_collect_weather.py
    ├── 02b_process_weather_manual.py
    ├── 03_process_and_merge.py
    └── 04_make_pest_clean.py
```

---

## 데이터 파일 설명

### 병해충 데이터

#### `data/pest/pest_raw.csv`
- **출처**: 농촌진흥청 농업재해대응시스템 (NCPMS)
- **내용**: 전국 시군구별 작물 병해충 발생면적률 원본
- **행 수**: 330,924행
- **컬럼**:

| 컬럼 | 설명 | 예시 |
|------|------|------|
| 조사일 | 조사 날짜 | 2023-07-01 |
| 시도 | 광역 행정구역 | 경남 |
| 시군구 | 기초 행정구역 | 진주시 |
| 작물 | 작물 종류 | 논벼 |
| 병해충 | 병해충 이름 | 벼멸구 |
| 지표 | 통계 지표 유형 | 발생면적율 |
| 발생면적률 | 조사 면적 대비 발생 비율(%) | 3.5 |

- **조사 주기**: 매월 1일, 16일 (격월)
- **대상 작물 9종**: 논벼, 고추(노지), 고추(시설), 사과, 배, 복숭아, 포도, 감, 콩
- **병해충 42종**

#### `data/merged/pest_clean.csv`
- **내용**: pest_raw.csv에서 날짜 형식 통일, 결측·이상치 제거, 중복 제거한 정제본
- **행 수**: 330,924행
- **컬럼**: `조사일 | 시도 | 시군구 | 작물 | 병해충 | 발생면적률`

---

### 기상 데이터

#### `data/weather/aws_YYYY.csv` (2018~2025)
- **출처**: 기상청 기상자료개방포털 (data.kma.go.kr) — 방재기상관측(AWS) 일 자료
- **내용**: 해당 연도 6~9월 전국 AWS 지점별 일 기상 자료
- **인코딩**: UTF-8 (원본 EUC-KR → 변환)
- **컬럼**:

| 컬럼 | 설명 | 단위 |
|------|------|------|
| 지점 | AWS 지점 번호 | - |
| 지점명 | AWS 지점 이름 | - |
| 일시 | 관측 날짜 | YYYY-MM-DD |
| 평균기온(°C) | 일 평균 기온 | °C |
| 일강수량(mm) | 일 강수량 | mm |
| 평균 풍속(m/s) | 일 평균 풍속 | m/s |

| 파일 | 행 수 |
|------|------|
| aws_2018.csv | 62,199 |
| aws_2019.csv | 62,823 |
| aws_2020.csv | 63,419 |
| aws_2021.csv | 63,815 |
| aws_2022.csv | 64,668 |
| aws_2023.csv | 64,668 |
| aws_2024.csv | 64,946 |
| aws_2025.csv | 66,434 |

#### `data/weather/aws_daily_all.csv`
- **내용**: aws_2018~2025.csv 통합본 (02b 스크립트 출력)
- **행 수**: 512,964행
- **컬럼**: `날짜 | 지점번호 | 지점명 | 기온 | 강수량 | 풍속`

#### `data/merged/weather_clean.csv`
- **내용**: aws_daily_all.csv에서 수치 변환, 결측 처리 후 정제본
- **행 수**: 512,964행

---

### 매핑 및 최종 파일

#### `data/merged/region_map.csv`
- **내용**: 병해충 데이터의 시군구명 ↔ 기상 데이터의 AWS 지점명 연결 테이블
- **행 수**: 151개 시군구 (전체 매칭 완료)
- **컬럼**:

| 컬럼 | 설명 | 예시 |
|------|------|------|
| 시도 | 광역 행정구역 | 전남 |
| 시군구 | 기초 행정구역 | 해남군 |
| AWS지점명 | 연결된 AWS 지점명 | 땅끝 |
| 매칭여부 | 매칭 성공 여부 | O |

- **매핑 방식**:
  - 자동 매칭 101개: 지점명에 시군구 이름이 포함된 경우 자동 연결 (예: `논산시 → 논산`)
  - 수동 매핑 50개: 자동 매칭 실패 시 인근 지점 직접 지정 (예: `홍천군 → 화촌`, `해남군 → 땅끝`)

#### `data/merged/region_matching.csv` ⭐ 최종 파일
- **내용**: 병해충 + 기상 데이터 병합 완료. 모델 학습에 바로 사용 가능
- **행 수**: 330,924행
- **기상 매칭률**: 97.4% (322,268행에 기상 데이터 결합 완료)
- **기간**: 2018-06-01 ~ 2025-09-30
- **컬럼**:

| 컬럼 | 설명 | 단위 |
|------|------|------|
| 조사일 | 병해충 조사 날짜 | YYYY-MM-DD |
| 시도 | 광역 행정구역 | - |
| 시군구 | 기초 행정구역 | - |
| AWS지점명 | 매핑된 기상 관측 지점 | - |
| 작물 | 작물 종류 (9종) | - |
| 병해충 | 병해충 이름 (42종) | - |
| 발생면적률 | 병해충 발생 비율 | % |
| 기온 | 조사일 기준 일 평균 기온 | °C |
| 강수량 | 조사일 기준 일 강수량 | mm |
| 풍속 | 조사일 기준 일 평균 풍속 | m/s |

> 기상 미매칭 2.6% (8,656행)는 AWS 지점의 특정 날짜 결측 (장비 오류 등) 으로 인한 것으로, 모델 학습 시 제외하거나 보간 처리 권장

---

## 스크립트 설명

### `scripts/01_collect_pest.py`
**병해충 발생 데이터 수집**

- **출처**: NCPMS API (`https://ncpms.rda.go.kr`)
- **수집 대상**: 전국 시군구 × 9개 작물 × 42개 병해충 × 2018~2025년 6~9월
- **출력**: `data/pest/pest_raw.csv`, `data/pest/pest_작물명.csv`

```bash
python scripts/01_collect_pest.py
```

---

### `scripts/02_collect_weather.py`
**기상청 OpenAPI를 이용한 기상 데이터 수집** (API 방식)

- **출처**: 기상청 기상자료개방포털 OpenAPI (`https://apihub.kma.go.kr`)
- 사전에 인증키 발급 필요 (무료): apihub.kma.go.kr 회원가입 → AWS 일자료 신청
- 스크립트 상단 `AUTH_KEY`에 발급받은 인증키 입력 후 실행
- **출력**: `data/weather/aws_daily_YYYY.csv`, `data/weather/aws_daily_all.csv`

```bash
python scripts/02_collect_weather.py
```

---

### `scripts/02b_process_weather_manual.py`
**브라우저 수동 다운로드 CSV 처리** (수동 다운로드 방식)

- 기상청 포털에서 직접 다운로드한 `aws_YYYY.csv` 파일을 읽어 통합
- 컬럼명 한글 통일, 6~9월 필터, 수치 변환 처리
- **입력**: `data/weather/aws_YYYY.csv` (연도별)
- **출력**: `data/weather/aws_daily_all.csv`

```bash
python scripts/02b_process_weather_manual.py
```

---

### `scripts/03_process_and_merge.py`
**지역 매핑 및 병해충·기상 데이터 병합**

- `region_map.csv`가 있으면 로드하여 사용 (수동 매핑 보존)
- 없으면 지점명 유사도 기반으로 자동 생성
- 병해충 조사일 기준으로 해당 AWS 지점의 당일 기상값 결합
- **입력**: `pest_clean.csv`, `aws_daily_all.csv`, `region_map.csv`
- **출력**: `region_matching.csv`, `weather_clean.csv`, `region_map.csv`

```bash
python scripts/03_process_and_merge.py
```

---

### `scripts/04_make_pest_clean.py`
**병해충 원본 데이터 정제**

- 날짜 형식 통일 (`YYYY-MM-DD`)
- 전체 시군구 행 제거, 발생면적률 범위 필터 (0~100%)
- 중복 제거
- **입력**: `data/pest/pest_raw.csv`
- **출력**: `data/merged/pest_clean.csv`

```bash
python scripts/04_make_pest_clean.py
```

---

## 실행 순서

```bash
# 1단계: 병해충 데이터 수집
python scripts/01_collect_pest.py

# 2단계: 기상 데이터 처리 (브라우저 수동 다운로드 후)
python scripts/02b_process_weather_manual.py

# 3단계: 지역 매핑 및 병합
python scripts/03_process_and_merge.py
```

---

## 데이터 요약

| 항목 | 내용 |
|------|------|
| 기간 | 2018년 ~ 2025년 6~9월 |
| 작물 | 논벼, 고추(노지/시설), 사과, 배, 복숭아, 포도, 감, 콩 (9종) |
| 병해충 | 42종 |
| 지역 | 전국 151개 시군구 |
| 기상 관측 지점 | 전국 AWS 561개 지점 |
| 최종 행 수 | 330,924행 |
| 기상 매칭률 | 97.4% |
#   t i m e _ s e r i e s _ d a t a  
 