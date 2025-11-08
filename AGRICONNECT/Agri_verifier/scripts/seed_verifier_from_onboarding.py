# scripts/seed_verifier_from_onboarding.py
import os, csv, json, re, io
from datetime import datetime

DATA_DIR = "data"
SRC_SUBMISSIONS = os.path.join(DATA_DIR, "submissions.csv")
DST_VERIFY = os.path.join(DATA_DIR, "verification_queue.csv")
AUDIT_LOG = os.path.join(DATA_DIR, "audit_log.csv")
CARBON_CSV = os.path.join(DATA_DIR, "carbon.csv")

VERIFY_HEADERS = [
    "timestamp","type","name","contact","region","crops",
    "id_file","land_file","consent_file","status",
]

def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (s or "").strip().lower()).strip("_")

def _read_text_with_fallback(path: str) -> str | None:
    for enc in ("utf-8-sig", "utf-8", "latin1", "cp1252"):
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    return None

def _make_dictreader_from_text(txt: str) -> csv.DictReader:
    # Drop Excel "sep=;" kind of first line
    lines = txt.splitlines()
    if lines and lines[0].lower().startswith("sep="):
        lines = lines[1:]
        txt = "\n".join(lines)

    sample = "\n".join(lines[:50])
    dialect = None
    try:
        dialect = csv.Sniffer().sniff(sample)
    except Exception:
        # Fallbacks if Sniffer fails
        for delim in [",",";","\t","|"]:
            try:
                dialect = csv.excel
                dialect.delimiter = delim  # type: ignore[attr-defined]
                # quick probe
                r = csv.reader(io.StringIO(sample), dialect=dialect)
                next(r, None)
                break
            except Exception:
                continue
    if dialect is None:
        dialect = csv.excel

    return csv.DictReader(io.StringIO(txt), dialect=dialect)

def load_rows_with_fallback(path):
    """
    Load rows from CSV that may have messy quoting/newlines.
    Try pandas first (most robust), then fall back to csv.Sniffer.
    Returns: list[dict]
    """
    if not os.path.exists(path):
        print(f"⚠️ Missing {path}. Seed your onboarding first.")
        return []

    # ---- Try pandas (robust to unquoted newlines, variable delimiters, BOMs) ----
    try:
        import pandas as pd
        for enc in ("utf-8-sig", "utf-8", "cp1252", "latin1"):
            try:
                df = pd.read_csv(
                    path,
                    encoding=enc,
                    engine="python",   # tolerant parser
                    sep=None,          # auto-detect delimiter
                    dtype=str,
                    keep_default_na=False,
                    on_bad_lines="skip"  # skip truly broken rows
                )
                # Normalize columns to strings and strip whitespace
                df.columns = [str(c) for c in df.columns]
                df = df.applymap(lambda x: x.strip() if isinstance(x, str) else x)
                rows = df.to_dict(orient="records")
                print(f"✅ Loaded submissions using pandas ({enc}); "
                      f"detected headers: {list(df.columns)}; rows: {len(rows)}")
                return rows
            except UnicodeDecodeError:
                continue
            except Exception as e:
                # Try next encoding; if none work we'll fall back below
                pass
    except Exception:
        # pandas not available or failed — we’ll fall back below
        pass

    # ---- Fallback: csv + Sniffer (less tolerant) ----
    import io, csv
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin1"):
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                text = f.read()
            # Drop Excel's "sep=;" first line if present
            lines = text.splitlines()
            if lines and lines[0].lower().startswith("sep="):
                lines = lines[1:]
                text = "\n".join(lines)

            sample = "\n".join(lines[:100])
            try:
                dialect = csv.Sniffer().sniff(sample)
            except Exception:
                dialect = csv.excel
                dialect.delimiter = ","  # default guess

            reader = csv.DictReader(io.StringIO(text), dialect=dialect)
            rows = list(reader)
            headers = reader.fieldnames or []
            print(f"✅ Loaded submissions with csv ({enc}); headers: {headers}; rows: {len(rows)}")
            return rows
        except UnicodeDecodeError:
            continue
        except Exception as e:
            # Try next encoding
            continue

    print(f"❌ Could not decode/parse {path}. Try re-saving it as 'CSV UTF-8 (Comma delimited)'.")
    return []


