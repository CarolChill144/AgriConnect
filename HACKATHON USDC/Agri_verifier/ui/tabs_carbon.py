# ui/tabs_carbon.py
import gradio as gr, os, uuid
# 🔧 FIXED: use absolute imports (top-level packages), not relative (“..”)
from services.storage import UPLOAD_DIR, VERIFY_FILE, DATA_DIR
from services.carbon import (
    compute_soc_stocks_and_co2e, save_carbon_record,
    summarize_carbon_by_province, list_farms, export_carbon_snapshot_pdf
)
from services.audit import audit_log

# -------------------- Canonical Zambia province list (10) --------------------
ALL_ZAMBIA_PROVINCES = [
    "Central", "Copperbelt", "Eastern", "Luapula",
    "Lusaka", "Muchinga", "Northern", "North-Western",
    "Southern", "Western"
]
# -----------------------------------------------------------------------------

def build_carbon_metrics_tab(soc_calc=None):
    with gr.Tab("Carbon Metrics"):
        gr.Markdown("### Carbon Metrics (for verifier use)")
        farm_id = gr.Textbox(label="Farm ID (for upsert)", placeholder="e.g., F-2025-001")
        with gr.Row():
            farm_area_ha = gr.Number(value=1.0, label="Farm area (ha)")
            bulk_density = gr.Number(value=1.30, label="Bulk density (g/cm³)")
        sampling_depth_cm = gr.Number(value=30, label="Sampling depth (cm)")
        with gr.Row():
            baseline_soc_pct = gr.Number(value=1.2, label="Baseline SOC (%)")
            current_soc_pct  = gr.Number(value=1.5, label="Current SOC (%)")
        with gr.Row():
            tree_count = gr.Number(value=0, label="Tree count (planted/maintained)")
            fuel_liters_per_year = gr.Number(value=0, label="Fuel used by machinery (L/year)")
        # Use canonical list here too
        ZAMBIA_PROVINCES = ALL_ZAMBIA_PROVINCES[:]
        province_dd = gr.Dropdown(choices=[""]+ZAMBIA_PROVINCES, value="", label="Province (optional)")
        soil_lab_report = gr.File(label="Upload soil lab report (PDF/photo)", file_types=[".pdf",".png",".jpg",".jpeg"])
        carbon_notes = gr.Textbox(lines=3, label="Carbon notes (optional)")
        out_md = gr.Markdown()

        def on_calc_and_save(farm_id, farm_area_ha, bulk_density, sampling_depth_cm,
                             baseline_soc_pct, current_soc_pct, tree_count, fuel_liters_per_year,
                             soil_lab_report, carbon_notes, province_val):
            calc_fn = soc_calc or compute_soc_stocks_and_co2e
            res = calc_fn(baseline_soc_pct, current_soc_pct, bulk_density, sampling_depth_cm)
            if res is None: return "❌ Please provide valid numeric inputs for SOC, bulk density, and depth."
            stock_baseline, stock_current, delta_c, co2e_per_ha = res
            try: area=float(farm_area_ha) if farm_area_ha is not None else 1.0
            except: area=1.0
            total_co2e = co2e_per_ha * area
            lab_path=""
            if soil_lab_report is not None and hasattr(soil_lab_report,"name"):
                ext=os.path.splitext(soil_lab_report.name)[1]
                fname=f"lab_{(farm_id or uuid.uuid4().hex)}{ext}"
                dest=os.path.join(UPLOAD_DIR, fname)
                with open(soil_lab_report.name,"rb") as r, open(dest,"wb") as w: w.write(r.read())
                lab_path=dest
            data = {
                "farm_id": (farm_id or "").strip(),
                "farm_area_ha": farm_area_ha,
                "bulk_density_g_cm3": bulk_density,
                "sampling_depth_cm": sampling_depth_cm,
                "baseline_soc_pct": baseline_soc_pct,
                "current_soc_pct": current_soc_pct,
                "soc_stock_baseline_tC_per_ha": round(stock_baseline,3),
                "soc_stock_current_tC_per_ha": round(stock_current,3),
                "delta_soc_tC_per_ha": round(delta_c,3),
                "estimated_co2e_tonnes": round(total_co2e,3),
                "tree_count": tree_count,
                "fuel_liters_per_year": fuel_liters_per_year,
                "soil_lab_report_path": lab_path,
                "carbon_notes": (carbon_notes or "").strip(),
                "province": (province_val or "").strip(),
            }
            save_carbon_record(VERIFY_FILE, data)
            audit_log("carbon_save", subject_type="farm", subject_id=(data["farm_id"] or "-"),
                      details={"province": data["province"], "co2e_t": data["estimated_co2e_tonnes"]})
            md = [
                f"*Farm:* {data['farm_id'] or '(no ID)'}",
                f"*Province:* {data['province'] or '(unspecified)'}",
                f"*SOC stock baseline (tC/ha):* {data['soc_stock_baseline_tC_per_ha']}",
                f"*SOC stock current (tC/ha):* {data['soc_stock_current_tC_per_ha']}",
                f"*ΔSOC (tC/ha):* {data['delta_soc_tC_per_ha']}",
                f"*Estimated CO₂e (t) total (area-adjusted):* {data['estimated_co2e_tonnes']}",
            ]
            if lab_path: md.append(f"*Lab report saved:* {lab_path}")
            return "✅ Carbon metrics saved.\n\n" + "\n".join(["- "+x for x in md])

        gr.Button("Calculate & Save Carbon Metrics").click(
            on_calc_and_save,
            inputs=[farm_id, farm_area_ha, bulk_density, sampling_depth_cm,
                    baseline_soc_pct, current_soc_pct, tree_count, fuel_liters_per_year,
                    soil_lab_report, carbon_notes, province_dd],
            outputs=[out_md]
        )

