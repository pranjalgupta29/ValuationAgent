"""Computes a composite valuation score and verdict for a stock."""

from data_fetcher import get_sector_avg_pe


def score_stock(data: dict) -> dict:
    score = 0
    factors: list[tuple] = []   # (metric, display_value, delta, label)
    metrics_scored = 0

    # ── P/E vs sector average ──────────────────────────────────────────
    pe = data.get("pe_ratio")
    sector = data.get("sector", "Unknown")
    sector_pe = get_sector_avg_pe(sector)

    if pe and pe > 0:
        metrics_scored += 1
        ratio = pe / sector_pe
        if ratio < 0.50:
            score += 2; factors.append(("P/E", f"{pe:.1f}", +2, "Very cheap vs sector"))
        elif ratio < 0.70:
            score += 1; factors.append(("P/E", f"{pe:.1f}", +1, "Cheap vs sector"))
        elif ratio < 1.30:
                        factors.append(("P/E", f"{pe:.1f}",  0, "In line with sector"))
        elif ratio < 1.70:
            score -= 1; factors.append(("P/E", f"{pe:.1f}", -1, "Expensive vs sector"))
        else:
            score -= 2; factors.append(("P/E", f"{pe:.1f}", -2, "Very expensive vs sector"))

    # ── P/B ───────────────────────────────────────────────────────────
    pb = data.get("pb_ratio")
    if pb is not None and pb > 0:
        metrics_scored += 1
        if pb < 1:
            score += 2; factors.append(("P/B", f"{pb:.2f}", +2, "Below book value"))
        elif pb < 2:
            score += 1; factors.append(("P/B", f"{pb:.2f}", +1, "Near book value"))
        elif pb < 4:
                        factors.append(("P/B", f"{pb:.2f}",  0, "Moderate premium"))
        elif pb < 6:
            score -= 1; factors.append(("P/B", f"{pb:.2f}", -1, "High premium to book"))
        else:
            score -= 2; factors.append(("P/B", f"{pb:.2f}", -2, "Very high premium"))

    # ── PEG ───────────────────────────────────────────────────────────
    peg = data.get("peg_ratio")
    if peg is not None and peg > 0:
        metrics_scored += 1
        if peg < 0.5:
            score += 2; factors.append(("PEG", f"{peg:.2f}", +2, "Excellent growth value"))
        elif peg < 1:
            score += 1; factors.append(("PEG", f"{peg:.2f}", +1, "Good growth value"))
        elif peg < 2:
                        factors.append(("PEG", f"{peg:.2f}",  0, "Reasonable"))
        elif peg < 3:
            score -= 1; factors.append(("PEG", f"{peg:.2f}", -1, "Pricey for growth"))
        else:
            score -= 2; factors.append(("PEG", f"{peg:.2f}", -2, "Very pricey for growth"))

    # ── EV/EBITDA ─────────────────────────────────────────────────────
    ev = data.get("ev_ebitda")
    if ev is not None and ev > 0:
        metrics_scored += 1
        if ev < 8:
            score += 2; factors.append(("EV/EBITDA", f"{ev:.1f}", +2, "Very cheap"))
        elif ev < 15:
            score += 1; factors.append(("EV/EBITDA", f"{ev:.1f}", +1, "Reasonable"))
        elif ev < 25:
                        factors.append(("EV/EBITDA", f"{ev:.1f}",  0, "Fair"))
        elif ev < 35:
            score -= 1; factors.append(("EV/EBITDA", f"{ev:.1f}", -1, "Elevated"))
        else:
            score -= 2; factors.append(("EV/EBITDA", f"{ev:.1f}", -2, "Very expensive"))

    # ── 52-week position ──────────────────────────────────────────────
    high = data.get("week52_high")
    low  = data.get("week52_low")
    cur  = data.get("current_price")
    w52_pos = None

    if high and low and cur and high > low:
        w52_pos = (cur - low) / (high - low)
        if w52_pos < 0.25:
            score += 1; factors.append(("52W Range", f"{w52_pos*100:.0f}%", +1, "Near 52W low"))
        elif w52_pos > 0.75:
            score -= 1; factors.append(("52W Range", f"{w52_pos*100:.0f}%", -1, "Near 52W high"))
        else:
                        factors.append(("52W Range", f"{w52_pos*100:.0f}%",  0, "Mid-range"))

    # ── Verdict ───────────────────────────────────────────────────────
    if metrics_scored < 2:
        verdict, color = "Insufficient Data", "#6e7681"
    elif score >= 5:
        verdict, color = "Undervalued",           "#00d395"
    elif score >= 2:
        verdict, color = "Possibly Undervalued",  "#7bc67e"
    elif score >= -1:
        verdict, color = "Fair Value",             "#e6edf3"
    elif score >= -3:
        verdict, color = "Possibly Overvalued",   "#f0883e"
    else:
        verdict, color = "Overvalued",             "#ff6b6b"

    return {
        "score":           score,
        "verdict":         verdict,
        "verdict_color":   color,
        "factors":         factors,
        "sector_avg_pe":   sector_pe,
        "week52_position": w52_pos,
        "metrics_scored":  metrics_scored,
    }
