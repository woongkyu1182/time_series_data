"""
병해충 raw 데이터 → 최종 정제 CSV 생성
출력: data/pest_clean.csv
컬럼: 조사일, 시도, 시군구, 작물, 병해충, 발생면적률
"""
import pandas as pd
from pathlib import Path

df = pd.read_csv("data/pest/pest_raw.csv", encoding="utf-8-sig")

# 날짜 형식 통일
df["조사일"] = pd.to_datetime(df["조사일"]).dt.strftime("%Y-%m-%d")

# 시도 최종 정규화 (혹시 남아있는 전체 표기 제거)
df = df[df["시군구"] != "전체"].copy()

# 발생면적률 0~100 범위 필터
df = df[df["발생면적률"].between(0, 100)].copy()

# 중복 제거 (같은 날짜/지역/작물/병해충의 동일 지표 중복 방지)
df = df.drop_duplicates(subset=["조사일", "시도", "시군구", "작물", "병해충", "지표"])

# 최종 컬럼 선택
out = df[["조사일", "시도", "시군구", "작물", "병해충", "발생면적률"]].sort_values(
    ["조사일", "시도", "시군구", "작물"]
)

Path("data/merged").mkdir(parents=True, exist_ok=True)
out.to_csv("data/merged/pest_clean.csv", index=False, encoding="utf-8-sig")

print(f"pest_clean.csv 생성 완료")
print(f"  총 레코드: {len(out):,}건")
print(f"  기간: {out['조사일'].min()} ~ {out['조사일'].max()}")
print(f"  작물: {sorted(out['작물'].unique())}")
print(f"  시군구 수: {out['시군구'].nunique()}개")
print(f"\n샘플 (발생면적률 > 0):")
print(out[out["발생면적률"] > 0].head(10).to_string(index=False))
