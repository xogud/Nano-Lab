from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional
import json

import feedparser
from bs4 import BeautifulSoup


@dataclass
class NewsItem:
    title: str
    url: str
    summary: Optional[str] = None
    published: Optional[str] = None
    image: Optional[str] = None


def _pick_src_from_img_tag(img) -> Optional[str]:
    if not img:
        return None
    # Common lazy-load attributes
    for attr in ("src", "data-src", "data-original", "data-lazy-src", "data-srcset", "data-original-src"):
        val = img.get(attr)
        if val and isinstance(val, str):
            # For srcset-like values, take the first URL token
            if "," in val or " " in val:
                first = val.split(",")[0].strip().split(" ")[0]
                if first:
                    return first
            return val.strip()
    # srcset: pick the first URL
    srcset = img.get("srcset")
    if srcset and isinstance(srcset, str):
        first = srcset.split(",")[0].strip().split(" ")[0]
        if first:
            return first
    return None


def _extract_img_from_entry(e) -> Optional[str]:
    # 1) media_thumbnail / media_content (Yahoo Media RSS)
    thumbs = getattr(e, "media_thumbnail", None) or e.get("media_thumbnail") if hasattr(e, "get") else None
    if thumbs and isinstance(thumbs, list):
        for t in thumbs:
            url = (t.get("url") or t.get("href")) if isinstance(t, dict) else None
            if url:
                return url
    medias = getattr(e, "media_content", None) or e.get("media_content") if hasattr(e, "get") else None
    if medias and isinstance(medias, list):
        for m in medias:
            url = (m.get("url") or m.get("href")) if isinstance(m, dict) else None
            if url:
                return url
    # 2) enclosures/links with image type
    links = getattr(e, "links", None) or e.get("links") if hasattr(e, "get") else None
    if links and isinstance(links, list):
        for l in links:
            if not isinstance(l, dict):
                continue
            rel = (l.get("rel") or "").lower()
            type_ = (l.get("type") or "").lower()
            href = l.get("href")
            if href and (rel == "enclosure" or type_.startswith("image/")):
                return href
    enclosures = getattr(e, "enclosures", None) or e.get("enclosures") if hasattr(e, "get") else None
    if enclosures and isinstance(enclosures, list):
        for enc in enclosures:
            if not isinstance(enc, dict):
                continue
            type_ = (enc.get("type") or "").lower()
            href = enc.get("href")
            if href and type_.startswith("image/"):
                return href
    # 3) content/summary HTML
    for key in ("content",):
        content = getattr(e, key, None) or e.get(key) if hasattr(e, "get") else None
        if content:
            parts = content if isinstance(content, list) else [content]
            for part in parts:
                html = part.get("value") if isinstance(part, dict) else None
                if not html:
                    continue
                try:
                    soup = BeautifulSoup(html, "lxml")
                    img = soup.find("img")
                    src = _pick_src_from_img_tag(img)
                    if src:
                        return src
                except Exception:
                    pass
    summary = getattr(e, "summary", None) or e.get("summary") if hasattr(e, "get") else None
    if summary:
        try:
            soup = BeautifulSoup(summary, "lxml")
            img = soup.find("img")
            src = _pick_src_from_img_tag(img)
            if src:
                return src
        except Exception:
            pass
    return None


def extract_og_image(html: str) -> Optional[str]:
    try:
        soup = BeautifulSoup(html, "lxml")
        # Open Graph
        og = (
            soup.find("meta", attrs={"property": "og:image"})
            or soup.find("meta", attrs={"name": "og:image"})
            or soup.find("meta", attrs={"property": "og:image:secure_url"})
            or soup.find("meta", attrs={"name": "og:image:secure_url"})
        )
        if og and og.get("content"):
            return og.get("content").strip()
        # Twitter Card
        tw = (
            soup.find("meta", attrs={"property": "twitter:image"})
            or soup.find("meta", attrs={"name": "twitter:image"})
            or soup.find("meta", attrs={"property": "twitter:image:src"})
            or soup.find("meta", attrs={"name": "twitter:image:src"})
        )
        if tw and tw.get("content"):
            return tw.get("content").strip()
        # Link rel image_src
        link = soup.find("link", attrs={"rel": ["image_src", "thumbnail"]})
        if link and link.get("href"):
            return link.get("href").strip()
        # JSON-LD ImageObject or image field
        for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
            try:
                data = json.loads(script.string or "{}")
            except Exception:
                continue
            candidates = []
            if isinstance(data, list):
                candidates = data
            else:
                candidates = [data]
            for obj in candidates:
                if not isinstance(obj, dict):
                    continue
                img = obj.get("image") or obj.get("thumbnailUrl")
                if not img:
                    continue
                # image can be string, list, or dict with url
                if isinstance(img, str):
                    return img
                if isinstance(img, list) and img:
                    if isinstance(img[0], str):
                        return img[0]
                    if isinstance(img[0], dict) and img[0].get("url"):
                        return img[0]["url"]
                if isinstance(img, dict) and img.get("url"):
                    return img["url"]
    except Exception:
        return None
    return None


def _parse_int(val: Optional[str]) -> Optional[int]:
    if not val:
        return None
    try:
        return int(str(val).strip().rstrip('px'))
    except Exception:
        return None


