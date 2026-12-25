def score(checks):
    s = min(100, sum(c["points"] for c in checks))
    level = "Critical" if s>=80 else "High" if s>=60 else "Medium" if s>=30 else "Low"
    if level == "Low" and any(c["status"]=="unknown" for c in checks): level = "Incomplete"
    return s, level
