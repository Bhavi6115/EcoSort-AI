import os
import json
import uuid
from datetime import datetime

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIF_SUPPORTED = True
except ImportError:
    HEIF_SUPPORTED = False

from flask import Flask, render_template, request, redirect, url_for, jsonify, abort
from PIL import Image

from utils.detector import detect_objects, draw_boxes
from utils.disposal import summarize, get_disposal_info
from utils.scoring import compute_eco_score


app = Flask(__name__)

UPLOAD_FOLDER = "static/uploads"
OUTPUT_FOLDER = "static/output"
HISTORY_FILE = "data/history.json"
REPORTS_FILE = "data/reports.json"
ALLOWED_EXT = {"png", "jpg", "jpeg", "webp", "heic", "heif"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

CONF_THRESHOLD = 0.60


# ------------------------------------------------------------
# SWM Rules 2026: Four Streams
# ------------------------------------------------------------
FOUR_STREAMS = {
    "wet": {
        "label": "Wet Waste",
        "bin": "Green bin",
        "icon": "🌱",
        "color": "#16a34a",
        "bg": "#f0fdf4",
        "border": "#86efac",
        "guidance": "Food scraps, vegetable peels, garden waste, tea leaves."
    },
    "dry": {
        "label": "Dry Waste",
        "bin": "Blue bin",
        "icon": "♻️",
        "color": "#2563eb",
        "bg": "#eff6ff",
        "border": "#93c5fd",
        "guidance": "Clean plastic, paper, cardboard, glass, metal, dry packaging."
    },
    "sanitary": {
        "label": "Sanitary Waste",
        "bin": "Red bin",
        "icon": "🩹",
        "color": "#dc2626",
        "bg": "#fef2f2",
        "border": "#fca5a5",
        "guidance": "Diapers, sanitary napkins, bandages, cotton, personal hygiene waste."
    },
    "special": {
        "label": "Special Care Waste",
        "bin": "Yellow bin",
        "icon": "🔋",
        "color": "#d97706",
        "bg": "#fffbeb",
        "border": "#fcd34d",
        "guidance": "Batteries, bulbs, e-waste, medicines, paint/chemical containers."
    }
}

STREAM_KEYWORDS = {
    "wet": ["food", "organic", "banana", "apple", "vegetable", "leaf", "peel", "wet"],
    "dry": ["bottle", "plastic", "bag", "wrapper", "paper", "cardboard", "can", "metal",
            "glass", "cup", "carton", "trash", "polythene", "package", "dry"],
    "sanitary": ["diaper", "sanitary", "pad", "bandage", "cotton", "hygiene", "mask"],
    "special": ["battery", "e-waste", "ewaste", "bulb", "medicine", "paint", "chemical",
                "hazardous", "electronic", "special"]
}


def map_to_stream(class_name: str):
    if not class_name:
        return None, None
    key = str(class_name).lower().strip()
    for stream_key, words in STREAM_KEYWORDS.items():
        if any(w in key for w in words):
            return stream_key, FOUR_STREAMS[stream_key]
    return None, None


def get_class_name(det):
    if isinstance(det, dict):
        for k in ("label", "class_name", "class", "name", "material"):
            if k in det and det[k] is not None:
                return str(det[k])
    return "unknown"


def get_confidence(det):
    if isinstance(det, dict):
        for k in ("confidence", "conf", "score"):
            if k in det and det[k] is not None:
                try:
                    return float(det[k])
                except Exception:
                    pass
    return 1.0


# ------------------------------------------------------------
# Storage helpers
# ------------------------------------------------------------
def ensure_folders():
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    os.makedirs("data", exist_ok=True)

    if not os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "w") as f:
            json.dump([], f)

    if not os.path.exists(REPORTS_FILE):
        with open(REPORTS_FILE, "w") as f:
            json.dump([], f)


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT


def load_history():
    if not os.path.exists(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, "r") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def save_history(record):
    ensure_folders()
    history = load_history()
    history.append(record)
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)


def load_history_sorted():
    history = load_history()
    return sorted(history, key=lambda h: h.get("timestamp", ""), reverse=True)


