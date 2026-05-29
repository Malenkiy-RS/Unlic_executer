import pandas as pd
import numpy as np
from pathlib import Path
from logger import logger


# --- Required columns ---
BASE_REQUIRED_COLS = ["Адреса будинку", "№ квартири", "УнНомерОсобРах"]
LIST_REQUIRED_COLS = ["number", "house_number", "street"]


# ─────────────────────────────────────────────
# Step 1 helpers
# ─────────────────────────────────────────────

def load_excel(path: str) -> pd.DataFrame:
    return pd.read_excel(path)


def validate_base(df: pd.DataFrame) -> list[str]:
    missing = [c for c in BASE_REQUIRED_COLS if c not in df.columns]
    return missing


def validate_list(df: pd.DataFrame) -> list[str]:
    missing = [c for c in LIST_REQUIRED_COLS if c not in df.columns]
    return missing


# ─────────────────────────────────────────────
# Step 2 helpers
# ─────────────────────────────────────────────

def get_unique_streets_base(base_path: str) -> list[str]:
    df = load_excel(base_path)
    return sorted(df["Адреса будинку"].dropna().unique().tolist())


def get_unique_streets_list(list_path: str) -> list[str]:
    df = load_excel(list_path)
    return sorted(df["street"].dropna().unique().tolist())


def rename_street_in_base(base_path: str, old_value: str, new_value: str):
    df = load_excel(base_path)
    df["Адреса будинку"] = df["Адреса будинку"].replace(old_value, new_value)
    df.to_excel(base_path, index=False)


def rename_street_in_list(list_path: str, old_value: str, new_value: str):
    df = load_excel(list_path)
    df["street"] = df["street"].replace(old_value, new_value)
    df.to_excel(list_path, index=False)


# ─────────────────────────────────────────────
# Step 3 – merge logic (from original script)
# ─────────────────────────────────────────────

def _space_deleter(data) -> str:
    data = str(data)
    while True:
        if len(data) > 1:
            if data[0] == " ":
                data = data[1:]
            elif data[-1] == " ":
                data = data[:-1]
            else:
                return data
        else:
            return data


def _address_splitter(data: str) -> list[str]:
    if "пр-т," in data:
        parts = data.split("пр-т,")
    elif "вул.," in data:
        parts = data.split("вул.,")
    elif data[:4] == "вул.":
        mid = data.split("вул.")
        parts = [mid[1], mid[0]]
    else:
        parts = [data, ""]
    return parts


def _build_base_df(base_path: str) -> pd.DataFrame:
    df = pd.read_excel(base_path)
    df = df.dropna(subset=["Адреса будинку"])
    df = df.dropna(subset=["УнНомерОсобРах"])
    """try:
        df["УнНомерОсобРах"] = df["УнНомерОсобРах"].astype(int)
    except (ValueError, TypeError):
        raise ValueError("Колонка 'УнНомерОсобРах' в базі (де знаходиться Unlic) містить текст, а має бути числом")"""
    
    df = df[["Адреса будинку", "№ квартири", "УнНомерОсобРах", "Код_С"]].copy() \
        if "Код_С" in df.columns else df[["Адреса будинку", "№ квартири", "УнНомерОсобРах"]].copy()

    if "Код_С" not in df.columns:
        df["Код_С"] = np.nan

    df.columns = ["base_adress", "flat", "unlic", "Код_С"]

    df["flat"] = df["flat"].replace(np.nan, 0)
    df["flat"] = (
    df["flat"]
    .apply(lambda x: 0 if isinstance(x, str) else x)
    .astype(int)
)
    df["street"] = df["base_adress"].apply(lambda x: _address_splitter(x)[0])
    df["house_n"] = df["base_adress"].apply(
        lambda x: _address_splitter(x)[1].replace("-", "").lower()
    )

    for c in df.columns:
        df[c] = df[c].apply(_space_deleter)

    df["adress_code"] = (
        df["street"] + ":" + df["house_n"].astype(str) + ":" + df["flat"].astype(str)
    )
    df["adress_code"] = df["adress_code"].apply(
        lambda x: x.lower().replace(" ", "")
    )

    df = df.drop_duplicates()
    df = df.drop_duplicates(subset="adress_code", keep="first")

    for c in df.columns:
        df[c] = df[c].apply(lambda x: str(x).lower())
    logger.log(f"base df:\n{df.sample(5)}")
    return df


def _build_list_df(list_path: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    df_final = pd.read_excel(list_path)
    df = df_final.copy()

    df["number"] = df["number"].replace(np.nan, 0)
    df["number"] = (
    df["number"]
    .apply(lambda x: 0 if isinstance(x, str) else x)
    .astype(int)
)
    df = df[["number", "house_number", "street"]].copy()
    df.columns = ["flat", "house_n", "street"]

    df["street"] = df["street"].apply(
        lambda x: x.replace("вул.", "")
        .replace("просп.", "")
        .replace("пров.", "")
        .replace("пр-т,", "")
        .lower()
    )
    df["house_n"] = df["house_n"].apply(lambda x: str(x).replace("-", "").lower())

    for c in df.columns:
        df[c] = df[c].apply(lambda x: str(x).lower().replace(" ", ""))

    df["adress_code"] = df["street"] + ":" + df["house_n"] + ":" + df["flat"]
    logger.log(f"list df:\n{df.sample(5)}")
    return df, df_final


def check_street_mismatches(base_path: str, list_path: str) -> dict:
    df_base = _build_base_df(base_path)
    df_list, _ = _build_list_df(list_path)

    find_for_streets = set(df_list["street"].unique())
    find_in_streets = set(df_base["street"].unique())

    not_in_base = sorted(find_for_streets - find_in_streets)
    not_in_list = sorted(find_in_streets - find_for_streets)

    return {"not_in_base": not_in_base, "not_in_list": not_in_list}


def run_merge(base_path: str, list_path: str, output_dir: str) -> tuple[bool, str, pd.DataFrame | None]:
    """
    Returns (success, message, result_df)
    """
    try:
        df_base = _build_base_df(base_path)
        df_list, df_final = _build_list_df(list_path)

        df_result = pd.merge(df_list, df_base, how="left", on="adress_code")

        df_final["unlic"] = df_result["unlic"].values
        if "Код_С" in df_result.columns:
            df_final["Код_С"] = df_result["Код_С"].values

        out_name = Path(list_path).stem
        out_path = str(Path(output_dir) / f"render_{out_name}.xlsx")
        df_final.to_excel(out_path, index=False)

        return True, out_path, df_final

    except Exception as e:
        return False, str(e), None
