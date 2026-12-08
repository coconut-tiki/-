# -*- coding: utf-8 -*-
"""
Solar cell data cleaning script (standalone version)
====================================================

Usage:
    1. Modify the DATE variable below to the experiment date (e.g. 5.29)
    2. Run: python data_cleaner.py

Features:
    - Box mode: ALL.csv -> box/all_basic_clean.csv
    - 0529-IV.csv -> JV clean (0529-IV_jv.csv)
    - EQE data cleaning (txt folder -> all_eqe.csv)

Output:
    data/clean-data/IV{date}/   0529-IV_jv.csv
    data/clean-data/IV{date}/box/all_basic_clean.csv
    data/clean-data/EQE{date}/  all_eqe.csv
"""
import os
import re
from io import StringIO
from typing import List, Tuple

import pandas as pd


# ============================================================

# ============================================================
DATE = "1.1"                 # Set the experiment date, format "M.DD" or "MM.DD"
# ============================================================


_mon, _day = (DATE.replace(".", " ").split() + ["", ""])[:2]
DATE_NODOT = f"{int(_mon):02d}{int(_day):02d}"  # "5.29" -> "0529"
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_ROOT = os.path.join(PROJECT_ROOT, "data")

INPUT_IV_ALL_FILE = os.path.join(DATA_ROOT, "original-data", "I-V", f"IV{DATE}", f"{DATE_NODOT}-ALL.csv")
INPUT_IV_JV_FILE = os.path.join(DATA_ROOT, "original-data", "I-V", f"IV{DATE}", f"{DATE_NODOT}-IV.csv")
INPUT_EQE_DIR = os.path.join(DATA_ROOT, "original-data", "EQE", f"EQE{DATE}")
OUTPUT_ROOT = os.path.join(DATA_ROOT, "clean-data")
OUTPUT_IV_DIR = os.path.join(OUTPUT_ROOT, f"IV{DATE}")
OUTPUT_EQE_DIR = os.path.join(OUTPUT_ROOT, f"EQE{DATE}")

DEVICE_KEY_COLUMN = "Name"
PCE_CANDIDATES = ["PCE (%)", "Efficiency (%)"]
BOX_OUTPUT_COLUMNS = [
    "Name",
    "Voc (V)",
    "Jsc (mA/cm^2)",
    "FF (%)",
    "PCE (%)",
    "Rs (ohm)",
    "Rsh (ohm)",
]


# ============================================================

# ============================================================

def read_text_lines(path: str) -> List[str]:

    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.readlines()
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError(f"Cannot read file with utf-8/gbk: {path}")


# ============================================================

# ============================================================

def find_separator_row(lines: List[str]) -> int:

    for i, line in enumerate(lines):
        if line.strip().startswith("=========="):
            return i



