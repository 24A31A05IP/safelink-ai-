import base64, json, sqlite3, uuid, datetime, io, os
from pathlib import Path
from xml.sax.saxutils import escape
import cv2, numpy as np
from flask import Flask, request, jsonify, send_file, send_from_directory
from reportlab.platypus import SimpleDocTemplate, Paragraph, Image
from reportlab.lib.styles import getSampleStyleSheet
try:
    from .url_analyzer import validate, analyze
    from .risk_engine import score
    from . import services
except ImportError:
    from url_analyzer import validate, analyze
    from risk_engine import score
    import services

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("SAFELINK_DATA_DIR", "/tmp" if os.getenv("NETLIFY") else ROOT))
SHOTS = Path(os.getenv("SAFELINK_SHOTS", DATA_DIR/"screenshots"))
DB = Path(os.getenv("SAFELINK_DB", DATA_DIR/"safelink.db"))
SHOTS.mkdir(parents=True, exist_ok=True)
DB.parent.mkdir(parents=True, exist_ok=True)
app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 5*1024*1024

def db(sql, args=()):
    con = sqlite3.connect(DB)
    try:
        with con:
            con.execute("CREATE TABLE IF NOT EXISTS scans(id TEXT PRIMARY KEY, data TEXT)")
            return con.execute(sql, args).fetchall()
    finally: con.close()

def load(i):
    r = db("SELECT data FROM scans WHERE id=?", (i,))
    return json.loads(r[0][0]) if r else None

@app.get("/")
def home(): return send_from_directory(ROOT/"frontend", "index.html")

@app.get("/health")
def health(): return jsonify(status="ok")

@app.get("/frontend/<path:filename>")
def frontend(filename): return send_from_directory(ROOT/"frontend", filename)

@app.post("/api/scan")
def scan():
    try: url, resolves = validate((request.get_json() or {}).get("url"))
    except ValueError as e: return jsonify(error=str(e)), 400
    box = services.sandbox(url) if resolves else {"error":"Domain did not resolve"}
    final = box.get("final_url") or url
    checks = analyze(url)
    if final.startswith("http") and final != url:
        old = {c["name"]:c for c in checks}
        for c in analyze(final):
            if c["points"] > old[c["name"]]["points"]: old[c["name"]].update(c)
    checks += [services.virustotal(url)] + services.behaviour(box)
    s, level = score(checks)
    text, source = services.explain(level, checks)
    sid = uuid.uuid4().hex[:10]
    shot = box.pop("screenshot", None)
    if shot: (SHOTS/f"{sid}.png").write_bytes(base64.b64decode(shot))
    data = dict(id=sid, time=datetime.datetime.now().isoformat(" ","seconds"), url=url, final_url=box.get("final_url") or "Unknown",
      score=s, level=level, checks=checks, explanation=text, source=source, sandbox=box, screenshot=bool(shot),
      advice="Do not enter passwords or payment details unless you verify the site through an official channel.")
    db("INSERT INTO scans VALUES(?,?)", (sid, json.dumps(data)))
    return jsonify(data)

@app.get("/api/history")
def history():
    return jsonify([json.loads(r[0]) for r in db("SELECT data FROM scans ORDER BY rowid DESC")])

@app.post("/api/qr")
def qr():
    f = request.files.get("image")
    img = cv2.imdecode(np.frombuffer(f.read(), np.uint8), cv2.IMREAD_COLOR) if f else None
    text = cv2.QRCodeDetector().detectAndDecode(img)[0] if img is not None else ""
    return (jsonify(url=text) if text else (jsonify(error="No readable QR code found."), 400))

@app.get("/shot/<sid>")
def shot(sid): return send_from_directory(SHOTS, f"{sid}.png")

@app.get("/report/<sid>.pdf")
def report(sid):
    d = load(sid)
    if not d: return "Not found", 404
    st = getSampleStyleSheet(); buf = io.BytesIO()
    P = lambda t, s="BodyText": Paragraph(escape(str(t)), st[s])
    flow = [P("SafeLink AI security report","Title")]
    flow += [P(f"{k}: {d[k]}") for k in ("id","time","url","final_url","score","level")]
    flow += [P(f"Explanation ({d['source']})","Heading2"), P(d["explanation"]), P("Checks","Heading2")]
    flow += [P(f"{c['name']}: {c['status']} (+{c['points']}). {c['detail']}") for c in d["checks"]]
    flow += [P("Recommendation","Heading2"), P(d["advice"]), P("A sandbox result is not a guarantee of safety.")]
    if d["screenshot"]: flow.append(Image(str(SHOTS/f"{d['id']}.png"), width=450, height=281))
    SimpleDocTemplate(buf).build(flow); buf.seek(0)
    return send_file(buf, mimetype="application/pdf", as_attachment=True, download_name=f"safelink-{d['id']}.pdf")

if __name__ == "__main__":
    app.run(host=os.getenv("HOST", "0.0.0.0"), port=int(os.getenv("PORT", "5000")))
