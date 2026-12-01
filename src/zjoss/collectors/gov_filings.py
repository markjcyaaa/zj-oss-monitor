# -*- coding: utf-8 -*-
"""采集浙江网信网“生成式人工智能服务已备案（登记）信息公告”。

用法：
    python -m src.zjoss.cli collect-supp --task gov
    python -m src.zjoss.collectors.gov_filings --list
"""
产出目录：data/gov_filings/
    index.json / index.csv          公告索引（按公告日期升序）
    announcements/<日期>_<短标题>/   每篇公告
        page.html                   原文存档
        meta.json                   标题、日期、新增/累计数、图片清单
        images/                     公告正文图片（备案模型表格）
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "gov_filings"
ANN = OUT / "announcements"

COLUMNS = ["1673567", "1694583", "1228998798"]  # 工作动态、备案专栏、通知公告
BASE = "https://www.zjwx.gov.cn"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
SLEEP = 1.5


def log(msg: str) -> None:
    print(msg, flush=True)


def norm_title(t: str) -> str:
    t = t.replace("（", "(").replace("）", ")")
    return re.sub(r"\s+", "", t)


def crawl_column(ctx, col: str) -> list[dict]:
    """翻页抓取一个栏目的全部条目。"""
    url = f"{BASE}/col/col{col}/index.html"
    page = ctx.new_page()
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_selector(".page-content li", timeout=30000)
    seen: dict[str, dict] = {}
    page_no = 1
    while page_no <= 60:
        items = page.eval_on_selector_all(
            ".page-content li",
            "els => els.map(e => ({title: e.querySelector('a')?.textContent.trim() || '',"
            " href: e.querySelector('a')?.getAttribute('href') || '',"
            " date: e.querySelector('span')?.textContent.trim() || ''}))",
        )
        for it in items:
            if it["href"] and it["title"]:
                seen[it["href"]] = it
        log(f"  {col} 第 {page_no} 页：{len(items)} 条，累计 {len(seen)}")
        nxt = page.query_selector(".layui-laypage-next")
        if not nxt or "layui-disabled" in (nxt.get_attribute("class") or ""):
            break
        first = items[0]["href"] if items else ""
        nxt.click()
        try:
            page.wait_for_function(
                "prev => document.querySelector('.page-content a')?.getAttribute('href') !== prev",
                arg=first, timeout=20000,
            )
        except Exception:
            time.sleep(3)
        page_no += 1
    page.close()
    return list(seen.values())


