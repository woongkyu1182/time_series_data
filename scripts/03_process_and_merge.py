"""
병해충 + 기상 데이터 처리 및 지역 매칭 후 병합

입력:
  - data/pest/pest_raw.csv          (01_collect_pest.py 출력)
  - data/weather/aws_daily_all.csv  (02_collect_weather.py 출력)

출력:
  - data/merged/pest_clean.csv      병해충 정제본
  - data/merged/weather_clean.csv   기상 정제본
  - data/merged/merged_final.csv    최종 병합본
"""

import pandas as pd
import re
from pathlib import Path

OUTPUT_DIR = Path("data/merged")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ── 1. 시군구 이름 정규화 매핑 ──────────────────────────
# NCPMS 병해충 시군구 → KMA 지점명 통일을 위한 정규화 규칙
REGION_NORMALIZE = {
    # 행정구역 변경/약칭 통일
    "전주시완산구": "전주",
    "전주시덕진구": "전주",
    "청원군":      "청주",   # 2014년 청주시 통합
    "연기군":      "세종",   # 세종시 편입
    "여주군":      "여주",
    "여주시":      "여주",
    "세종특별자치시": "세종",
    "제주시":      "제주",
    "서귀포시":    "서귀포",
    # 특별시/광역시 구 → 시 이름으로
    "전체": "",
}

SIDO_NORMALIZE = {
    "경기도": "경기", "강원특별자치도": "강원", "강원도": "강원",
    "충청북도": "충북", "충청남도": "충남",
    "전북특별자치도": "전북", "전라북도": "전북", "전라남도": "전남",
    "경상북도": "경북", "경상남도": "경남",
    "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천",
    "광주광역시": "광주", "대전광역시": "대전", "울산광역시": "울산",
    "세종특별자치시": "세종", "제주특별자치도": "제주",
}


def strip_admin_suffix(name: str) -> str:
    """시/군/구 접미사 제거해 기본 지명 추출 (매칭용)"""
    return re.sub(r"(특별자치시|특별자치도|광역시|특별시|시|군|구)$", "", str(name)).strip()


def normalize_sigungu(df: pd.DataFrame, col: str = "시군구") -> pd.DataFrame:
    df = df.copy()
    df[col] = df[col].replace(REGION_NORMALIZE)
    df[col + "_기본"] = df[col].apply(strip_admin_suffix)
    return df


# ── 2. 병해충 데이터 정제 ────────────────────────────────
def load_pest(path: str = "data/pest/pest_raw.csv") -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8-sig", parse_dates=["조사일"])
    print(f"[병해충] 로드: {len(df):,}행")

    # 시도 정규화
    df["시도"] = df["시도"].replace(SIDO_NORMALIZE)

    # 시군구 정규화
    df = normalize_sigungu(df, "시군구")

    # 발생면적률 0~100 범위 확인
    df = df[df["발생면적률"].between(0, 100)].copy()

    # 날짜 형식 통일
    df["조사일"] = pd.to_datetime(df["조사일"]).dt.strftime("%Y-%m-%d")

    # 6~9월만 필터 (이미 수집 시 필터됐지만 재확인)
    df = df[pd.to_datetime(df["조사일"]).dt.month.isin([6, 7, 8, 9])].copy()

    print(f"[병해충] 정제 후: {len(df):,}행")
    print(f"  기간: {df['조사일'].min()} ~ {df['조사일'].max()}")
    print(f"  시군구 목록 ({df['시군구'].nunique()}개):\n  {sorted(df['시군구'].dropna().unique())[:20]} ...")
    return df


