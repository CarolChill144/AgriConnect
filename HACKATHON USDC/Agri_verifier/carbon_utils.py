def compute_soc_stocks_and_co2e(
    baseline_soc_pct: float,
    current_soc_pct: float,
    bulk_density_g_cm3: float,
    sampling_depth_cm: float,
):
    try:
        b = float(baseline_soc_pct)
        c = float(current_soc_pct)
        bd = float(bulk_density_g_cm3)
        d = float(sampling_depth_cm)
    except Exception:
        return None
    stock_baseline = b * bd * d * 0.1
    stock_current  = c * bd * d * 0.1
    delta_c = stock_current - stock_baseline
    co2e = delta_c * 3.67
    return stock_baseline, stock_current, delta_c, co2e
