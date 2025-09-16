from flask import Flask, render_template, jsonify, request
from news.sources import get_all_sources, fetch_source_bundle

app = Flask(__name__)


@app.route("/")
def index():
    sources = get_all_sources()
    category = request.args.get("cat") or None
    bundles = []
    banner_bundles = []
    for src in sources:
        try:
            bundles.append(fetch_source_bundle(src, category=category))
        except Exception as e:
            bundles.append({
                "source": src,
                "latest": {"items": [], "error": str(e)},
                "popular": {"items": [], "error": str(e)},
            })
    # 별도: 배너는 카테고리와 무관하게 '인기' 고정으로 사용
    for src in sources:
        try:
            banner_bundles.append(fetch_source_bundle(src, category=None))
        except Exception as e:
            banner_bundles.append({
                "source": src,
                "latest": {"items": [], "error": str(e)},
                "popular": {"items": [], "error": str(e)},
            })

    latest_items = []
    popular_items = []
    issues = []
    for b in bundles:
        src_meta = b.get("source", {})
        latest = b.get("latest", {})
        popular = b.get("popular", {})
        for it in latest.get("items", []):
            item = dict(it)
            item["source"] = src_meta
            latest_items.append(item)
        for it in popular.get("items", []):
            item = dict(it)
            item["source"] = src_meta
            popular_items.append(item)
        # collect issues if any
        err_msgs = []
        if latest.get("error"):
            err_msgs.append(latest.get("error"))
        if popular.get("error"):
            err_msgs.append(popular.get("error"))
        if err_msgs:
            issues.append({
                "source": src_meta,
                "errors": err_msgs,
            })
    return render_template(
        "index.html",
        latest_items=latest_items,
        popular_items=popular_items,
        issues=issues,
        selected_cat=category or "all",
        banner_popular_items=[
            dict({**it, "source": bb.get("source", {})})
            for bb in banner_bundles
            for it in bb.get("popular", {}).get("items", [])
        ],
    )


@app.route("/api/news")
def api_news():
    sources = get_all_sources()
    category = request.args.get("cat") or None
    data = []
    for src in sources:
        try:
            data.append(fetch_source_bundle(src, category=category))
        except Exception as e:
            data.append({
                "source": src,
                "latest": {"items": [], "error": str(e)},
                "popular": {"items": [], "error": str(e)},
            })
    return jsonify(data)


if __name__ == "__main__":
    # In sandboxed environments, Flask debugger can require shared memory.
    # Run without debug/reloader to avoid permission issues.
    app.run(host="0.0.0.0", port=8000, debug=True, use_reloader=False)
