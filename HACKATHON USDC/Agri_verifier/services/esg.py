# services/esg.py
import csv, os
from typing import List, Dict
from .storage import VERIFY_FILE, CSV_FIELDS
from .audit import audit_log

ESG_COLUMNS = [
    "soil_om_change_pct","soil_ph_change","erosion_control_practices",
    "conservation_tillage","irrigation_method","water_use_efficiency_score",
    "agroforestry_present","native_species_count","pollinator_habitat",
    "pesticide_use","fertilizer_type","women_participation_pct",
    "youth_participation_pct","third_party_verified","verifier_esg_notes",
]

def ensure_esg_columns(csv_path: str) -> None:
    if not os.path.exists(csv_path):
        with open(csv_path,"w",newline="",encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=CSV_FIELDS+ESG_COLUMNS).writeheader()
        return
    rows=[]
    with open(csv_path,"r",newline="",encoding="utf-8") as f:
        r=csv.DictReader(f); rows=list(r); existing=r.fieldnames or []
    missing=[c for c in ESG_COLUMNS if c not in existing]
    if missing:
        new_cols = existing + missing
        with open(csv_path,"w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f, fieldnames=new_cols); w.writeheader()
            for row in rows:
                for m in missing: row[m]=""
                w.writerow(row)

def save_esg_record(csv_path: str, base_row_keys: List[str], base_row_values: List[str], esg: Dict) -> None:
    ensure_esg_columns(csv_path)
    with open(csv_path,"r",newline="",encoding="utf-8") as f:
        r=csv.DictReader(f); fieldnames=r.fieldnames or []; rows=list(r)
    row_data = dict(zip(base_row_keys, base_row_values)); row_data.update(esg)
    key = "name" if "name" in row_data else None
    updated=False
    if key and rows:
        for rr in rows:
            if (rr.get(key,"") or "").strip() == (row_data.get(key,"") or "").strip():
                rr.update({k:("" if row_data.get(k) is None else str(row_data.get(k))) for k in row_data})
                updated=True; break
    all_keys = list({*(rows[0].keys() if rows else []), *row_data.keys()})
    if not updated:
        rows.append({k:"" for k in all_keys})
        rows[-1].update({k:("" if row_data.get(k) is None else str(row_data.get(k))) for k in row_data})
    with open(csv_path,"w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f, fieldnames=all_keys); w.writeheader()
        for r in rows:
            for k in all_keys: r.setdefault(k,"")
            w.writerow(r)

def province_values_from_rows(rows: List[Dict]) -> List[str]:
    cand = ["province","Province","prov","Prov","region","Region"]
    provinces=set()
    for r in rows:
        for k in cand:
            if k in r and r[k]:
                provinces.add(r[k]); break
    vals=sorted(provinces)
    return ["All"] + vals if vals else ["All"]

def filter_by_province(rows: List[Dict], province: str) -> List[Dict]:
    if not rows or not province or province == "All": return rows
    for key in ("province","Province","prov","Prov","region","Region"):
        if key in rows[0]:
            return [r for r in rows if r.get(key)==province]
    return rows