def standardize_basic_columns(df: pd.DataFrame) -> pd.DataFrame:

    df = df.copy()
    df = df.dropna(axis=1, how="all").dropna(axis=0, how="all")

    rename_map = {
        "Efficiency (%)": "PCE (%)",
        "Fill Factor (%)": "FF (%)",
    }
    df = df.rename(columns=rename_map)

    if "PCE (%)" not in df.columns:
        raise ValueError(f"No PCE column in basic params table. Columns: {list(df.columns)}")
    if "Name" not in df.columns:
        raise ValueError(f"No Name column in basic params table, cannot establish basic-JV correspondence.")

    numeric_cols = [
        "Isc (mA)", "Voc (V)", "Pmax (mW)", "Imax (mA)", "Vmax (V)",
        "PCE (%)", "FF (%)", "Jsc (mA/cm^2)", "Jmax (mA/cm^2)",
        "Area (cm^2)", "Rs (ohm)", "Rsh (ohm)"
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df.insert(0, "Original_No", range(1, len(df) + 1))
    df["Device_Name"] = df["Name"].astype(str)

    parts = df["Device_Name"].apply(parse_three_digit_name)
    df["Big_Substrate_ID"] = parts.apply(lambda x: x[0])
    df["Small_Piece_ID"] = parts.apply(lambda x: x[1])
    df["Site_ID"] = parts.apply(lambda x: x[2])

    return df


def parse_three_digit_name(name: str) -> Tuple[str, str, str]:

    s = str(name).strip()
    m = re.match(r"^(\d{3,})", s)
    if not m:
        return "", "", ""
    digits = m.group(1)
    big = digits[0]
    small = digits[1] if len(digits) >= 2 else ""
    site = digits[2:] if len(digits) >= 3 else ""
    return big, small, site


def natural_name_sort_value(name: str) -> str:
    """Return a sortable value that treats digit groups in Name as numbers."""
    s = str(name).strip().lower()
    return re.sub(r"\d+", lambda m: f"{int(m.group()):012d}", s)


def device_name_sort_value(name: str) -> str:
    """Sort by the device name inside parentheses when a channel label includes one."""
    s = str(name).strip()
    m = re.search(r"^single-channel\s+\d+\s+\((.+)\)\s*$", s, flags=re.IGNORECASE)
    device_name = m.group(1) if m else s
    return natural_name_sort_value(device_name)


def sort_by_name(df: pd.DataFrame) -> pd.DataFrame:
    if DEVICE_KEY_COLUMN not in df.columns:
        raise ValueError(f"Cannot find {DEVICE_KEY_COLUMN} column for sorting.")
    sort_key_col = "_Name_Sort_Key"
    sorted_df = df.copy()
    sorted_df[sort_key_col] = sorted_df[DEVICE_KEY_COLUMN].apply(device_name_sort_value)
    sorted_df = sorted_df.sort_values(
        by=[sort_key_col, "Original_No"],
        kind="stable",
    ).drop(columns=[sort_key_col])
    return sorted_df.reset_index(drop=True)


def select_box_output_columns(df: pd.DataFrame) -> pd.DataFrame:
    missing = [col for col in BOX_OUTPUT_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Box output is missing required columns: {missing}")
    return df[BOX_OUTPUT_COLUMNS].copy()


def print_jv_channel_summary(df: pd.DataFrame) -> None:
    summary = df[["Clean_No", "Name"]].rename(columns={
        "Clean_No": "JV_Channel",
    })
    print(summary.to_string(index=False))


def read_all_csv(input_file: str) -> Tuple[pd.DataFrame, pd.DataFrame]:

    lines = read_text_lines(input_file)
    sep_idx = find_separator_row(lines)

    jv_text = "".join(lines[:sep_idx])
    basic_text = "".join(lines[sep_idx + 1:])

    jv_raw = pd.read_csv(StringIO(jv_text), header=None)
    basic_raw = pd.read_csv(StringIO(basic_text), header=0)
    basic_raw = standardize_basic_columns(basic_raw)

    return jv_raw, basic_raw


def detect_jv_blocks(jv_df: pd.DataFrame) -> List[Tuple[int, int]]:
    """Detect J-V data blocks. Returns [(Original_No, start_col), ...]."""
    blocks = []
    header = jv_df.iloc[0].astype(str).tolist()

    for col_idx, value in enumerate(header):
        value_str = "" if pd.isna(value) else str(value).strip()
        if value_str == "No.":
            try:
                no = int(float(str(jv_df.iloc[0, col_idx + 1]).strip()))
            except Exception:
                no = len(blocks) + 1
            blocks.append((no, col_idx))

    return blocks


def build_clean_jv(jv_raw: pd.DataFrame, selected_original_nos: List[int]) -> pd.DataFrame:

    blocks = detect_jv_blocks(jv_raw)
    block_map = {no: start_col for no, start_col in blocks}

    selected_blocks = []
    for clean_no, original_no in enumerate(selected_original_nos, start=1):
        if original_no not in block_map:

            continue
        start_col = block_map[original_no]
        end_col = start_col + 6
        block = jv_raw.iloc[:, start_col:end_col].copy().astype("object")
        if block.shape[1] >= 2:
            block.iloc[0, 1] = str(clean_no)
        for r in range(min(10, block.shape[0])):
            if str(block.iloc[r, 0]).strip() == "Name":
                old_name = str(block.iloc[r, 1])
                block.iloc[r, 1] = re.sub(r"single-channel\s+\d+", f"single-channel {clean_no}", old_name)
                break
        selected_blocks.append(block)

    if not selected_blocks:
        raise ValueError("No J-V column blocks to output, check if basic and J-V correspond one-to-one.")
    return pd.concat(selected_blocks, axis=1)


def clean_for_jv(jv_raw: pd.DataFrame, basic_raw: pd.DataFrame) -> Tuple[
    pd.DataFrame, pd.DataFrame, pd.DataFrame]:

    df = basic_raw.copy()
    if DEVICE_KEY_COLUMN not in df.columns:
        raise ValueError(f"Cannot find DEVICE_KEY_COLUMN={DEVICE_KEY_COLUMN}")

    ranking = df.sort_values(
        by=[DEVICE_KEY_COLUMN, "PCE (%)", "Original_No"],
        ascending=[True, False, True]
    )
    selected_idx = ranking.groupby(DEVICE_KEY_COLUMN, as_index=False).head(1).index

    df["Selected"] = df.index.isin(selected_idx)
    df["Best_PCE_for_Device"] = df.groupby(DEVICE_KEY_COLUMN)["PCE (%)"].transform("max")
    df["Duplicate_Count"] = df.groupby(DEVICE_KEY_COLUMN)[DEVICE_KEY_COLUMN].transform("count")
    df["Selection_Mode"] = "jv_best_pce_per_name"

    selected = sort_by_name(df[df["Selected"]])
    selected.insert(1, "Clean_No", range(1, len(selected) + 1))

    selected_original_nos = selected["Original_No"].astype(int).tolist()
    jv_clean = build_clean_jv(jv_raw, selected_original_nos)

    report = df.sort_values(["Device_Name", "Original_No"]).copy()
    return jv_clean, selected, report


def clean_for_box(jv_raw: pd.DataFrame, basic_raw: pd.DataFrame) -> Tuple[
    pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Box mode: keep all basic data, no PCE dedup."""
    selected = sort_by_name(basic_raw)
    selected.insert(1, "Clean_No", range(1, len(selected) + 1))
    selected["Selected"] = True
    selected["Selection_Mode"] = "box_keep_all_basic_records"
    selected["Best_PCE_for_Device"] = selected.groupby("Device_Name")["PCE (%)"].transform("max")
    selected["Duplicate_Count"] = selected.groupby("Device_Name")["Device_Name"].transform("count")

    selected_original_nos = selected["Original_No"].astype(int).tolist()
    jv_clean = build_clean_jv(jv_raw, selected_original_nos)

    box_output = select_box_output_columns(selected)
    return jv_clean, box_output, box_output.copy()


def run_iv_cleaning(input_all_file: str, input_iv_file: str, output_dir: str) -> None:
    """Clean ALL basic parameters, then clean JV data when an IV file exists."""

    os.makedirs(output_dir, exist_ok=True)

    print("\n" + "=" * 70)
    print(f"I-V Cleaning")
    print(f"  Box input: {input_all_file}")
    print(f"  JV input : {input_iv_file}")
    print(f"  Output: {output_dir}")
    print("=" * 70)


    _, basic_raw = read_all_csv(input_all_file)
    print(f"  Original basic rows: {len(basic_raw)}")

    base_name = os.path.splitext(os.path.basename(input_all_file))[0]  # 0529-ALL
    clean_base_name = base_name.replace("-", "-clean-")  # 0529-clean-ALL
    # --- Box mode: ALL.csv -> box/all_basic_clean.csv ---
    print(f"\n[1] Box clean: {os.path.basename(input_all_file)} -> box/{clean_base_name}.csv")
    basic_clean_box = sort_by_name(basic_raw)
    basic_clean_box.insert(1, "Clean_No", range(1, len(basic_clean_box) + 1))
    basic_clean_box["Selected"] = True
    basic_clean_box["Selection_Mode"] = "box_keep_all_basic_records"
    basic_clean_box["Best_PCE_for_Device"] = basic_clean_box.groupby(
        "Device_Name")["PCE (%)"].transform("max")
    basic_clean_box["Duplicate_Count"] = basic_clean_box.groupby(
        "Device_Name")["Device_Name"].transform("count")

    box_dir = os.path.join(output_dir, "box")
    os.makedirs(box_dir, exist_ok=True)
    box_output = select_box_output_columns(basic_clean_box)
    box_output_path = os.path.join(box_dir, f"{clean_base_name}.csv")
    box_output.to_csv(box_output_path, index=False)
    print(f"  Box output: {len(box_output)} rows")
    print(f"  Saved: {box_output_path}")

    if not os.path.exists(input_iv_file):
        print(f"\n[Warning] IV file not found; ALL box cleaning is complete, skipping JV cleaning: {input_iv_file}")
        return

    print(f"\n[2] JV clean: {os.path.basename(input_iv_file)} -> {os.path.splitext(os.path.basename(input_iv_file))[0].replace("-", "-clean-")}.csv")
    iv_lines = read_text_lines(input_iv_file)
    jv_raw_iv = pd.read_csv(StringIO("".join(iv_lines)), header=None)

    iv_blocks = detect_jv_blocks(jv_raw_iv)
    print(f"  IV J-V detected blocks: {len(iv_blocks)}")



    iv_names = []
    for _, start_col in iv_blocks:
        for r in range(min(10, jv_raw_iv.shape[0])):
            if str(jv_raw_iv.iloc[r, start_col]).strip() == "Name":
                raw_name = str(jv_raw_iv.iloc[r, start_col + 1])

                m = re.search(r"\((.+)\)\s*$", raw_name)
                device_name = m.group(1) if m else raw_name
                iv_names.append(device_name)
                break


    basic_filtered = sort_by_name(basic_raw[basic_raw["Device_Name"].isin(iv_names)])
    basic_filtered["Clean_No"] = range(1, len(basic_filtered) + 1)
    print(f"  basic matched {len(basic_filtered)} records")


    jv_raw_all, _ = read_all_csv(input_all_file)
    selected_original_nos = basic_filtered["Original_No"].astype(int).tolist()
    jv_clean = build_clean_jv(jv_raw_all, selected_original_nos)
    iv_base_name = os.path.splitext(os.path.basename(input_iv_file))[0]
    jv_clean_path = os.path.join(output_dir, f"{iv_base_name.replace("-", "-clean-")}.csv")
    jv_clean.to_csv(jv_clean_path, index=False, header=False)
    print(f"  JV output: {len(basic_filtered)}")
    print_jv_channel_summary(basic_filtered)

# ============================================================

# ============================================================

def split_eqe_fields(line: str) -> List[str]:

    line = line.strip()
    if "\t" in line:
        return [x.strip() for x in line.split("\t") if x.strip()]
    return [x.strip() for x in re.split(r"\s{2,}|\s+", line) if x.strip()]


def parse_eqe_txt_file(path: str, channel_no: int) -> pd.DataFrame:

    lines = read_text_lines(path)
    header_idx = None

    for idx, line in enumerate(lines):
        lower = line.lower()
        if "lambda" in lower and "eqe" in lower:
            header_idx = idx
            break

    if header_idx is None:
        raise ValueError(f"Lambda/EQE header not found: {path}")

    rows = []
    source_file = os.path.basename(path)
    source_name = os.path.splitext(source_file)[0]

    for line in lines[header_idx + 1:]:
        fields = split_eqe_fields(line)
        if len(fields) < 2:
            continue
        try:
            wavelength = float(fields[0])
            eqe = float(fields[1])
        except ValueError:
            continue

        row = {
            "EQE_Channel": channel_no,
            "Source_File": source_file,
            "Source_Name": source_name,
            "Wavelength (nm)": wavelength,
            "EQE (%)": eqe,
        }
        if len(fields) >= 3:
            try:
                row["SR (A/W)"] = float(fields[2])
            except ValueError:
                row["SR (A/W)"] = pd.NA
        if len(fields) >= 4:
            try:
                row["Jsc (mA/cm^2)"] = float(fields[3])
            except ValueError:
                row["Jsc (mA/cm^2)"] = pd.NA
        rows.append(row)

    if not rows:
        raise ValueError(f"No valid EQE data read: {path}")

    df = pd.DataFrame(rows)
    for col in ["SR (A/W)", "Jsc (mA/cm^2)"]:
        if col not in df.columns:
            df[col] = pd.NA
    return df


def find_eqe_txt_files(eqe_dir: str) -> List[str]:

    eqe_dir = os.path.abspath(os.path.expanduser(eqe_dir))
    if not os.path.isdir(eqe_dir):
        raise NotADirectoryError(f"EQE path is not a directory: {eqe_dir}")
    files = [
        os.path.join(eqe_dir, name)
        for name in os.listdir(eqe_dir)
        if name.lower().endswith(".txt") and not name.startswith(".")
    ]
    if not files:
        raise FileNotFoundError(f"No txt files in EQE folder: {eqe_dir}")
    return sorted(
        files,
        key=lambda path: natural_name_sort_value(os.path.splitext(os.path.basename(path))[0])
    )


def run_eqe_cleaning(input_dir: str, output_dir: str) -> None:

    if not os.path.isdir(input_dir):

        return

    os.makedirs(output_dir, exist_ok=True)

    print("\n" + "=" * 70)
    print(f"EQE Cleaning")
    print(f"  Input: {input_dir}")
    print(f"  Output: {output_dir}")
    print("=" * 70)

    eqe_files = find_eqe_txt_files(input_dir)
    print(f"  Found {len(eqe_files)} txt files")

    frames = []
    for channel_no, path in enumerate(eqe_files, start=1):
        frames.append(parse_eqe_txt_file(path, channel_no))

    all_eqe = pd.concat(frames, ignore_index=True)
    all_eqe = all_eqe.sort_values(["EQE_Channel", "Wavelength (nm)"]).reset_index(drop=True)

    eqe_clean_path = os.path.join(output_dir, "all_eqe.csv")
    all_eqe.to_csv(eqe_clean_path, index=False)

    print(f"\n[Done] EQE clean data aggregated:\n  {eqe_clean_path}")

    summary = (
        all_eqe.groupby(["EQE_Channel", "Source_Name"], as_index=False)
        .agg(Points=("EQE (%)", "size"))
    )
    print(summary.to_string(index=False))


# ============================================================

# ============================================================

def main():
    print("=" * 70)

    print(f"  Date: {DATE} (folder: IV{DATE} / EQE{DATE})")
    print("=" * 70)
    print(f"  I-V ALL input: {INPUT_IV_ALL_FILE}")
    print(f"  I-V JV input : {INPUT_IV_JV_FILE}")
    print(f"  EQE input: {INPUT_EQE_DIR}")
    print(f"  Output root: {OUTPUT_ROOT}")

    # I-V Cleaning
    if os.path.exists(INPUT_IV_ALL_FILE):
        run_iv_cleaning(INPUT_IV_ALL_FILE, INPUT_IV_JV_FILE, OUTPUT_IV_DIR)
    else:
        print(f"\n[Warning] ALL file not found, skipping I-V cleaning: {INPUT_IV_ALL_FILE}")

    # EQE Cleaning
    if os.path.isdir(INPUT_EQE_DIR):
        run_eqe_cleaning(INPUT_EQE_DIR, OUTPUT_EQE_DIR)
    else:
        print(f"\n[Warning] EQE folder not found, skipping: {INPUT_EQE_DIR}")

    print("\n" + "=" * 70)
    print("  All cleaning completed!")
    print("=" * 70)


if __name__ == "__main__":
    main()