def normalize_submission_rows(rows):
    """Return list of dicts with verifier columns filled."""
    if not rows:
        return []

    # Build normalized → original header map
    orig_headers = list(rows[0].keys())
    norm_to_orig = {_norm(h): h for h in orig_headers if h is not None}

    def _find_col(*cands):
        for c in cands:
            key = _norm(c)
            if key in norm_to_orig:
                return norm_to_orig[key]
        # try fuzzy: any header containing the candidate token
        for oh in orig_headers:
            if oh and any(_norm(tok) and _norm(tok) in _norm(oh) for tok in cands):
                return oh
        return None

    def _get(row, key, default=""):
        if not key:
            return default
        if key in row:
            return row.get(key, default)
        lk = key.lower()
        for k in row.keys():
            if k and k.lower() == lk:
                return row.get(k, default)
        return default

    # Common variants we’ll accept
    role_col    = _find_col("role","type","user_type","account_type")
    name_col    = _find_col("name","full_name","full name","display_name","farmer_name","farmer name")
    contact_col = _find_col("contact","phone","phone_number","phone number","whatsapp",
                            "contact_number","email","email_address","email address")
    region_col  = _find_col("region","province","district","location","area","region/province")
    crops_col   = _find_col("crops","main_crops","main crops","focus","farm_focus","produce","main produce")
    id_col      = _find_col("id_doc","id_file","national_id","national id","nrc_path","id document")
    land_col    = _find_col("title_doc","title_file","land_file","title_deed","title deed","land_ownership")
    consent_col = _find_col("consent_doc","consent_file","chief_consent","consent_letter","chief consent")

    print(
        "🔎 Detected columns → "
        f"role:{role_col} name:{name_col} contact:{contact_col} "
        f"region:{region_col} crops:{crops_col} id:{id_col} land:{land_col} consent:{consent_col}"
    )

    out = []
    farmers_in = 0
    for raw in rows:
        role_val  = (_get(raw, role_col, "") if role_col else "").strip().lower()
        crops_val = (_get(raw, crops_col, "") if crops_col else "").strip()

        looks_farmer = (role_val == "farmer") or (role_val in ("", "user") and crops_val != "")
        if role_val in ("investor","donor","verifier","admin"):
            looks_farmer = False
        if not looks_farmer:
            continue

        farmers_in += 1
        rec = {
            "timestamp": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            "type": "farmer",
            "name": (_get(raw, name_col, "") if name_col else "").strip(),
            "contact": (_get(raw, contact_col, "") if contact_col else "").strip(),
            "region": (_get(raw, region_col, "") if region_col else "").strip(),
            "crops": crops_val,
            "id_file": (_get(raw, id_col, "") if id_col else "").strip(),
            "land_file": (_get(raw, land_col, "") if land_col else "").strip(),
            "consent_file": (_get(raw, consent_col, "") if consent_col else "").strip(),
            "status": "pending",
        }
        if rec["name"]:
            out.append(rec)

    print(f"📦 Input rows: {len(rows)} | farmers detected: {farmers_in} | valid (with name): {len(out)}")
    return out

def write_verification_queue(rows):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(DST_VERIFY, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=VERIFY_HEADERS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in VERIFY_HEADERS})
    print(f"✅ Wrote {len(rows)} farmers → {DST_VERIFY}")

def ensure_file_exists(path, headers):
    if os.path.exists(path):
        print(f"ℹ️ {path} exists — leaving as-is.")
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, fieldnames=headers).writeheader()
    print(f"🆕 Initialized {path}")

def main():
    rows = load_rows_with_fallback(SRC_SUBMISSIONS)
    norm = normalize_submission_rows(rows)
    write_verification_queue(norm)

    ensure_file_exists(AUDIT_LOG, ["timestamp","action","subject_type","subject_id","details_json"])
    ensure_file_exists(CARBON_CSV, [
        "farm_id","farm_area_ha","bulk_density_g_cm3","sampling_depth_cm",
        "baseline_soc_pct","current_soc_pct","soc_stock_baseline_tC_per_ha",
        "soc_stock_current_tC_per_ha","delta_soc_tC_per_ha","estimated_co2e_tonnes",
        "tree_count","fuel_liters_per_year","soil_lab_report_path","carbon_notes","province",
    ])

if __name__ == "__main__":
    main()

