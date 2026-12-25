import ipaddress, re, socket
from urllib.parse import urlsplit

BRANDS = ["paypal","google","microsoft","apple","amazon","sbi","hdfc","icici","netflix","facebook","instagram"]

def validate(url):
    url = (url or "").strip()
    if "://" not in url: url = "http://" + url
    p = urlsplit(url)
    if len(url) > 2000 or p.scheme not in ("http","https") or not p.hostname or "." not in p.hostname or " " in url:
        raise ValueError("Enter a valid public http(s) URL.")
    if p.port not in (None,80,443):
        raise ValueError("Only ports 80 and 443 are allowed.")
    try: ips = {i[4][0] for i in socket.getaddrinfo(p.hostname, None)}
    except (OSError, UnicodeError): return url, False
    if not all(ipaddress.ip_address(i.split('%')[0]).is_global for i in ips):
        raise ValueError("Private, local and metadata addresses are blocked.")
    return url, True

def check(name, flagged, points, detail):
    return {"name":name, "status":"flag" if flagged else "pass", "points":points if flagged else 0, "detail":detail}

def analyze(url):
    p = urlsplit(url); h = p.hostname.lower(); parts = h.split(".")
    official = any(h == f"{b}.{t}" or h.endswith(f".{b}.{t}") for b in BRANDS for t in ("com","in","co.in"))
    brand = next((b for b in BRANDS if b in re.split(r"[.-]", h.translate(str.maketrans("0135","oles")))), None)
    return [
      check("HTTPS", p.scheme != "https", 15, f"Scheme is {p.scheme}"),
      check("Brand impersonation", brand and not official, 30, f"Domain mentions '{brand}' but is not its known domain" if brand and not official else "No known brand misuse found"),
      check("IP address host", re.fullmatch(r"[\d.]+|.*:.*", h), 25, h),
      check("Punycode", "xn--" in h, 25, "Look-alike characters are possible" if "xn--" in h else "None"),
      check("Embedded credentials", "@" in p.netloc, 25, "An @ can hide the real destination"),
      check("Unusual structure", len(parts) > 4 or h.count("-") > 2 or len(url) > 100, 10, "Subdomains, hyphens, length"),
      check("Bait words", re.search(r"login|verify|secure|update|account|kyc|reward", url, re.I), 10, "Words common in phishing"),
    ]