def _score_img_tag(img) -> int:
    # Higher is better
    score = 0
    w = _parse_int(img.get('width')) or 0
    h = _parse_int(img.get('height')) or 0
    if w and h:
        score += min(w, 1200) * min(h, 1200)
    # Favor figures/photos
    p = img.find_parent(['figure', 'picture', 'div', 'section'])
    def _txt(x):
        return ' '.join((x or '').split()).lower()
    cls = _txt(' '.join(img.get('class', []) if isinstance(img.get('class'), list) else [img.get('class') or '']))
    pid = _txt((img.get('id') or ''))
    pcls = _txt(' '.join(p.get('class', []) if p and isinstance(p.get('class'), list) else [p.get('class') or ''] if p else ''))
    pid2 = _txt(p.get('id') if p and p.get('id') else '')
    for t in (cls, pid, pcls, pid2):
        if any(k in t for k in ('photo', 'image', 'img', 'article', 'news', 'figure', 'detail', 'story')):
            score += 5000
    # Bonus if srcset provided
    if img.get('srcset') or img.get('data-srcset'):
        score += 3000
    return score


def extract_main_image(html: str) -> Optional[str]:
    """Extract likely main article image from HTML body.

    Heuristics: search within article-like containers, favor large images,
    prefer images inside figure/photo containers. Falls back to global img tags.
    """
    try:
        soup = BeautifulSoup(html, 'lxml')
    except Exception:
        return None

    # Containers likely to hold article content
    containers = []
    containers.extend(soup.find_all('article'))
    containers.extend(soup.find_all(attrs={'role': 'article'}))
    # Heuristic by id/class
    import re as _re
    pat = _re.compile(r'(article|news|content|detail|story|view)', _re.I)
    for tag in soup.find_all(['div', 'section']):
        id_ = (tag.get('id') or '')
        cls = ' '.join(tag.get('class') or [])
        if pat.search(id_) or pat.search(cls):
            containers.append(tag)

    def pick_from(scope):
        candidates = []
        for img in scope.find_all('img'):
            src = _pick_src_from_img_tag(img)
            if not src or src.startswith('data:'):
                continue
            low = ('sprite' in src) or ('logo' in src) or ('icon' in src) or ('ad' in src) or ('banner' in src)
            if low:
                continue
            w = _parse_int(img.get('width')) or 0
            h = _parse_int(img.get('height')) or 0
            if (w and w < 60) or (h and h < 60):
                continue
            candidates.append((img, src, _score_img_tag(img)))
        if not candidates:
            return None
        candidates.sort(key=lambda x: x[2], reverse=True)
        return candidates[0][1]

    # Search in containers first
    for c in containers:
        src = pick_from(c)
        if src:
            return src

    # Fallback: whole document
    return pick_from(soup)


def parse_rss_items(xml_text: str, *, limit: int = 20) -> List[NewsItem]:
    parsed = feedparser.parse(xml_text)
    items: List[NewsItem] = []
    for e in parsed.entries[:limit]:
        title = getattr(e, "title", "").strip()
        link = getattr(e, "link", "").strip()
        summary = getattr(e, "summary", None)
        published = getattr(e, "published", None)
        image = _extract_img_from_entry(e)
        if title and link:
            items.append(NewsItem(title=title, url=link, summary=summary, published=published, image=image))
    return items


def extract_links_under_heading(html: str, *, heading_keywords: list[str], limit: int = 20) -> List[NewsItem]:
    soup = BeautifulSoup(html, "lxml")
    # Find a heading that contains any keyword (Korean: 많이 본, 인기, 랭킹 등)
    heading = None
    pattern = re.compile("|".join(map(re.escape, heading_keywords)))
    for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5", "strong", "span", "p"], string=True):
        text = tag.get_text(strip=True)
        if pattern.search(text or ""):
            heading = tag
            break
    if not heading:
        # fallback: search by aria-label
        for tag in soup.find_all(attrs={"aria-label": pattern}):
            heading = tag
            break
    if not heading:
        return []
    # Collect links within the same section/container
    container = heading.find_parent(["section", "div", "aside"]) or heading.parent
    links: List[NewsItem] = []
    if container:
        for a in container.find_all("a", href=True):
            title = a.get_text(strip=True)
            href = a["href"].strip()
            if not title or not href:
                continue
            # Try to find a nearby thumbnail image
            img_tag = a.find("img") or (a.parent.find("img") if a.parent else None)
            img_src = _pick_src_from_img_tag(img_tag)
            links.append(NewsItem(title=title, url=href, image=img_src))
            if len(links) >= limit:
                break
    return links


def extract_top_headlines(html: str, *, limit: int = 20) -> List[NewsItem]:
    soup = BeautifulSoup(html, "lxml")
    # Heuristic: gather prominent anchor tags likely to be headlines
    candidates = []
    selectors = [
        "h2 a", "h3 a", "h4 a",
        "a.headline", "a.story-title", "a.link_txt", "a.tit", "a.tit_wrap a",
        "li a", "div a"
    ]
    seen = set()
    for sel in selectors:
        for a in soup.select(sel):
            if not a or not a.get("href"):
                continue
            title = a.get_text(strip=True)
            href = a.get("href").strip()
            key = (title, href)
            if not title or key in seen:
                continue
            seen.add(key)
            img_tag = a.find("img") or (a.parent.find("img") if a.parent else None)
            img_src = _pick_src_from_img_tag(img_tag)
            candidates.append(NewsItem(title=title, url=href, image=img_src))
            if len(candidates) >= limit:
                return candidates
    return candidates