def build_carbon_reports_tab():
    with gr.Tab("Carbon Reports"):
        gr.Markdown("### Carbon Reports")
        province_dd = gr.Dropdown(label="Province filter", choices=[], value=None, allow_custom_value=False)
        summary_md = gr.Markdown()
        farms_dd = gr.Dropdown(label="Select farm for snapshot", choices=[], value=None, allow_custom_value=False)
        export_btn = gr.Button("Export Carbon Snapshot (PDF)")
        exported_file = gr.File(label="Download snapshot")
        REPORTS_DIR = os.path.join(DATA_DIR, "reports")
        os.makedirs(REPORTS_DIR, exist_ok=True)

        def refresh_provinces():
            rows, _ = summarize_carbon_by_province(VERIFY_FILE)
            provinces = [r["province"] for r in rows] if rows else []
            if rows:
                hdr="| Province | Farms | Area (ha) | Total CO₂e (t) | Avg CO₂e/farm (t) |\n|---|---:|---:|---:|---:|"
                lines=[hdr]+[f"| {r['province']} | {r['farm_count']} | {r['total_area_ha']} | {r['total_co2e_t']} | {r['avg_co2e_t_per_farm']} |" for r in rows]
                md="\n".join(lines)
            else:
                md="_No data yet._"

            # Always include all provinces (fill zeros for missing)
            by_prov = { (r.get("province") or "").strip(): r for r in (rows or []) }
            provinces_complete = list(dict.fromkeys(ALL_ZAMBIA_PROVINCES + provinces))
            hdr_full = "| Province | Farms | Area (ha) | Total CO₂e (t) | Avg CO₂e/farm (t) |\n|---|---:|---:|---:|---:|"
            lines_full = [hdr_full]
            for prov in provinces_complete:
                r = by_prov.get(prov, None)
                farm_count = (r.get("farm_count") if r else 0) or 0
                total_area_ha = (r.get("total_area_ha") if r else 0.0) or 0.0
                total_co2e_t = (r.get("total_co2e_t") if r else 0.0) or 0.0
                avg_co2e_t_per_farm = (r.get("avg_co2e_t_per_farm") if r else 0.0) or 0.0
                lines_full.append(f"| {prov} | {farm_count} | {total_area_ha} | {total_co2e_t} | {avg_co2e_t_per_farm} |")
            md = "\n".join(lines_full)
            provinces = provinces_complete

            return gr.update(choices=provinces, value=None), md

        def refresh_farms(province):
            rows, pkey = summarize_carbon_by_province(VERIFY_FILE)
            options = list_farms(VERIFY_FILE, province=(province or None), province_key=pkey)
            if not options: return gr.update(choices=[], value=None)
            labels=[lbl for _,lbl in options]; values=[fid for fid,_ in options]
            return gr.update(choices=list(zip(labels, values)), value=values[0])

        def do_export(farm_id):
            if not farm_id: return None
            return export_carbon_snapshot_pdf(VERIFY_FILE, farm_id, REPORTS_DIR)

        # initial
        pdd, md = refresh_provinces()
        province_dd.value = pdd["value"]; province_dd.choices = pdd["choices"]; summary_md.value = md
        province_dd.change(fn=refresh_farms, inputs=[province_dd], outputs=[farms_dd])
        export_btn.click(fn=do_export, inputs=[farms_dd], outputs=[exported_file])
