def score(checks):
    s = min(100, sum(c["points"] for c in checks))
    if s >= 80: return s, "Critical"
    if s >= 60: return s, "High"
    if s >= 30: return s, "Medium"
    return s, "Low"