# -*- coding: utf-8 -*-
"""중복을 걷어 낸 글 인덱스와 샘플 본문·이미지 패턴을 만든다."""

from __future__ import annotations

import html
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INDEX = ROOT / "data" / "index"
INDEX.mkdir(parents=True, exist_ok=True)

CATS = {
    "1": {"name": "메뉴 추천", "parent": None, "role": "게시판"},
    "7": {"name": "구분선", "parent": "1", "role": "구분선"},
    "8": {"name": "따뜻한 레시피", "parent": None, "role": "게시판"},
    "10": {"name": "구분선", "parent": "8", "role": "구분선"},
    "13": {"name": "유용한 음식정보", "parent": None, "role": "게시판"},
    "14": {"name": "요리팁", "parent": "13", "role": "하위 게시판"},
    "15": {"name": "식재료 보관법", "parent": "13", "role": "하위 게시판"},
    "16": {"name": "푸드 리뷰", "parent": "13", "role": "하위 게시판"},
}


def unescape(text: str) -> str:
    text = html.unescape(text)
    text = text.replace("\u00a0", " ").replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def extract_post(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8", errors="replace")
    start = raw.find('<div class="se-main-container">')
    end = raw.find("<!-- SE_DOC_FOOTER_START -->", start)
    if start < 0:
        return {"components": [], "text": "", "images": []}
    block = raw[start:end if end > start else start + 200000]
    chunks = re.split(r'<div class="se-component ', block)[1:]
    components = []
    for chunk in chunks:
        kind = chunk.split(" ", 1)[0].strip()
        body = chunk
        texts = [unescape(t) for t in re.findall(r"<span[^>]*>(.*?)</span>", body, flags=re.S)]
        texts = [t for t in texts if t and t != "​"]
        images = re.findall(r'data-linkdata=\'(\{.*?\})\'', body)
        srcs = []
        prompts = []
        for blob in images:
            try:
                data = json.loads(html.unescape(blob))
            except json.JSONDecodeError:
                continue
            src = data.get("src") or ""
            srcs.append(src)
            name = src.rsplit("/", 1)[-1]
            prompt = re.sub(r"_[0-9a-f-]{8,}.*$", "", name)
            prompt = re.sub(r"^j_\d+_", "", prompt)
            prompt = urllib_unquote(prompt)
            prompts.append(prompt)
        quote = "se-quotation" in kind or "se-quote" in body
        components.append(
            {
                "type": "quote" if quote else kind.replace("se-", ""),
                "text": " ".join(texts)[:800],
                "images": srcs,
                "prompts": prompts,
            }
        )
    paragraphs = []
    for comp in components:
        if comp["text"]:
            paragraphs.append(comp["text"])
    return {"components": components, "text": "\n".join(paragraphs), "images": [i for c in components for i in c["images"]]}


def urllib_unquote(value: str) -> str:
    from urllib.parse import unquote

    return unquote(value).replace("_", " ").strip()


def main() -> None:
    posts = json.loads((RAW / "posts.json").read_text(encoding="utf-8"))
    seen = set()
    unique = []
    for post in posts:
        if post["logNo"] in seen:
            continue
        seen.add(post["logNo"])
        cat = CATS.get(str(post.get("categoryNo")), {})
        unique.append(
            {
                "logNo": post["logNo"],
                "title": post["titleDecoded"].replace("+", " ").strip().strip('"'),
                "date": post.get("addDate"),
                "categoryNo": str(post.get("categoryNo")),
                "category": cat.get("name", ""),
                "parentCategoryNo": str(post.get("parentCategoryNo") or ""),
                "commentCount": post.get("commentCount") or "0",
                "url": f"https://blog.naver.com/food_index/{post['logNo']}",
            }
        )

    (INDEX / "posts.json").write_text(
        json.dumps(unique, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = ["# 기존 글 인덱스", "", f"총 {len(unique)}편. 같은 제목·같은 소재는 다시 쓰지 않는다.", ""]
    current = None
    for post in unique:
        if post["category"] != current:
            current = post["category"]
            lines += ["", f"## {current} ({post['categoryNo']})", ""]
        lines.append(f"- {post['date']} | {post['title']} | {post['url']}")
    (INDEX / "posts.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    samples = []
    for path in sorted(RAW.glob("post_*.html")):
        log_no = path.stem.replace("post_", "")
        meta = next((p for p in unique if p["logNo"] == log_no), {"title": "", "category": ""})
        extracted = extract_post(path)
        types = [c["type"] for c in extracted["components"] if c["type"] != "text" or c["text"]]
        samples.append(
            {
                "logNo": log_no,
                "title": meta.get("title"),
                "category": meta.get("category"),
                "componentTypes": types[:40],
                "imageCount": len(extracted["images"]),
                "prompts": [p for c in extracted["components"] for p in c["prompts"]][:8],
                "text": extracted["text"][:3500],
            }
        )
    (INDEX / "samples.json").write_text(
        json.dumps(samples, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("unique", len(unique))
    print("cats", Counter(p["category"] for p in unique))
    print("samples", len(samples))


if __name__ == "__main__":
    main()
