"""
KMA AWS 기상 데이터 수집 스크립트
출처: https://apihub.kma.go.kr (기상청 기상자료개방포털 OpenAPI)

사전 준비:
  1. https://apihub.kma.go.kr 회원가입 (무료)
  2. 데이터 → 지상 → 방재기상관측(AWS) 신청
  3. 발급된 인증키를 AUTH_KEY에 입력

수집 대상:
  - 관측 요소: 기온, 강수량, 습도, 풍속
  - 기간: 2018~2025년, 6~9월
  - 빈도: 일 평균

출력: data/weather/aws_daily_YYYY.csv (연도별)
       data/weather/aws_daily_all.csv (통합)
"""

import requests
import pandas as pd
import time
import logging
from pathlib import Path
from io import StringIO

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

# ── 설정 ──────────────────────────────────────────────
AUTH_KEY = "DJVm2qGgR-uVZtqhoNfrPQ"

TARGET_YEARS  = list(range(2018, 2026))
TARGET_MONTHS = [6, 7, 8, 9]

OUTPUT_DIR = Path("data/weather")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# KMA OpenAPI 일 자료 엔드포인트
# 문서: https://apihub.kma.go.kr/api/typ01/url/kma_sfctm2.php?help=1
AWS_DAILY_URL = "https://apihub.kma.go.kr/api/typ01/url/kma_sfctm2.php"

# 컬럼 정의 (KMA AWS 일 자료 기본 포맷)
# TM: 관측시각, STN: 지점번호, WS_AVG: 평균풍속, TA_AVG: 평균기온,
# HM_AVG: 평균습도, RN_DAY: 일강수량
COLUMN_MAP = {
    "TM":     "날짜",
    "STN":    "지점번호",
    "STN_NM": "지점명",
    "WS_AVG": "풍속",
    "TA_AVG": "기온",
    "HM_AVG": "습도",
    "RN_DAY": "강수량",
}


def fetch_aws_daily(year: int, month: int):
    """월별 전국 AWS 일 평균 자료 수집"""
    # 해당 월의 시작/종료일 설정
    if month == 12:
        end_month, end_year = 1, year + 1
    else:
        end_month, end_year = month + 1, year
    tm1 = f"{year}{month:02d}01"
    tm2 = f"{end_year}{end_month:02d}01"

    params = {
        "tm1":     tm1,
        "tm2":     tm2,
        "stn":     0,       # 전체 지점
        "help":    0,
        "authKey": AUTH_KEY,
    }

    try:
        r = requests.get(AWS_DAILY_URL, params=params, timeout=60)
        r.raise_for_status()
        content = r.text
    except Exception as e:
        log.error(f"  요청 실패 {year}-{month:02d}: {e}")
        return None

    # KMA 응답은 고정폭 텍스트 또는 CSV 형태
    lines = [l for l in content.splitlines() if not l.startswith("#") and l.strip()]
    if not lines:
        log.warning(f"  데이터 없음: {year}-{month:02d}")
        return None

    try:
        df = pd.read_csv(StringIO("\n".join(lines)), sep=r"\s+", header=None,
                         on_bad_lines="skip")
    except Exception as e:
        log.error(f"  파싱 실패 {year}-{month:02d}: {e}")
        return None

    # 컬럼 헤더가 없으면 위치 기반 매핑 (KMA AWS 일 자료 표준 순서)
    # TM STN WS_AVG WS_MAX WS_MAX_TM WD_MAX TA_MAX TA_MAX_TM TA_MIN TA_MIN_TM TA_AVG TD_AVG HM_MIN HM_MIN_TM HM_AVG PA_AVG PS_AVG RN_DAY SD_MAX ...
    std_cols = ["TM", "STN", "WS_AVG", "WS_MAX", "WS_MAX_TM", "WD_MAX",
                "TA_MAX", "TA_MAX_TM", "TA_MIN", "TA_MIN_TM", "TA_AVG",
                "TD_AVG", "HM_MIN", "HM_MIN_TM", "HM_AVG", "PA_AVG",
                "PS_AVG", "RN_DAY", "SD_MAX"]
    if len(df.columns) >= len(std_cols):
        df.columns = std_cols + list(df.columns[len(std_cols):])
    elif len(df.columns) >= 7:
        df.columns = std_cols[:len(df.columns)]

    return df