def load_reports():
    ensure_folders()
    if not os.path.exists(REPORTS_FILE):
        return []
    try:
        with open(REPORTS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def save_reports(reports):
    ensure_folders()
    with open(REPORTS_FILE, "w", encoding="utf-8") as f:
        json.dump(reports, f, indent=2)


def report_summary(limit=5):
    reports = load_reports()
    sorted_reports = sorted(
        reports, key=lambda r: r.get("timestamp", ""), reverse=True
    )
    return {
        "open_count": sum(1 for r in reports if r.get("status") == "Open"),
        "verified_count": sum(1 for r in reports if r.get("status") == "Verified"),
        "resolved_count": sum(1 for r in reports if r.get("status") == "Resolved"),
        "total_reports": len(reports),
        "recent_reports": sorted_reports[:limit],
    }


ensure_folders()


# ------------------------------------------------------------
# Core routes
# ------------------------------------------------------------
@app.route("/")
def index():
    rs = report_summary(limit=4)
    return render_template(
        "index.html",
        four_streams=FOUR_STREAMS,
        open_count=rs["open_count"],
        verified_count=rs["verified_count"],
        resolved_count=rs["resolved_count"],
        total_reports=rs["total_reports"],
        recent_reports=rs["recent_reports"],
    )


@app.route("/predict", methods=["POST"])
def predict():
    if "image" not in request.files:
        return redirect(url_for("index"))

    file = request.files["image"]
    if file.filename == "" or not allowed_file(file.filename):
        return redirect(url_for("index"))

    ensure_folders()

    ext = file.filename.rsplit(".", 1)[1].lower()
    uid = uuid.uuid4().hex
    raw_name = f"{uid}.{ext}"
    raw_path = os.path.join(UPLOAD_FOLDER, raw_name)
    file.save(raw_path)

    try:
        image = Image.open(raw_path).convert("RGB")
    except Exception as e:
        print(f"[predict] Could not open image: {e}")
        return redirect(url_for("index"))

    jpg_name = f"{uid}.jpg"
    jpg_path = os.path.join(UPLOAD_FOLDER, jpg_name)
    image.save(jpg_path, "JPEG", quality=90)

    # 1. Always detect, annotate, summarize, score
    detections = detect_objects(image)
    summary = summarize(detections)
    eco = compute_eco_score(detections)

    annotated = draw_boxes(image, detections)
    annotated_name = f"{uid}_annotated.jpg"
    annotated_path = os.path.join(OUTPUT_FOLDER, annotated_name)
    annotated.save(annotated_path, "JPEG", quality=90)

    # 2. Identify uncertain items for optional human confirmation
    uncertain_items = []
    for d in detections:
        cls_name = get_class_name(d)
        conf = get_confidence(d)
        stream_key, stream = map_to_stream(cls_name)
        if conf < CONF_THRESHOLD or stream is None:
            uncertain_items.append({
                "class_name": cls_name,
                "confidence": round(conf, 2),
                "stream_key": stream_key,
            })

    # 3. Save scan history
    record = {
        "id": uid,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "filename": jpg_name,
        "annotated": annotated_name,
        "num_items": len(detections),
        "materials": {label: data["count"] for label, data in summary.items()},
        "eco_score": eco["score"],
        "grade": eco["grade"],
    }
    save_history(record)

    # 4. Always render normal result page with annotated image
    return render_template(
        "result.html",
        image_url=f"/static/uploads/{jpg_name}",
        annotated_url=f"/static/output/{annotated_name}",
        detections=detections,
        summary=summary,
        eco=eco,
        num_items=len(detections),
        scan_id=uid,
        four_streams=FOUR_STREAMS,
        uncertain_items=uncertain_items,
    )


@app.route("/dashboard")
def dashboard():
    history = load_history_sorted()
    total_scans = len(history)
    total_items = sum(h.get("num_items", 0) for h in history)

    material_totals = {}
    for h in history:
        for label, count in h.get("materials", {}).items():
            material_totals[label] = material_totals.get(label, 0) + count

    avg_score = round(
        sum(h.get("eco_score", 0) for h in history) / total_scans, 1
    ) if total_scans else 0

    reports = load_reports()
    rs = report_summary(limit=5)

    report_category_totals = {}
    for r in reports:
        cat = (r.get("category") or "mixed").lower()
        report_category_totals[cat] = report_category_totals.get(cat, 0) + 1

    return render_template(
        "dashboard.html",
        history=history,
        total_scans=total_scans,
        total_items=total_items,
        material_totals=material_totals,
        avg_score=avg_score,
        four_streams=FOUR_STREAMS,
        open_count=rs["open_count"],
        verified_count=rs["verified_count"],
        resolved_count=rs["resolved_count"],
        total_reports=rs["total_reports"],
        recent_reports=rs["recent_reports"],
        report_category_totals=report_category_totals,
    )


@app.route("/history")
def history_view():
    history = load_history_sorted()
    return render_template("history.html", history=history)


@app.route("/scan/<scan_id>")
def scan_detail(scan_id):
    history = load_history()
    record = next((h for h in history if h.get("id") == scan_id), None)
    if not record:
        return redirect(url_for("history_view"))

    summary = {}
    for mat, cnt in record.get("materials", {}).items():
        info = get_disposal_info(mat)
        summary[mat] = {"count": cnt, **info}

    return render_template("scan_detail.html", record=record, summary=summary)


@app.route("/delete/<scan_id>", methods=["POST"])
def delete_scan(scan_id):
    history = load_history()
    record = next((h for h in history if h.get("id") == scan_id), None)

    if record:
        for key, folder in [("filename", UPLOAD_FOLDER), ("annotated", OUTPUT_FOLDER)]:
            fname = record.get(key)
            if fname:
                fpath = os.path.join(folder, fname)
                if os.path.exists(fpath):
                    try:
                        os.remove(fpath)
                    except Exception as e:
                        print(f"[delete] Could not remove {fpath}: {e}")

        history = [h for h in history if h.get("id") != scan_id]
        with open(HISTORY_FILE, "w") as f:
            json.dump(history, f, indent=2)

    ref = request.referrer or url_for("history_view")
    return redirect(ref)


@app.route("/guide")
def guide():
    from utils.disposal import DISPOSAL_MAP
    return render_template(
        "guide.html",
        materials=DISPOSAL_MAP,
        four_streams=FOUR_STREAMS,
    )


@app.route("/api/stats")
def api_stats():
    rs = report_summary()
    return jsonify({
        "total_scans": len(load_history()),
        "history": load_history(),
        "total_reports": rs["total_reports"],
    })


@app.route("/reset", methods=["POST"])
def reset():
    ensure_folders()
    with open(HISTORY_FILE, "w") as f:
        json.dump([], f)
    return redirect(url_for("dashboard"))


# ------------------------------------------------------------
# MCW optional confirmation + community reports
# ------------------------------------------------------------
@app.route("/confirm", methods=["GET", "POST"])
def confirm_item():
    class_name = request.values.get("class_name", "unknown")
    confirmed = request.method == "POST"
    stream_key = request.form.get("stream") if confirmed else None
    stream = FOUR_STREAMS.get(stream_key) if stream_key else None

    return render_template(
        "confirm.html",
        class_name=class_name,
        confidence=request.args.get("confidence"),
        stream=stream,
        streams=FOUR_STREAMS,
        four_streams=FOUR_STREAMS,
        confirmed=confirmed,
    )


@app.route("/report", methods=["GET", "POST"])
def report_issue():
    if request.method == "POST":
        ensure_folders()
        reports = load_reports()

        photo = request.files.get("photo")
        photo_path = ""
        if photo and photo.filename:
            safe_name = os.path.basename(photo.filename)
            photo_path = f"static/uploads/{uuid.uuid4().hex}_{safe_name}"
            photo.save(photo_path)

        reports.append({
            "id": str(uuid.uuid4())[:8],
            "issue_type": request.form.get("issue_type", "waste_accumulation"),
            "category": request.form.get("category", "mixed"),
            "location": request.form.get("location", "").strip(),
            "note": request.form.get("note", "").strip(),
            "photo": photo_path,
            "status": "Open",
            "timestamp": datetime.now().isoformat(timespec="seconds"),
        })
        save_reports(reports)
        return redirect(url_for("report_issue", submitted=1))

    return render_template(
        "report.html",
        submitted=request.args.get("submitted"),
        four_streams=FOUR_STREAMS,
    )


@app.route("/coordinator")
def coordinator_dashboard():
    rs = report_summary(limit=50)
    return render_template(
        "reports_admin.html",
        reports=rs["recent_reports"],
        open_count=rs["open_count"],
        verified_count=rs["verified_count"],
        resolved_count=rs["resolved_count"],
        four_streams=FOUR_STREAMS,
    )


@app.route("/report/<report_id>/status/<status>", methods=["POST"])
def update_report_status(report_id, status):
    if status not in ("Open", "Verified", "Resolved"):
        abort(400)

    reports = load_reports()
    for r in reports:
        if r.get("id") == report_id:
            r["status"] = status
            break
    save_reports(reports)
    return redirect(url_for("coordinator_dashboard"))


if __name__ == "__main__":
    ensure_folders()
    print("=" * 50)
    print("  EcoSort AI — starting up")
    print(f"  HEIC support: {'enabled' if HEIF_SUPPORTED else 'not installed'}")
    print(f"  Human-confirm threshold: {CONF_THRESHOLD}")
    print("=" * 50)
    app.run(debug=True, port=5000)