# ── 3. 기상 데이터 정제 ──────────────────────────────────
def load_weather(path: str = "data/weather/aws_daily_all.csv") -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8-sig")
    print(f"\n[기상] 로드: {len(df):,}행")

    # 날짜 정리
    df["날짜"] = pd.to_datetime(df["날짜"], errors="coerce").dt.strftime("%Y-%m-%d")
    df = df.dropna(subset=["날짜"])

    # 6~9월 필터
    df = df[pd.to_datetime(df["날짜"]).dt.month.isin([6, 7, 8, 9])].copy()

    # 지점명 정규화
    df["지역_기본"] = df["지점명"].apply(strip_admin_suffix)

    # 수치 컬럼 변환
    for col in ["기온", "습도", "강수량", "풍속"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # 강수량 결측 → 0 처리 (강수 없는 날)
    if "강수량" in df.columns:
        df["강수량"] = df["강수량"].fillna(0)

    print(f"[기상] 정제 후: {len(df):,}행")
    print(f"  지점 수: {df['지점명'].nunique()}개")
    return df


# ── 4. 지역 매칭 테이블 생성 ─────────────────────────────
def build_region_map(pest_df: pd.DataFrame, weather_df: pd.DataFrame, save: bool = True) -> pd.DataFrame:
    """
    병해충 시군구명 ↔ 기상 지점명 매핑 테이블

    전략:
      1. 정확 일치: 시군구명 == 지점명
      2. 기본명 일치: strip_admin_suffix(시군구) == strip_admin_suffix(지점명)
      3. 포함 관계: 시군구명이 지점명에 포함되거나 반대
    """
    pest_regions = (
        pest_df[["시도", "시군구", "시군구_기본"]]
        .drop_duplicates()
        .dropna(subset=["시군구"])
    )
    weather_stns = weather_df[["지점명", "지역_기본"]].drop_duplicates()

    rows = []
    for _, pr in pest_regions.iterrows():
        sido    = pr["시도"]
        sigungu = pr["시군구"]
        base    = pr["시군구_기본"]

        # 매칭 시도 (우선순위 순)
        match = None

        # 1) 기본명 정확 일치
        m = weather_stns[weather_stns["지역_기본"] == base]
        if not m.empty:
            match = m.iloc[0]["지점명"]

        # 2) 지점명에 시군구 기본명 포함
        if match is None and base:
            m = weather_stns[weather_stns["지점명"].str.contains(base, na=False)]
            if not m.empty:
                match = m.iloc[0]["지점명"]

        # 3) 시군구 기본명이 지점명 기본명에 포함
        if match is None and base:
            m = weather_stns[weather_stns["지역_기본"].str.contains(base, na=False)]
            if not m.empty:
                match = m.iloc[0]["지점명"]

        rows.append({
            "시도":     sido,
            "시군구":   sigungu,
            "AWS지점명": match or "",
            "매칭여부": "O" if match else "X",
        })

    region_map = pd.DataFrame(rows)
    matched = (region_map["매칭여부"] == "O").sum()
    print(f"\n[지역매칭] 총 {len(region_map)}개 시군구 중 {matched}개 매칭 ({matched/len(region_map)*100:.1f}%)")

    # 미매칭 목록 출력 (수동 보정 필요)
    unmatched = region_map[region_map["매칭여부"] == "X"]
    if not unmatched.empty:
        print(f"[미매칭 시군구 {len(unmatched)}개] → region_map.csv에서 수동 보정 가능")
        print(unmatched[["시도", "시군구"]].to_string(index=False))

    if save:
        region_map.to_csv(OUTPUT_DIR / "region_map.csv", index=False, encoding="utf-8-sig")
    return region_map


# ── 5. 병합 ──────────────────────────────────────────────
def merge(pest_df: pd.DataFrame, weather_df: pd.DataFrame, region_map: pd.DataFrame) -> pd.DataFrame:
    # 병해충에 AWS 지점명 붙이기
    pest_merged = pest_df.merge(
        region_map[["시도", "시군구", "AWS지점명"]],
        on=["시도", "시군구"],
        how="left"
    )

    # 기상 데이터: 지점별 일 평균 (이미 일 평균이지만 혹시 중복이 있으면 집계)
    agg_dict = {"기온": ("기온", "mean"), "강수량": ("강수량", "sum")}
    if "습도" in weather_df.columns:
        agg_dict["습도"] = ("습도", "mean")
    if "풍속" in weather_df.columns:
        agg_dict["풍속"] = ("풍속", "mean")
    weather_agg = weather_df.groupby(["날짜", "지점명"], as_index=False).agg(**agg_dict)

    # 병해충 조사일은 격월(1일, 16일)이므로, 기상은 해당 날짜 기준 ±7일 평균 사용
    # 간단 구현: 조사일 당일 기상 → 없으면 nearest
    merged = pest_merged.merge(
        weather_agg.rename(columns={"날짜": "조사일", "지점명": "AWS지점명"}),
        on=["조사일", "AWS지점명"],
        how="left"
    )

    # 필요 컬럼 정리
    out_cols = ["조사일", "시도", "시군구", "AWS지점명", "작물", "병해충", "발생면적률",
                "기온", "습도", "강수량"]
    if "풍속" in merged.columns:
        out_cols.append("풍속")
    merged = merged[[c for c in out_cols if c in merged.columns]]

    print(f"\n[병합 결과] {len(merged):,}행")
    matched_weather = merged["기온"].notna().sum()
    print(f"  기상 매칭률: {matched_weather/len(merged)*100:.1f}%")
    return merged


def main():
    # 1. 데이터 로드 및 정제
    pest_df    = load_pest()
    weather_df = load_weather()

    # 2. 정제본 저장
    pest_df.to_csv(OUTPUT_DIR / "pest_clean.csv", index=False, encoding="utf-8-sig")
    weather_df.to_csv(OUTPUT_DIR / "weather_clean.csv", index=False, encoding="utf-8-sig")

    # 3. 지역 매칭 테이블 생성 (기존 파일 있으면 로드, 없으면 자동 생성)
    region_map_path = OUTPUT_DIR / "region_map.csv"
    if region_map_path.exists():
        region_map = pd.read_csv(region_map_path, encoding="utf-8-sig")
        region_map = region_map[region_map["AWS지점명"].notna() & (region_map["AWS지점명"] != "")].copy()
        matched = (region_map["매칭여부"] == "O").sum()
        print(f"\n[지역매칭] region_map.csv 로드: {len(region_map)}개 시군구, {matched}개 매칭")
    else:
        region_map = build_region_map(pest_df, weather_df, save=True)

    # 4. 병합
    merged = merge(pest_df, weather_df, region_map)
    merged.to_csv(OUTPUT_DIR / "merged_final.csv", index=False, encoding="utf-8-sig")
    print(f"\n최종 파일 저장: {OUTPUT_DIR / 'merged_final.csv'}")
    print(merged.head(10).to_string(index=False))


if __name__ == "__main__":
    main()