def load_station_info() -> pd.DataFrame:
    """
    AWS 지점 정보 로드 (지점번호 → 지점명, 시도, 시군구 매핑)
    KMA 지점 목록: https://apihub.kma.go.kr/api/typ01/url/stn_inf.php?inf=SFC&authKey=...
    """
    url = f"https://apihub.kma.go.kr/api/typ01/url/stn_inf.php?inf=SFC&authKey={AUTH_KEY}"
    try:
        r = requests.get(url, timeout=30)
        lines = [l for l in r.text.splitlines() if not l.startswith("#") and l.strip()]
        df = pd.read_csv(StringIO("\n".join(lines)), sep=r"\s+", header=None,
                         on_bad_lines="skip")
        # 표준 컬럼: STN, LON, LAT, HT, STN_NM, ...
        df.columns = ["STN", "LON", "LAT", "HT", "STN_NM"] + list(df.columns[5:])
        return df[["STN", "STN_NM"]].drop_duplicates()
    except Exception as e:
        log.warning(f"지점 정보 로드 실패: {e}")
        return pd.DataFrame(columns=["STN", "STN_NM"])


def main():
    if AUTH_KEY == "YOUR_KMA_API_KEY":
        print("\n⚠️  AUTH_KEY를 설정하세요!")
        print("   1. https://apihub.kma.go.kr 회원가입")
        print("   2. 지상 → 방재기상관측(AWS) → 일 자료 신청")
        print("   3. 스크립트 상단 AUTH_KEY에 발급받은 인증키 입력\n")
        return

    # 지점 정보 로드
    stn_info = load_station_info()
    log.info(f"지점 정보 로드: {len(stn_info)}개 지점")

    all_frames = []

    for year in TARGET_YEARS:
        year_frames = []
        for month in TARGET_MONTHS:
            log.info(f"수집 중: {year}년 {month}월")
            df = fetch_aws_daily(year, month)
            if df is None:
                continue

            # 필요 컬럼만 선택
            needed = ["TM", "STN", "TA_AVG", "HM_AVG", "RN_DAY"]
            optional = ["WS_AVG"]
            cols = [c for c in needed + optional if c in df.columns]
            df = df[cols].copy()

            # 결측값 처리 (KMA는 -9, -99, -999 등을 결측으로 사용)
            df.replace([-9, -99, -999, -9999], pd.NA, inplace=True)

            year_frames.append(df)
            time.sleep(0.5)

        if year_frames:
            df_year = pd.concat(year_frames, ignore_index=True)
            # 지점명 합치기
            if not stn_info.empty and "STN" in df_year.columns:
                df_year = df_year.merge(stn_info, on="STN", how="left")
            df_year.to_csv(OUTPUT_DIR / f"aws_daily_{year}.csv",
                           index=False, encoding="utf-8-sig")
            all_frames.append(df_year)
            log.info(f"  {year}년 저장 완료: {len(df_year):,}행")

    if not all_frames:
        log.error("수집된 데이터가 없습니다.")
        return

    df_all = pd.concat(all_frames, ignore_index=True)

    # 컬럼 이름 한글 변환
    rename = {"TM": "날짜", "STN": "지점번호", "STN_NM": "지점명",
              "TA_AVG": "기온", "HM_AVG": "습도", "RN_DAY": "강수량", "WS_AVG": "풍속"}
    df_all.rename(columns={k: v for k, v in rename.items() if k in df_all.columns}, inplace=True)

    # 날짜 형식 통일
    df_all["날짜"] = pd.to_datetime(df_all["날짜"].astype(str), format="%Y%m%d",
                                    errors="coerce").dt.strftime("%Y-%m-%d")

    out = OUTPUT_DIR / "aws_daily_all.csv"
    df_all.to_csv(out, index=False, encoding="utf-8-sig")
    log.info(f"\n완료: {len(df_all):,}건 → {out}")
