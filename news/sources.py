from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional
from urllib.parse import urljoin

from .fetch import http_get
from .parse import (
    parse_rss_items,
    extract_links_under_heading,
    extract_top_headlines,
    NewsItem,
    extract_og_image,
    extract_main_image,
)


@dataclass
class Source:
    name: str
    slug: str
    base_url: str
    rss_candidates: List[str]
    popular_headings: List[str]
    category_rss: Dict[str, List[str]] | None = None
    category_paths: Dict[str, str] | None = None


def _sources() -> List[Source]:
    return [
        Source(
            name="조선일보",
            slug="chosun",
            base_url="https://www.chosun.com/",
            # Known Arc RSS pattern for many Korean outlets; will try-best.
            rss_candidates=[
                "https://www.chosun.com/arc/outboundfeeds/rss/?outputType=xml",
                "https://www.chosun.com/arc/outboundfeeds/rss/category/news/?outputType=xml",
            ],
            popular_headings=["많이 본", "인기", "랭킹"],
            category_rss={
                "politics": [
                    "https://www.chosun.com/arc/outboundfeeds/rss/category/politics/?outputType=xml",
                ],
                "economy": [
                    "https://www.chosun.com/arc/outboundfeeds/rss/category/economy/?outputType=xml",
                    "https://www.chosun.com/arc/outboundfeeds/rss/category/business/?outputType=xml",
                ],
                "sports": [
                    "https://www.chosun.com/arc/outboundfeeds/rss/category/sports/?outputType=xml",
                ],
                "entertainment": [
                    "https://www.chosun.com/arc/outboundfeeds/rss/category/entertainments/?outputType=xml",
                    "https://www.chosun.com/arc/outboundfeeds/rss/category/entertainment/?outputType=xml",
                ],
            },
            category_paths={
                "politics": "/politics/",
                "economy": "/economy/",
                "sports": "/sports/",
                "entertainment": "/entertainments/",
            },
        ),
        Source(
            name="한겨레",
            slug="hani",
            base_url="https://www.hani.co.kr/",
            rss_candidates=[
                "https://www.hani.co.kr/rss/lead/",
                "https://www.hani.co.kr/rss/",
            ],
            popular_headings=["많이 본", "인기", "랭킹"],
            category_rss={
                "politics": ["https://www.hani.co.kr/rss/politics/"],
                "economy": ["https://www.hani.co.kr/rss/economy/"],
                "sports": ["https://www.hani.co.kr/rss/sports/"],
                "entertainment": ["https://www.hani.co.kr/rss/culture/", "https://www.hani.co.kr/rss/entertainment/"],
            },
            category_paths={
                "politics": "/politics/",
                "economy": "/economy/",
                "sports": "/sports/",
                "entertainment": "/culture/",
            },
        ),
        Source(
            name="경향신문",
            slug="khan",
            base_url="https://www.khan.co.kr/",
            rss_candidates=[
                "https://www.khan.co.kr/rss/rssdata/kh_news.xml",
                "https://www.khan.co.kr/rss/",
            ],
            popular_headings=["많이 본", "인기", "랭킹"],
            category_rss={
                "politics": ["https://www.khan.co.kr/rss/rssdata/kh_politics.xml"],
                "economy": ["https://www.khan.co.kr/rss/rssdata/kh_economy.xml"],
                "sports": ["https://www.khan.co.kr/rss/rssdata/kh_sports.xml"],
                "entertainment": ["https://www.khan.co.kr/rss/rssdata/kh_entertainment.xml", "https://www.khan.co.kr/rss/rssdata/kh_culture.xml"],
            },
            category_paths={
                "politics": "/politics/",
                "economy": "/economy/",
                "sports": "/sports/",
                "entertainment": "/entertainment/",
            },
        ),
    ]


def get_all_sources() -> List[Dict]:
    return [
        {"name": s.name, "slug": s.slug, "base_url": s.base_url}
        for s in _sources()
    ]


def _fetch_latest_by_rss(src: Source, limit: int = 20, category: Optional[str] = None) -> List[NewsItem]:
    candidates: List[str] = []
    if category and src.category_rss and src.category_rss.get(category):
        candidates.extend(src.category_rss.get(category, []))
    candidates.extend(src.rss_candidates)
    for url in candidates:
        try:
            resp = http_get(url)
            items = parse_rss_items(resp.text, limit=limit)
            if items:
                # Ensure absolute URLs
                for it in items:
                    if it.url.startswith("/"):
                        it.url = urljoin(src.base_url, it.url)
                    if getattr(it, "image", None):
                        if it.image.startswith("/"):
                            it.image = urljoin(src.base_url, it.image)
                        elif it.image.startswith("//"):
                            it.image = "https:" + it.image
                return items
        except Exception:
            continue
    # Fallback to homepage parsing
    try:
        page_url = src.base_url
        if category and src.category_paths and src.category_paths.get(category):
            page_url = urljoin(src.base_url, src.category_paths[category])
        resp = http_get(page_url)
        items = extract_top_headlines(resp.text, limit=limit)
        for it in items:
            if it.url.startswith("/"):
                it.url = urljoin(src.base_url, it.url)
            if getattr(it, "image", None):
                if it.image.startswith("/"):
                    it.image = urljoin(src.base_url, it.image)
                elif it.image.startswith("//"):
                    it.image = "https:" + it.image
        return items
    except Exception:
        return []


def _fetch_popular_by_heading(src: Source, limit: int = 15, category: Optional[str] = None) -> List[NewsItem]:
    try:
        page_url = src.base_url
        if category and src.category_paths and src.category_paths.get(category):
            page_url = urljoin(src.base_url, src.category_paths[category])
        resp = http_get(page_url)
        items = extract_links_under_heading(resp.text, heading_keywords=src.popular_headings, limit=limit)
        for it in items:
            if it.url.startswith("/"):
                it.url = urljoin(src.base_url, it.url)
            if getattr(it, "image", None):
                if it.image.startswith("/"):
                    it.image = urljoin(src.base_url, it.image)
                elif it.image.startswith("//"):
                    it.image = "https:" + it.image
        return items
    except Exception:
        return []


def fetch_source_bundle(src_meta: Dict, category: Optional[str] = None) -> Dict:
    # Find the Source object by slug
    source: Optional[Source] = next((s for s in _sources() if s.slug == src_meta.get("slug")), None)
    if not source:
        raise ValueError("Unknown source")
    latest_items = _fetch_latest_by_rss(source, category=category)
    popular_items = _fetch_popular_by_heading(source, category=category)

    # 보강: 이미지가 없는 항목은 HTML 파싱으로 대표 이미지 추출(우선), 실패 시 og:image 사용
    def _augment_with_html_images(items: List[NewsItem], max_fetch: int = 8):
        fetched = 0
        for it in items:
            if getattr(it, "image", None):
                continue
            if fetched >= max_fetch:
                break
            try:
                resp = http_get(it.url)
                found = extract_main_image(resp.text) or extract_og_image(resp.text)
                if found:
                    if found.startswith("//"):
                        found = "https:" + found
                    if found.startswith("/") or found.startswith("./"):
                        found = urljoin(it.url, found)
                    it.image = found
                fetched += 1
            except Exception:
                continue

    _augment_with_html_images(latest_items)
    _augment_with_html_images(popular_items)
    return {
        "source": {"name": source.name, "slug": source.slug, "base_url": source.base_url},
        "latest": {"items": [it.__dict__ for it in latest_items]},
        "popular": {"items": [it.__dict__ for it in popular_items]},
    }
