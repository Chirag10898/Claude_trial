import csv
import io
from flask import Flask, Response, jsonify, render_template, request

from db import filter_new, init_db, mark_seen, reset_seen
from scraper import search_jobs

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/search", methods=["POST"])
def search():
    data = request.get_json(force=True) or {}
    keywords = str(data.get("keywords", "")).strip()
    location = str(data.get("location", "")).strip()

    if not keywords:
        return jsonify({"error": "Keywords are required."}), 400

    try:
        jobs = search_jobs(keywords, location)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    all_urls = [j["url"] for j in jobs if j["url"]]
    new_urls = filter_new(all_urls)
    mark_seen(list(new_urls))

    new_jobs = [j for j in jobs if j["url"] in new_urls]

    return jsonify({
        "jobs":  new_jobs,
        "total": len(jobs),
        "new":   len(new_jobs),
    })


@app.route("/export", methods=["POST"])
def export():
    jobs = request.get_json(force=True) or []
    fields = ["title", "company", "location", "salary", "date_posted", "languages", "url", "site"]

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(jobs)

    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=jobs.csv"},
    )


@app.route("/reset", methods=["POST"])
def reset():
    reset_seen()
    return jsonify({"message": "Seen job history cleared."})


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5001)
