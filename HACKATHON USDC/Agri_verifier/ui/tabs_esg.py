# ui/tabs_esg.py
import gradio as gr, csv, os
from ..services.storage import VERIFY_FILE
from ..services.esg import save_esg_record, province_values_from_rows, filter_by_province
from ..services.audit import audit_log

def build_esg_section():
    with gr.Tab("ESG Markers"):
        gr.Markdown("### ESG Markers (for verifier use)")
        with gr.Row():
            soil_om_change_pct = gr.Slider(-10,50,value=0,step=1,label="Soil Organic Matter change (%)")
            soil_ph_change = gr.Slider(-1.0,1.0,value=0.0,step=0.1,label="Soil pH change (ΔpH)")
        erosion_control_practices = gr.CheckboxGroup(
            choices=["Contour","Mulch","Cover crops","Terraces","Strip cropping"],
            label="Erosion control practices in place",
        )
        conservation_tillage = gr.Checkbox(label="Conservation tillage practiced")
        with gr.Row():
            irrigation_method = gr.Dropdown(["None","Rainfed","Drip","Sprinkler","Furrow"], value="Rainfed", label="Irrigation method")
            water_use_efficiency_score = gr.Dropdown(["Low","Medium","High"], value="Medium", label="Water-use efficiency")
        with gr.Row():
            agroforestry_present = gr.Checkbox(label="Agroforestry present")
            pollinator_habitat = gr.Checkbox(label="Pollinator habitat present")
            native_species_count = gr.Number(value=0, label="Native species observed (count)")
        with gr.Row():
            pesticide_use = gr.Dropdown(["None","IPM/Reduced","Conventional"], value="IPM/Reduced", label="Pesticide use")
            fertilizer_type = gr.Dropdown(["None","Organic","Inorganic","Blended"], value="Blended", label="Fertilizer type")
        with gr.Row():
            women_participation_pct = gr.Slider(0,100,value=30,step=1,label="Women participation (%)")
            youth_participation_pct = gr.Slider(0,100,value=25,step=1,label="Youth participation (%)")
            third_party_verified = gr.Checkbox(label="Verified by independent 3rd party")
        verifier_esg_notes = gr.Textbox(lines=4, label="Verifier ESG notes")
        farmer_name_for_esg = gr.Textbox(label="Farmer Name (for upsert)", placeholder="Exact name as in the list")
        status = gr.Markdown()

        def on_save_esg(name, soil_om_change_pct, soil_ph_change, erosion_control_practices,
                        conservation_tillage, irrigation_method, water_use_efficiency_score,
                        agroforestry_present, native_species_count, pollinator_habitat,
                        pesticide_use, fertilizer_type, women_participation_pct,
                        youth_participation_pct, third_party_verified, verifier_esg_notes):
            esg = {
                "soil_om_change_pct": soil_om_change_pct,
                "soil_ph_change": soil_ph_change,
                "erosion_control_practices": ";".join(erosion_control_practices or []),
                "conservation_tillage": bool(conservation_tillage),
                "irrigation_method": irrigation_method,
                "water_use_efficiency_score": water_use_efficiency_score,
                "agroforestry_present": bool(agroforestry_present),
                "native_species_count": native_species_count,
                "pollinator_habitat": bool(pollinator_habitat),
                "pesticide_use": pesticide_use,
                "fertilizer_type": fertilizer_type,
                "women_participation_pct": women_participation_pct,
                "youth_participation_pct": youth_participation_pct,
                "third_party_verified": bool(third_party_verified),
                "verifier_esg_notes": (verifier_esg_notes or "").strip(),
            }
            save_esg_record(VERIFY_FILE, ["name"], [(name or "").strip()], esg)
            audit_log("esg_save", subject_type="farmer", subject_id=(name or "-"),
                      details={"irrigation": esg.get("irrigation_method"),
                               "water_eff": esg.get("water_use_efficiency_score")})
            return f"✅ ESG markers saved/updated for *{name or '(no name)'}*."

        gr.Button("Save ESG markers").click(
            on_save_esg,
            inputs=[farmer_name_for_esg, soil_om_change_pct, soil_ph_change, erosion_control_practices,
                    conservation_tillage, irrigation_method, water_use_efficiency_score,
                    agroforestry_present, native_species_count, pollinator_habitat,
                    pesticide_use, fertilizer_type, women_participation_pct,
                    youth_participation_pct, third_party_verified, verifier_esg_notes],
            outputs=[status],
        )

def build_esg_summary_tab():
    with gr.Tab("ESG Summary"):
        gr.Markdown("### ESG Summary, Filters & Export")
        province = gr.Dropdown(choices=["All"], value="All", label="Province/Region filter")
        summary_md = gr.Markdown()

        def _load_rows(csv_path):
            if not os.path.exists(csv_path): return [], []
            with open(csv_path,"r",newline="",encoding="utf-8") as f:
                reader = csv.DictReader(f); rows=list(reader); cols=reader.fieldnames or []
            return rows, cols

        def _refresh_provinces(csv_path):
            rows,_=_load_rows(csv_path)
            return gr.update(choices=province_values_from_rows(rows), value="All")

        gr.Button("Refresh provinces").click(lambda: _refresh_provinces(VERIFY_FILE), [], [province])

        def _to_float(v, default=None):
            try: return float(v)
            except Exception: return default

        def summarize_esg(csv_path, prov):
            rows,_=_load_rows(csv_path)
            rows = filter_by_province(rows, prov)
            if not rows: return "No data yet."
            som=[x for x in (_to_float(r.get("soil_om_change_pct")) for r in rows) if x is not None]
            ph=[x for x in (_to_float(r.get("soil_ph_change")) for r in rows) if x is not None]
            women=[x for x in (_to_float(r.get("women_participation_pct")) for r in rows if r.get("women_participation_pct")) if x is not None]
            youth=[x for x in (_to_float(r.get("youth_participation_pct")) for r in rows if r.get("youth_participation_pct")) if x is not None]
            total=len(rows)
            high=sum(1 for r in rows if (r.get("water_use_efficiency_score")=="High"))
            agro=sum(1 for r in rows if str(r.get("agroforestry_present")).lower() in ("true","1"))
            pol=sum(1 for r in rows if str(r.get("pollinator_habitat")).lower() in ("true","1"))
            third=sum(1 for r in rows if str(r.get("third_party_verified")).lower() in ("true","1"))
            lines=[]
            scope=f" for **{prov}**" if prov and prov!="All" else ""
            lines.append(f"*Total verified records{scope}:* {total}")
            if som: lines.append(f"*Avg Soil OM change:* {round(sum(som)/len(som),1)} %")
            if ph: lines.append(f"*Avg Soil pH change (ΔpH):* {round(sum(ph)/len(ph),2)}")
            if women: lines.append(f"*Avg women participation:* {round(sum(women)/len(women),1)} %")
            if youth: lines.append(f"*Avg youth participation:* {round(sum(youth)/len(youth),1)} %")
            lines.append(f"*High water-efficiency farms:* {high} ({round(100*high/max(1,total),1)}%)")
            lines.append(f"*Agroforestry present:* {agro} ({round(100*agro/max(1,total),1)}%)")
            lines.append(f"*Pollinator habitat present:* {pol} ({round(100*pol/max(1,total),1)}%)")
            lines.append(f"*3rd-party verified:* {third} ({round(100*third/max(1,total),1)}%)")
            return "- " + "\n- ".join(lines)

        gr.Button("Generate ESG summary").click(lambda prov: summarize_esg(VERIFY_FILE, prov), [province], [summary_md])
