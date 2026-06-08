"""
KMA 기상자료개방포털에서 수동 다운로드한 CSV 파일 처리 스크립트

[수동 다운로드 방법]
1. https://data.kma.go.kr/data/grnd/selectAwsRltmList.do?pgmNo=56 접속
2. 조회 조건:
   - 자료 형태: 일
   - 지점: 전국 (전체 선택)
   - 기간: 2018.06.01 ~ 2025.09.30 (일 자료는 최대 10년)
3. CSV 다운로드 → data/weather/ 폴더에 저장
4. 이 스크립트 실행

[KMA OpenAPI 이용 시]
02_collect_weather.py 상단의 AUTH_KEY에 인증키 입력 후 실행
인증키 발급: https://apihub.kma.go.kr → 회원가입 → 지상/AWS/일자료 신청 (무료)

출력: data/weather/aws_daily_all.csv
"""
import pandas as pd
import glob
from pathlib import Path

INPUT_DIR  = Path("data/weather")
OUTPUT_DIR = Path("data/weather")

# KMA CSV 다운로드 파일의 표준 컬럼명 (버전에 따라 다를 수 있음)
RENAME_MAP = {
    "일시":   "날짜",
    "지점":   "지점번호",
    "지점명": "지점명",
    "평균기온(°C)":   "기온",
    "평균 기온(°C)":  "기온",
    "평균기온":       "기온",
    "평균상대습도(%)": "습도",
    "평균 상대습도(%)":"습도",
    "평균상대습도":    "습도",
    "일강수량(mm)":   "강수량",
    "강수량(mm)":     "강수량",
    "일 강수량(mm)":  "강수량",
    "평균풍속(m/s)":  "풍속",
    "평균 풍속(m/s)": "풍속",
}

TARGET_MONTHS = {6, 7, 8, 9}


def process_file(filepath: str):
    try:
        # KMA CSV는 보통 첫 줄이 설명/빈줄
        for skip in [0, 1, 2, 3]:
            try:
                df = pd.read_csv(filepath, encoding="utf-8-sig", skiprows=skip)
                if len(df.columns) >= 3 and len(df) > 0:
                    break
            except Exception:
                try:
                    df = pd.read_csv(filepath, encoding="cp949", skiprows=skip)
                    if len(df.columns) >= 3 and len(df) > 0:
                        break
                except Exception:
                    continue

        df = df.rename(columns=RENAME_MAP)
        return df
    except Exception as e:
        print(f"  처리 실패: {filepath} - {e}")
        return None


def main():
    files = sorted(glob.glob(str(INPUT_DIR / "*.csv")))
    if not files:
        print(f"[안내] {INPUT_DIR}/ 폴더에 KMA 다운로드 CSV 파일을 넣고 다시 실행하세요.")
        print("  다운로드: https://data.kma.go.kr/data/grnd/selectAwsRltmList.do?pgmNo=56")
        return

    frames = []
    for f in files:
        if "aws_daily_all" in f:
            continue
        print(f"처리 중: {f}")
        df = process_file(f)
        if df is not None:
            frames.append(df)

    if not frames:
        print("처리된 파일이 없습니다.")
        return

    df_all = pd.concat(frames, ignore_index=True)

    # 필수 컬럼 확인
    needed = ["날짜", "지점명", "기온", "습도", "강수량"]
    missing = [c for c in needed if c not in df_all.columns]
    if missing:
        print(f"[경고] 컬럼 없음: {missing}")
        print(f"  현재 컬럼: {list(df_all.columns)}")

    # 날짜 형식 통일
    if "날짜" in df_all.columns:
        df_all["날짜"] = pd.to_datetime(df_all["날짜"], errors="coerce").dt.strftime("%Y-%m-%d")
        df_all = df_all.dropna(subset=["날짜"])

    # 6~9월 필터
    if "날짜" in df_all.columns:
        df_all = df_all[pd.to_datetime(df_all["날짜"]).dt.month.isin(TARGET_MONTHS)].copy()

    # 강수량 결측 → 0
    if "강수량" in df_all.columns:
        df_all["강수량"] = pd.to_numeric(df_all["강수량"], errors="coerce").fillna(0)

    # 수치 변환
    for col in ["기온", "습도", "풍속"]:
        if col in df_all.columns:
            df_all[col] = pd.to_numeric(df_all[col], errors="coerce")

    out = OUTPUT_DIR / "aws_daily_all.csv"
    df_all.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"\n완료: {len(df_all):,}건 → {out}")
    if "날짜" in df_all.columns:
        print(f"기간: {df_all['날짜'].min()} ~ {df_all['날짜'].max()}")
    if "지점명" in df_all.columns:
        print(f"지점 수: {df_all['지점명'].nunique()}개")


if __name__ == "__main__":
    main()
