import pandas as pd
import re
from urllib.parse import urlparse, unquote
from pathlib import PurePosixPath

# --- Step 1: load OSS file ---
oss_raw = pd.read_excel("/Users/abby/Downloads/one_with_oss.xlsx")

# Drop exact duplicate column names (Excel sometimes makes hidden duplicates)
oss_raw = oss_raw.loc[:, ~oss_raw.columns.duplicated()]

# If multiple url-like columns exist, consolidate into one
url_cols = [c for c in oss_raw.columns if c.lower().startswith("url")]
if url_cols:
    oss_raw["url_clean"] = oss_raw[url_cols].bfill(axis=1).iloc[:, 0]

# assume first column is the mixed 编号/url column
oss_raw = oss_raw.rename(columns={oss_raw.columns[0]: "object"})

# --- Step 2: forward-fill 编号 ---
obj_str = oss_raw["object"].astype(str)
mask_is_id = obj_str.str.match(r"^\d+$")  # 编号 = all digits

oss_raw["编号"] = obj_str.where(mask_is_id)
oss_raw["编号"] = oss_raw["编号"].ffill().infer_objects(copy=False)

# Keep only URL rows (not 编号-only rows)
oss = oss_raw[~mask_is_id].copy()
oss = oss.rename(columns={"object": "url"})

# --- Step 3: extract clean 作品名 from url ---
def extract_name(url):
    if not isinstance(url, str) or not url or url == "nan":
        return None
    p = urlparse(url)
    fname = PurePosixPath(p.path).name
    decoded = unquote(fname)
    stem = decoded.rsplit(".", 1)[0]
    stem = re.sub(r'^[0-9A-Za-z_]+', '', stem)
    stem = re.sub(r'(_v\d+|_final|_edit|-副本)$', '', stem, flags=re.IGNORECASE)
    return stem.strip()

# Ensure we have a single URL column to work with
if "url_clean" in oss.columns:
    url_series = oss["url_clean"]
else:
    url_series = oss["url"]
    if isinstance(url_series, pd.DataFrame):
        url_series = url_series.iloc[:, 0]

oss["作品名"] = url_series.astype(str).map(extract_name)
oss["作品名"] = oss["作品名"].str.strip().str.lower()
oss["编号"] = oss["编号"].astype(str).str.strip()   # 编号 as string

# --- Step 4: load metadata ---
meta = pd.read_excel(
    "/Users/abby/Downloads/FRAME! 2025–2026 春_夏 摄影作品 (22446285 - 同步文件) (3).xlsx",
    sheet_name="同步数据表"
)
meta.columns = meta.columns.str.strip()

photo_name_cols = ["7.照片1 名称", "10.照片2 名字", "13.照片3 名字", "16.照片4 名字", "19.照片5 名字"]

meta_long = meta.melt(
    id_vars=[c for c in meta.columns if c not in photo_name_cols],
    value_vars=photo_name_cols,
    var_name="照片列",
    value_name="作品名"
).dropna(subset=["作品名"]).drop(columns=["照片列"])

meta_long["作品名"] = meta_long["作品名"].astype(str).str.strip().str.lower()
meta_long["编号"] = meta_long["编号"].astype(str).str.strip()   # 编号 also string

# --- Step 5: merge only on 编号 ---
merged = oss.merge(meta_long.drop(columns=["作品名"]), on="编号", how="left")

merged.to_excel("/Users/abby/Downloads/merged_output.xlsx", index=False)
print("Wrote merged_output.xlsx with", len(merged), "rows")
