"""
io_handler.py — 파일 탐색, 읽기, 쓰기 (원본 파일 이름은 바꾸지 않음)
"""
import os
import re
import pandas as pd


# ──────────────────────────────────────────────
#  파일 이름으로 AMS 판별
# ──────────────────────────────────────────────
# 이름에 AMS 가 단어로 들어 있으면 AMS 파일로 봄 — AMS_log.csv, 260311_AMS.dat, ams-2.csv, TestAMS2.csv
# (streams·programs·DREAMS 처럼 다른 단어 속의 ams 는 제외)
AMS_NAME_RX = re.compile(r"(?<![A-Za-z])[Aa][Mm][Ss]|(?<=[a-z])AMS")
AMS_NAME_EXTS = (".csv", ".tsv", ".txt", ".dat")


def ams_by_name(filename: str) -> bool:
    stem, ext = os.path.splitext(os.path.basename(str(filename)))
    return ext.lower() in AMS_NAME_EXTS and bool(AMS_NAME_RX.search(stem))


# ──────────────────────────────────────────────
#  파일 탐색
# ──────────────────────────────────────────────
def find_files(data_path: str) -> dict:
    """
    data_path 안의 AMS / BlackRose / MX100 파일 경로 리스트를 반환한다 (파일 이름은 바꾸지 않음).
      AMS   = 이름에 AMS 가 들어간 .csv (예전 *_ams.csv 포함)
      BR    = 나머지 .csv
      MX100 = .xls / .xlsx
    결과 파일(_merged·_calc·_formula·_result)은 제외.
    Returns:
        {"ams": [...], "br": [...], "mx100": [...]}
    """
    gen = ("merged", "calc", "formula", "result", ".cache")
    names = sorted(f for f in os.listdir(data_path)
                   if os.path.isfile(os.path.join(data_path, f)) and not any(t in f.lower() for t in gen))
    full = lambda f: os.path.join(data_path, f)
    ams = [f for f in names if f.lower().endswith(".csv") and (ams_by_name(f) or "_ams" in f.lower())]
    return {
        "ams":   [full(f) for f in ams],
        "br":    [full(f) for f in names if f.lower().endswith(".csv") and f not in ams],
        "mx100": [full(f) for f in names if f.lower().endswith((".xls", ".xlsx"))],
    }


# ──────────────────────────────────────────────
#  파일 읽기
# ──────────────────────────────────────────────
def read_blackrose(filepath: str) -> pd.DataFrame:
    """BlackRose CSV 읽기 (cp949 / utf-8 자동 시도)."""
    for enc in ("cp949", "utf-8"):
        try:
            df = pd.read_csv(filepath, encoding=enc, skiprows=[0])
            df.columns = [c.strip() for c in df.columns]
            return df
        except UnicodeDecodeError:
            continue
    raise ValueError(f"BlackRose 파일 인코딩 인식 실패: {filepath}")


def read_ams(filepath: str) -> pd.DataFrame:
    """AMS CSV 읽기."""
    df = pd.read_csv(filepath, encoding="utf-8", skiprows=[0])
    df.columns = [c.strip() for c in df.columns]
    return df


def read_mx100_single_header(filepath: str) -> pd.DataFrame:
    """MX100 Excel 읽기 (단일 헤더)."""
    return pd.read_excel(filepath, skiprows=24, header=0)


def read_mx100_dual_header(filepath: str) -> pd.DataFrame:
    """
    MX100 Excel 읽기 (이중 헤더).
    윗줄이 Unnamed이면 아랫줄(Date/Time)을 사용하고,
    Date+Time 열을 결합하여 단일 Time 열로 변환한다.
    """
    df = pd.read_excel(filepath, skiprows=24, header=[0, 1])

    new_columns = []
    for col in df.columns:
        if "Unnamed" in str(col[0]):
            new_columns.append(col[1])
        else:
            new_columns.append(col[0])
    df.columns = new_columns

    if "Date" in df.columns and "Time" in df.columns:
        df["Time"] = df["Date"].astype(str) + " " + df["Time"].astype(str)
        df.drop(columns=["Date"], inplace=True, errors="ignore")

    return df


def read_source_files(
    ams_path: str | None,
    br_path: str | None,
    mx100_path: str | None,
    data_time: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    data_time 에 맞춰 필요한 파일만 읽고, 나머지는 빈 DataFrame 을 반환한다.
    """
    df_ams = pd.DataFrame()
    df_br  = pd.DataFrame()
    df_mx  = pd.DataFrame()

    if data_time == "BR":
        if not br_path:
            raise FileNotFoundError("BlackRose 파일이 없습니다.")
        df_br = read_blackrose(br_path)
        if mx100_path:
            df_mx = read_mx100_single_header(mx100_path)

    elif data_time == "AMS":
        if not ams_path:
            raise FileNotFoundError("AMS 파일이 없습니다.")
        df_ams = read_ams(ams_path)

    elif data_time == "MX100":
        if not mx100_path:
            raise FileNotFoundError("MX100 파일이 없습니다.")
        df_mx = read_mx100_dual_header(mx100_path)

    return df_ams, df_br, df_mx


# ──────────────────────────────────────────────
#  파일 저장
# ──────────────────────────────────────────────
def save_merged(
    df: pd.DataFrame,
    data_path: str,
    case_name: str,
    numbering: int,
) -> str:
    """병합 결과를 CSV로 저장하고 저장 경로를 반환한다.
    이름 = 케이스(폴더) 이름 그대로 + _n_merged.csv (예전처럼 앞 9칸만 쓰면 비슷한 이름의 폴더끼리 덮어씀)."""
    out_path = os.path.join(data_path, f"{case_name}_{numbering}_merged.csv")
    df.to_csv(out_path, index=False)
    return out_path