def build_queue(ctx) -> list[dict]:
    """合并三个栏目的备案公告，按日期去重，优先使用站内可访问链接。"""
    all_rows: list[dict] = []
    for col in COLUMNS:
        cache = OUT / f"list_col{col}.json"
        if cache.exists():
            rows = json.loads(cache.read_text(encoding="utf-8"))
            log(f"  读取缓存 {cache.name}：{len(rows)} 条")
        else:
            rows = crawl_column(ctx, col)
            cache.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        for r in rows:
            r["col"] = col
            r["url"] = urljoin(BASE, r["href"]) if not r["href"].startswith("http") else r["href"]
        all_rows.extend(rows)

    picked: dict[tuple[str, str], dict] = {}
    for r in all_rows:
        t = r["title"]
        if "生成式人工智能" not in t or "信息公告" not in t:
            continue
        key = (r["date"], norm_title(t))
        r["priority"] = 0 if ("zjwx.gov.cn" in r["url"]) else 9
        old = picked.get(key)
        if old is None or r["priority"] < old["priority"]:
            picked[key] = r

    queue = sorted(picked.values(), key=lambda x: (x["date"], x["title"]))
    (OUT / "queue.json").write_text(json.dumps(queue, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"  合并后待下载公告：{len(queue)} 篇（去重后）")
    return queue


def safe_name(s: str, limit: int = 60) -> str:
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", s)
    s = re.sub(r"\s+", "", s)
    return s[:limit].strip("_") or "untitled"


def as_of_date(title: str, published: str) -> str:
    m = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", title)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return published


def parse_counts(text: str) -> tuple[int | None, int | None]:
    new = re.search(r"新增\s*(\d+)\s*款", text)
    cum = re.search(r"累计已完成\s*(\d+)\s*款", text)
    return (int(new.group(1)) if new else None, int(cum.group(1)) if cum else None)


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def download_binary(ctx, url: str, path: Path) -> dict:
    """带断点续传的二进制下载。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.stat().st_size if path.exists() else 0
    headers = {"Range": f"bytes={existing}-"} if existing else {}
    r = ctx.request.get(url, headers=headers, timeout=120000)
    status = r.status
    if status not in (200, 206):
        raise RuntimeError(f"HTTP {status}")
    body = r.body()
    if status == 206 and existing:
        if len(body) == 0:
            return {"file": str(path.relative_to(OUT)).replace("\\", "/"), "bytes": existing,
                    "sha256": sha256(path.read_bytes()), "resumed": True}
        with path.open("ab") as f:
            f.write(body)
    else:
        path.write_bytes(body)
    data = path.read_bytes()
    return {"file": str(path.relative_to(OUT)).replace("\\", "/"), "bytes": len(data),
            "sha256": sha256(data), "content_type": r.headers.get("content-type", ""),
            "resumed": bool(existing)}


def fetch_article(ctx, item: dict) -> dict:
    title = item["title"]
    published = item["date"]
    date = as_of_date(title, published)
    folder = ANN / f"{date}_{safe_name(title)}"
    meta_path = folder / "meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        files = [x["file"] for x in (meta.get("images", []) + meta.get("attachments", [])) if not x.get("error")]
        if files and all((OUT / f).exists() for f in files):
            log(f"  跳过（已存在）：{folder.name}")
            return meta

    page = ctx.new_page()
    page.goto(item["url"], wait_until="domcontentloaded", timeout=60000)
    try:
        page.wait_for_selector(".art_con", timeout=30000)
    except Exception:
        log(f"  警告：未找到正文容器 {item['url']}")
    data = page.evaluate(
        """() => {
            const meta = n => document.querySelector(`meta[name="${n}"]`)?.content || '';
            const box = document.querySelector('.art_con') || document.querySelector('#js_content') || document.body;
            const imgs = Array.from(box.querySelectorAll('img')).map(i => i.getAttribute('src')).filter(Boolean)
                .filter(s => !/\\/icons?\\//i.test(s) && !/attach\\.png$/i.test(s));
            const links = Array.from(box.querySelectorAll('a[href]')).map(a => ({href: a.getAttribute('href'), text: a.textContent.trim()}))
                .filter(x => /\\.(pdf|docx?|xlsx?|wps|et|dps|ofd|zip|rar)(\\?|$)/i.test(x.href || ''));
            return {title: meta('ArticleTitle'), published: meta('PubDate'), text: box.innerText,
                    imgs, links};
        }"""
    )
    html = page.content()
    page.close()

    folder.mkdir(parents=True, exist_ok=True)
    (folder / "page.html").write_text(html, encoding="utf-8")

    new_n, cum_n = parse_counts(data.get("text", ""))
    images = []
    for i, src in enumerate(data.get("imgs", []), 1):
        if src.startswith("data:"):
            continue
        url = urljoin(item["url"], src)
        suffix = Path(urlparse(url).path).suffix.lower()
        if suffix not in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"):
            suffix = ".png"
        target = folder / "images" / f"{i:02d}{suffix}"
        try:
            info = download_binary(ctx, url, target)
            info.update({"index": i, "url": url})
            images.append(info)
        except Exception as e:
            log(f"  图片失败 {url}：{e}")
            images.append({"index": i, "url": url, "error": str(e)})

    attachments = []
    for j, link in enumerate(data.get("links", []), 1):
        url = urljoin(item["url"], link["href"])
        suffix = Path(urlparse(url).path).suffix
        if not suffix:
            from urllib.parse import parse_qs
            file_url = parse_qs(urlparse(url).query).get("fileUrl", [""])[0]
            suffix = Path(file_url).suffix
        if not suffix:
            m = re.search(r"\.(pdf|docx?|xlsx?|wps|et|dps|ofd|zip|rar)\b", link.get("text", ""), re.I)
            suffix = f".{m.group(1).lower()}" if m else ".bin"
        target = folder / "attachments" / f"{j:02d}{suffix}"
        try:
            info = download_binary(ctx, url, target)
            info.update({"url": url, "text": link.get("text", "")})
            attachments.append(info)
        except Exception as e:
            log(f"  附件失败 {url}：{e}")

    meta = {
        "title": title,
        "as_of": date,
        "published": published,
        "type": ("备案+登记" if "（登记）" in title or "(登记)" in title
                 else "登记" if "登记" in title else "备案"),
        "url": item["url"],
        "column": item.get("col"),
        "new_count": new_n,
        "cumulative": cum_n,
        "text": data.get("text", "").strip(),
        "images": images,
        "attachments": attachments,
        "folder": str(folder.relative_to(OUT)).replace("\\", "/"),
    }
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"  完成：{folder.name}（图片 {len(images)} 张，新增 {new_n}，累计 {cum_n}）")
    return meta


def write_index(metas: list[dict]) -> None:
    metas = sorted(metas, key=lambda m: (m["as_of"], m["published"], m["title"]))
    payload = {
        "source": "浙江网信网（www.zjwx.gov.cn）",
        "note": "浙江省生成式人工智能服务已备案（登记）信息公告，图片为公告原文表格。",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(metas),
        "items": metas,
    }
    (OUT / "index.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    with (OUT / "index.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["公告日期", "发布日期", "标题", "类型", "新增数", "累计数", "图片数", "附件数", "链接", "本地目录"])
        for m in metas:
            w.writerow([m["as_of"], m["published"], m["title"], m["type"],
                        m["new_count"] if m["new_count"] is not None else "",
                        m["cumulative"] if m["cumulative"] is not None else "",
                        len([i for i in m["images"] if not i.get("error")]),
                        len(m.get("attachments", [])),
                        m["url"], m["folder"]])
    log(f"索引已写入：{OUT / 'index.json'}（{len(metas)} 篇）")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="只抓列表")
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 篇")
    ap.add_argument("--only", default="", help="只处理标题或日期包含该字符串的公告")
    ap.add_argument("--rebuild-index", action="store_true", help="仅根据已有 meta.json 重建索引")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    ANN.mkdir(parents=True, exist_ok=True)

    if args.rebuild_index:
        metas = [json.loads(p.read_text(encoding="utf-8")) for p in ANN.glob("*/meta.json")]
        write_index(metas)
        return

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel="chrome")
        ctx = browser.new_context(user_agent=UA, locale="zh-CN")
        queue = build_queue(ctx)
        if args.list:
            browser.close()
            return

        metas = []
        todo = queue
        if args.only:
            todo = [x for x in todo if args.only in x["title"] or args.only in x["date"]]
        if args.limit:
            todo = todo[: args.limit]
        for idx, item in enumerate(todo, 1):
            log(f"[{idx}/{len(todo)}] {item['date']} {item['title']}")
            try:
                metas.append(fetch_article(ctx, item))
            except Exception as e:
                log(f"  失败：{e}")
            time.sleep(SLEEP)
        browser.close()

    # 合并历史已下载项
    existing = {json.loads(p.read_text(encoding="utf-8"))["url"]: json.loads(p.read_text(encoding="utf-8"))
                for p in ANN.glob("*/meta.json")}
    write_index(list(existing.values()))


if __name__ == "__main__":
    main()
