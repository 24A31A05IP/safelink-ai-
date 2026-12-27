import base64, ipaddress, json, socket, sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

def public(url):
    try:
        p = urlsplit(url)
        return p.scheme in ("http","https") and p.port in (None,80,443) and all(
          ipaddress.ip_address(i[4][0].split('%')[0]).is_global for i in socket.getaddrinfo(p.hostname,None))
    except Exception: return False

r = dict(redirects=[],popups=0,downloads=[],blocked=[],scripts=[],password_fields=0,cross_form=False,final_url="")
try:
  with sync_playwright() as pw:
    b = pw.chromium.launch()
    ctx = b.new_context(service_workers="block", accept_downloads=False, viewport={"width":1280,"height":800})
    def route(rt):
        q = rt.request
        if not public(q.url):
            r["blocked"].append(q.url[:200]); return rt.abort()
        if q.resource_type=="script": r["scripts"].append(q.url[:200])
        # fetch without auto-follow so every redirect hop is checked
        try:
            res = rt.fetch(max_redirects=0, timeout=10000)
            loc = res.headers.get("location")
            if 300 <= res.status < 400 and loc:
                from urllib.parse import urljoin
                nxt = urljoin(q.url, loc)
                if not public(nxt):
                    r["blocked"].append(nxt[:200]); return rt.abort()
                if q.is_navigation_request():
                    r["redirects"].append(nxt[:200])
                    safe = nxt.replace('&','&amp;').replace('"','&quot;')
                    return rt.fulfill(content_type="text/html", body=f'<meta http-equiv="refresh" content="0;url={safe}">')
                return rt.abort()
            rt.fulfill(response=res)
        except Exception: rt.abort()
    ctx.route("**/*", route)
    ctx.route_web_socket("**/*", lambda ws: ws.close())
    page = ctx.new_page()
    def popup(p): r["popups"] += 1; p.close()
    ctx.on("page", popup)
    page.on("download", lambda d: (r["downloads"].append(d.suggested_filename[:100]), d.cancel()))
    page.on("dialog", lambda d: d.dismiss())
    try: page.goto(sys.argv[1], wait_until="domcontentloaded", timeout=10000)
    except Exception as e: r["note"] = str(e)[:200]
    page.wait_for_timeout(1000)
    if not page.url.startswith("http"): raise RuntimeError("Page did not load")
    r["final_url"] = page.url
    r.update(page.evaluate("""()=>{const p=[...document.querySelectorAll('input[type=password]')];
      return {password_fields:p.length,cross_form:p.some(i=>i.form&&new URL(i.form.action,location).origin!==location.origin)}}"""))
    r["screenshot"] = base64.b64encode(page.screenshot(timeout=5000)).decode()
    b.close()
except Exception as e: r = {"error": str(e)[:200]}
print(json.dumps(r))
