import json
from news.sources import get_all_sources, fetch_source_bundle


def main():
    out = []
    for s in get_all_sources():
        try:
            out.append(fetch_source_bundle(s))
        except Exception as e:
            out.append({
                "source": s,
                "latest": {"items": [], "error": str(e)},
                "popular": {"items": [], "error": str(e)},
            })
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

