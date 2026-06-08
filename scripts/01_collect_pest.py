"""
NCPMS 병해충 발생 데이터 수집 스크립트
출처: https://ncpms.rda.go.kr/npms/PblSvcStatRM.np

수집 대상:
- 작물: 19종 (논벼, 고추, 양파, 마늘 등)
- 지표: 발생면적율만 추출
- 기간: 2018~2025년, 6~9월
- 단위: 시군구

출력: data/pest/pest_raw.csv
"""

import requests
import pandas as pd
import time
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, Union

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

BASE_URL = "https://ncpms.rda.go.kr/npms/"

# 전체 작물 코드 목록 (페이지에서 확인)
CROPS = [
    {"name": "논벼",          "kncrCode": "FC010101", "predictnSpchcknCode": "00204", "examinSpchcknCode": "01322"},
    {"name": "감",            "kncrCode": "FT060605", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01322"},
    {"name": "감귤",          "kncrCode": "FT060614", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01322"},
    {"name": "고추(노지)",    "kncrCode": "VC011205", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01320"},
    {"name": "고추(시설)",    "kncrCode": "VC011205", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01321"},
    {"name": "마늘(난지)",    "kncrCode": "VC041209", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01349"},
    {"name": "마늘(한지)",    "kncrCode": "VC041209", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01348"},
    {"name": "무(가을무)",    "kncrCode": "VC031101", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01346"},
    {"name": "무(여름무)",    "kncrCode": "VC031101", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01347"},
    {"name": "배",            "kncrCode": "FT010602", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01322"},
    {"name": "배추(가을배추)","kncrCode": "VC021001", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01344"},
    {"name": "배추(여름배추)","kncrCode": "VC021001", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01345"},
    {"name": "보리",          "kncrCode": "FC020201", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01305"},
    {"name": "복숭아",        "kncrCode": "FT020604", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01322"},
    {"name": "사과",          "kncrCode": "FT010601", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01322"},
    {"name": "양파",          "kncrCode": "VC041201", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01322"},
    {"name": "옥수수",        "kncrCode": "FC040401", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01322"},
    {"name": "콩",            "kncrCode": "FC030301", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01322"},
    {"name": "포도",          "kncrCode": "FT040603", "predictnSpchcknCode": "00209", "examinSpchcknCode": "01306"},
]

# 전국 시도 코드 (쉼표 구분)
ALL_SIDO_CODES = "26,27,28,29,30,31,36,41,42,43,44,45,46,47,48,"

TARGET_MONTHS = {6, 7, 8, 9}
TARGET_YEAR_MIN = 2018
TARGET_YEAR_MAX = 2025

OUTPUT_DIR = Path("data/pest")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def get(endpoint: str, params: dict, retries: int = 3) -> Optional[Union[dict, list]]:
    url = BASE_URL + endpoint
    for attempt in range(retries):
        try:
            r = requests.get(url, params=params, timeout=30)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            log.warning(f"요청 실패 ({attempt+1}/{retries}): {e}")
            time.sleep(2 ** attempt)
    return None


def get_pest_list(crop: dict) -> list:
    """작물별 병해충 목록 조회"""
    data = get("getPblSvcStatDbyhsList.np", {
        "predictnSpchcknCode": crop["predictnSpchcknCode"],
        "kncrCode":            crop["kncrCode"],
        "examinSpchcknCode":   crop["examinSpchcknCode"],
    })
    return data or []


def get_year_list(crop: dict, inqireCnClCode: str) -> list:
    """병해충별 조사 연도 목록 조회"""
    data = get("getPblSvcStatExaminYearList.np", {
        "predictnSpchcknCode": crop["predictnSpchcknCode"],
        "kncrCode":            crop["kncrCode"],
        "examinSpchcknCode":   crop["examinSpchcknCode"],
        "inqireCnClCode":      inqireCnClCode,
    })
    if not data:
        return []
    return [str(y["examinYear"]) for y in data
            if TARGET_YEAR_MIN <= int(y["examinYear"]) <= TARGET_YEAR_MAX]


def get_occurrence_data(crop: dict, inqireCnClCode: str, year: str) -> Optional[dict]:
    """연도별 발생 데이터 조회 (전국 시도 한번에)"""
    return get("getPblSvcData.np", {
        "kncrCode":            crop["kncrCode"],
        "predictnSpchcknCode": crop["predictnSpchcknCode"],
        "examinSpchcknCode":   crop["examinSpchcknCode"],
        "inqireCnClCode":      inqireCnClCode,
        "examinYear":          year,
        "sidoCodes":           ALL_SIDO_CODES,
    })


def parse_float(val) -> float:
    try:
        return float(str(val).strip())
    except (ValueError, TypeError):
        return 0.0


def collect_crop(crop: dict) -> list[dict]:
    records = []
    crop_name = crop["name"]
    log.info(f"작물 처리 중: {crop_name}")

    pests = get_pest_list(crop)
    # 발생 비율 관련 항목 필터 (작물마다 표현이 다름)
    RATE_KEYWORDS = ("발생면적율", "발생면적률", "피해과율", "병든주율", "이병수율",
                     "발병수율", "발생율", "피해율", "발생주율")
    area_rate_pests = [
        p for p in pests
        if any(kw in p.get("inqireCnClNm", "") for kw in RATE_KEYWORDS)
    ]
    log.info(f"  발생률 병해충 수: {len(area_rate_pests)}")

    for pest in area_rate_pests:
        code = pest["inqireCnClCode"]
        raw_nm = pest["inqireCnClNm"]
        # 예: "잎도열병(발생면적율)" → "잎도열병" / "(발생면적율)" → 지표명 저장
        import re as _re
        m = _re.match(r"^(.+?)\((.+)\)$", raw_nm)
        pest_name   = m.group(1).strip() if m else raw_nm
        metric_name = m.group(2).strip() if m else "발생면적율"

        years = get_year_list(crop, code)
        log.info(f"  병해충: {pest_name} | 조회 연도: {years}")

        for year in years:
            data = get_occurrence_data(crop, code, year)
            if not data or "header" not in data or "dataList" not in data:
                log.warning(f"    데이터 없음: {year}")
                time.sleep(0.3)
                continue

            # 6~9월 회차만 필터
            header_filtered = [
                (h["inputStdrDatetm"], h["examinTmrd"])
                for h in data["header"]
                if datetime.strptime(h["inputStdrDatetm"], "%Y-%m-%d").month in TARGET_MONTHS
            ]

            for row in data["dataList"]:
                sido    = row.get("sidoNm", "").strip()
                sigungu = row.get("sigunguNm", "").strip()
                if not sido:
                    continue
                for date_str, tmrd in header_filtered:
                    val = parse_float(row.get(f"inqireValue{tmrd}", 0))
                    records.append({
                        "조사일":     date_str,
                        "시도":       sido,
                        "시군구":     sigungu,
                        "작물":       crop_name,
                        "병해충":     pest_name,
                        "지표":       metric_name,
                        "발생면적률": val,
                    })

            time.sleep(0.4)  # 서버 부하 방지

    return records


def normalize_region(df: pd.DataFrame) -> pd.DataFrame:
    """시도/시군구 이름 정규화"""
    replacements = {
        "시도": {
            "경기도": "경기",
            "강원특별자치도": "강원",
            "강원도": "강원",
            "충청북도": "충북",
            "충청남도": "충남",
            "전북특별자치도": "전북",
            "전라북도": "전북",
            "전라남도": "전남",
            "경상북도": "경북",
            "경상남도": "경남",
            "부산광역시": "부산",
            "대구광역시": "대구",
            "인천광역시": "인천",
            "광주광역시": "광주",
            "대전광역시": "대전",
            "울산광역시": "울산",
            "세종특별자치시": "세종",
            "제주특별자치도": "제주",
            "제주도": "제주",
        },
        "시군구": {
            "전체": "",   # 시도 전체 집계 행은 시군구를 빈칸으로
        }
    }
    df["시도"] = df["시도"].replace(replacements["시도"])
    df["시군구"] = df["시군구"].replace(replacements["시군구"])

    # 날짜 형식 통일: YYYY-MM-DD
    df["조사일"] = pd.to_datetime(df["조사일"], errors="coerce").dt.strftime("%Y-%m-%d")
    return df


def main():
    all_records = []

    for crop in CROPS:
        crop_records = collect_crop(crop)
        all_records.extend(crop_records)
        log.info(f"  → {len(crop_records)}건 수집 완료")
        # 작물별 중간 저장
        if crop_records:
            pd.DataFrame(crop_records).to_csv(
                OUTPUT_DIR / f"pest_{crop['name'].replace('(','').replace(')','')}.csv",
                index=False, encoding="utf-8-sig"
            )

    if not all_records:
        log.error("수집된 데이터가 없습니다.")
        return

    df = pd.DataFrame(all_records)
    df = normalize_region(df)

    # 전체 통합 저장
    out_path = OUTPUT_DIR / "pest_raw.csv"
    df.to_csv(out_path, index=False, encoding="utf-8-sig")
    log.info(f"\n완료: {len(df):,}건 → {out_path}")
    log.info(f"연도 범위: {df['조사일'].min()} ~ {df['조사일'].max()}")
    log.info(f"작물 수: {df['작물'].nunique()}, 병해충 수: {df['병해충'].nunique()}")
    log.info(f"시군구 수: {df['시군구'].nunique()}")


if __name__ == "__main__":
    main()
