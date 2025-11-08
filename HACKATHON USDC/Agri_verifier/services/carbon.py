# services/carbon.py
import csv, os
from typing import Dict, List, Tuple
from .audit import audit_log
from typing import Optional

CARBON_COLUMNS = [
    "farm_id","farm_area_ha","bulk_density_g_cm3","sampling_depth_cm",
    "baseline_soc_pct","current_soc_pct","soc_stock_baseline_tC_per_ha",
    "soc_stock_current_tC_per_ha","delta_soc_tC_per_ha","estimated_co2e_tonnes",
    "tree_count","fuel_liters_per_year","soil_lab_report_path","carbon_notes","province",
]

def ensure_carbon_columns(csv_path: str) -> None:
    if not os.path.exists(csv_path):
        with open(csv_path,"w",newline="",encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=CARBON_COLUMNS).writeheader()
        return
    rows=[]
    with open(csv_path,"r",newline="",encoding="utf-8") as f:
        r=csv.DictReader(f); rows=list(r); existing=r.fieldnames or []
    missing=[c for c in CARBON_COLUMNS if c not in existing]
    if missing:
        new_cols = existing + missing
        with open(csv_path,"w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f, fieldnames=new_cols); w.writeheader()
            for row in rows:
                for m in missing: row[m]=""
                w.writerow(row)

def compute_soc_stocks_and_co2e(baseline_soc_pct: float, current_soc_pct: float,
                                bulk_density_g_cm3: float, sampling_depth_cm: float
                               ) -> Tuple[float,float,float,float] | None:
    try:
        b=float(baseline_soc_pct); c=float(current_soc_pct)
        bd=float(bulk_density_g_cm3); d=float(sampling_depth_cm)
    except Exception:
        return None
    stock_baseline = b*bd*d*0.1
    stock_current  = c*bd*d*0.1
    delta_c = stock_current - stock_baseline
    co2e = delta_c * 3.67
    return stock_baseline, stock_current, delta_c, co2e

def save_carbon_record(csv_path: str, data: Dict) -> None:
    ensure_carbon_columns(csv_path)
    with open(csv_path,"r",newline="",encoding="utf-8") as f:
        r=csv.DictReader(f); rows=list(r); fieldnames=r.fieldnames or []
    key="farm_id"; updated=False
    if data.get(key):
        for rr in rows:
            if rr.get(key)==data.get(key):
                rr.update({k: str(v) for k,v in data.items()}); updated=True; break
    if not updated:
        all_keys = list({*fieldnames, *data.keys()})
        if set(all_keys) != set(fieldnames):
            for rr in rows:
                for k in all_keys: rr.setdefault(k,"")
            with open(csv_path,"w",newline="",encoding="utf-8") as f:
                w=csv.DictWriter(f, fieldnames=all_keys); w.writeheader()
                for rr in rows: w.writerow(rr)
            rows=[]; fieldnames=all_keys
        rows.append({k: str(data.get(k,"")) for k in fieldnames})
    with open(csv_path,"w",newline="",encoding="utf-8") as f:
        if not rows: rows=[{k:"" for k in fieldnames}]
        w=csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader()
        for rr in rows: w.writerow(rr)

def _detect_province_key(fieldnames: List[str]) -> str | None:
    for k in ["province","farmer_province","farm_province","Province","PROVINCE","region","Region"]:
        if k in (fieldnames or []): return k
    return None

def summarize_carbon_by_province(csv_path: str):
    if not csv_path: return [], None
    with open(csv_path,"r",newline="",encoding="utf-8") as f:
        r=csv.DictReader(f); rows=list(r)
        if not rows: return [], None
        pkey=_detect_province_key(r.fieldnames)
        from collections import defaultdict
        agg=defaultdict(lambda: {"farm_count":0,"total_area_ha":0.0,"total_co2e_t":0.0})
        for row in rows:
            prov=(row.get(pkey) if pkey else "(unknown)")
            prov = prov.strip() if isinstance(prov,str) else "(unknown)"
            try: area=float(row.get("farm_area_ha",0) or 0)
            except: area=0.0
            try: co2e=float(row.get("estimated_co2e_tonnes",0) or 0)
            except: co2e=0.0
            agg[prov]["farm_count"]+=1
            agg[prov]["total_area_ha"]+=area
            agg[prov]["total_co2e_t"]+=co2e
        out=[]
        for prov,vals in agg.items():
            fc=max(vals["farm_count"],1)
            out.append({
                "province":prov,
                "farm_count":vals["farm_count"],
                "total_area_ha":round(vals["total_area_ha"],3),
                "total_co2e_t":round(vals["total_co2e_t"],3),
                "avg_co2e_t_per_farm":round(vals["total_co2e_t"]/fc,3),
            })
        out.sort(key=lambda x: x["total_co2e_t"], reverse=True)
        return out, pkey

def list_farms(csv_path: str, province: str | None=None, province_key: str | None=None):
    if not csv_path: return []
    with open(csv_path,"r",newline="",encoding="utf-8") as f:
        r=csv.DictReader(f); rows=list(r)
        pkey = province_key or _detect_province_key(r.fieldnames)
        out=[]
        for row in rows:
            if province and pkey and (row.get(pkey,"").strip()!= (province or "").strip()): continue
            fid=(row.get("farm_id") or "").strip() or "(no-id)"
            co2e=row.get("estimated_co2e_tonnes",""); area=row.get("farm_area_ha","")
            out.append((fid, f"{fid} — CO₂e {co2e or '0'} t, area {area or '—'} ha"))
        return out

def export_carbon_snapshot_pdf(csv_path: str, farm_id: str, out_dir: str) -> str:
    import tempfile as _tmp
    os.makedirs(out_dir, exist_ok=True)
    row=None
    with open(csv_path,"r",newline="",encoding="utf-8") as f:
        r=csv.DictReader(f)
        for rr in r:
            if (rr.get("farm_id") or "").strip() == (farm_id or "").strip():
                row=rr; break
    if not row:
        txt=os.path.join(out_dir, f"carbon_snapshot_{farm_id or 'unknown'}.txt")
        with open(txt,"w",encoding="utf-8") as w: w.write(f"No record found for farm_id={farm_id}\n")
        return txt
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        from reportlab.lib.units import cm
        pdf_path=os.path.join(out_dir, f"carbon_snapshot_{(farm_id or 'unknown').replace('/','_')}.pdf")
        c=canvas.Canvas(pdf_path, pagesize=A4); width,height=A4; y=height-2*cm
        def line(t,step=0.8*cm,size=11,bold=False):
            nonlocal y; c.setFont("Helvetica-Bold" if bold else "Helvetica", size); c.drawString(2*cm,y,t); y-=step
        line("AgriVerifier — Carbon Snapshot", size=14, bold=True)
        if row.get("farm_id"): line(f"Farm ID: {row.get('farm_id')}", size=12)
        line("— Inputs —", bold=True)
        for k in ["farm_area_ha","bulk_density_g_cm3","sampling_depth_cm","baseline_soc_pct","current_soc_pct"]:
            line(f"{k}: {row.get(k,'')}")
        line("— Stocks —", bold=True)
        for k in ["soc_stock_baseline_tC_per_ha","soc_stock_current_tC_per_ha","delta_soc_tC_per_ha"]:
            line(f"{k}: {row.get(k,'')}")
        line("— Result —", bold=True)
        line(f"Estimated CO₂e (t): {row.get('estimated_co2e_tonnes','')}")
        for opt in ["tree_count","fuel_liters_per_year","soil_lab_report_path","carbon_notes"]:
            if row.get(opt): line(f"{opt}: {row.get(opt)}")
        c.showPage(); c.save(); return pdf_path
    
    except Exception:

        txt=os.path.join(out_dir, f"carbon_snapshot_{(farm_id or 'unknown').replace('/','_')}.txt")
        with open(txt,"w",encoding="utf-8") as w:
            for k in CARBON_COLUMNS: w.write(f"{k}: {row.get(k,'')}\n")
        return txt
