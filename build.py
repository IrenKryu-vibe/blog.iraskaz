import json
import os
import re
import sys
from io import BytesIO
from pathlib import Path
from shutil import copyfile
from urllib.request import Request, urlopen

import markdown
from PIL import Image, ImageOps

# Updated build script for blog.iraskaz

POSTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "posts")
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_site")
COVERS_DIR = Path(__file__).resolve().parent / "assets" / "covers"
REDIRECTS = {"14-конверсия-в-продажи": "14-konversiya-v-prodazhi"}
SITE_URL = "https://blog.iraskaz.ru"
MIR_MER_CTA = "https://t.me/m/sF-OTtKHNThi"
MIR_MER_BOOK = "https://iraskaz.ru/book_mir_mer"
MIR_MER_POSTS = {
    "25-mir-mer-tochka-sborki.md",
    "26-mir-mer-tretya-storona.md",
    "27-mir-mer-kniga-i-sostoyanie.md",
    "28-mir-mer-kniga-i-tri-formata.md",
    "29-kak-ponyat-chego-ya-hochu.md",
    "30-kak-sformulirovat-zhelanie.md",
    "31-pochemu-zhelaniya-ne-sbyvayutsya.md",
    "32-dnevnik-zhelaniy.md",
    "33-kak-ispolnit-zhelanie.md",
    "34-kak-skazat-net-bez-viny.md",
    "35-kak-prinyat-reshenie.md",
    "36-kak-nayti-prednaznachenie.md",
    "37-kak-radovatsya-zhizni.md",
    "38-kak-dovodit-dela-do-konca.md",
}

CATALOGS = {
    "mir-mer": {"name": "Мир Мер", "path": "book_mir_mer", "channel": MIR_MER_CTA},
    "traffic": {"name": "Трафик и продажи", "path": "traffic_sales", "channel": "https://t.me/IraSkaZ_present"},
    "neural": {"name": "Нейросети", "path": "lichny-brend", "channel": "https://t.me/IraSkaZ_present"},
    "mentoring": {"name": "Менторство", "path": "lichny-brend", "channel": "https://t.me/IraSkaZ_present"},
    "money": {"name": "Деньги", "path": "denga", "channel": "https://t.me/ganesha_dengi_bot"}
}

def parse_frontmatter(text):
    meta = {
        "title": "Без названия",
        "date": "",
        "description": "",
        "category": "",
        "tags": []
    }
    body = text
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    if match:
        raw_meta, body = match.groups()
        for line in raw_meta.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                key = k.strip().lower()
                if key == "tags":
                    meta[key] = [tag.strip() for tag in v.strip().removeprefix("[").removesuffix("]").split(",") if tag.strip()]
                else:
                    meta[key] = v.strip().strip('"').strip("'")
    return meta, body

def generate_toc(body):
    """Generate TOC from h2/h3 tags"""
    lines = body.split('\n')
    toc = []
    current_section = None
    current_level = 0
    current_href = None

    for i, line in enumerate(lines):
        if line.strip().startswith('<h2'):
            match = re.search(r'<h2[^>]*id=["\']([^"\']+)["\']>', line)
            if match:
                current_href = match.group(1)
                current_section = re.sub(r'<[^>]+>', '', line).strip()
                current_level = 2
                toc.append({
                    "text": current_section,
                    "href": f"#{current_href}",
                    "level": 2,
                    "number": len(toc) + 1
                })
        elif line.strip().startswith('<h3'):
            match = re.search(r'<h3[^>]*id=["\']([^"\']+)["\']>', line)
            if match:
                current_href = match.group(1)
                current_section = re.sub(r'<[^>]+>', '', line).strip()
                toc.append({
                    "text": current_section,
                    "href": f"#{current_href}",
                    "level": 3,
                    "number": 0
                })
        elif current_section and line.strip().startswith('</h'):
            current_section = None
            current_href = None

    return toc

def prepare_covers(slugs, out_dir):
    sources = json.loads((COVERS_DIR / "sources.json").read_text(encoding="utf-8"))
    if sources["provider"] != "Pexels" or sources["license"] != "https://www.pexels.com/license/":
        raise ValueError("Unexpected cover provider or license")
    output = Path(out_dir) / "assets" / "covers"
    output.mkdir(parents=True, exist_ok=True)
    manifest = {}
    seen_photos = set()
    seen_images = set()

    for slug in slugs:
        photo = sources["photos"].get(slug)
        if type(photo) is not int or photo <= 0 or photo in seen_photos:
            raise ValueError(f"Missing, invalid or duplicate Pexels photo ID: {slug}")
        seen_photos.add(photo)
        local = COVERS_DIR / f"{slug}.jpg"
        existing = local.exists()
        if existing:
            data = local.read_bytes()
        else:
            url = f"https://images.pexels.com/photos/{photo}/pexels-photo-{photo}.jpeg?auto=compress&cs=tinysrgb&w=1200"
            request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            limit = 8 * 1024 * 1024
            with urlopen(request, timeout=20) as response:
                data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError(f"Cover download exceeds size limit: {slug}")

        try:
            with Image.open(BytesIO(data), formats=["JPEG"]) as image:
                image.load()
                if min(image.size) < 300:
                    raise ValueError("image too small")
                if not existing:
                    buffer = BytesIO()
                    ImageOps.fit(ImageOps.exif_transpose(image).convert("RGB"), (1200, 600),
                                 Image.Resampling.LANCZOS).save(buffer, "JPEG", quality=84,
                                                                optimize=True, progressive=True)
                    data = buffer.getvalue()
        except (OSError, ValueError) as error:
            raise ValueError(f"Invalid JPEG cover: {local.name}") from error
        if data in seen_images:
            raise ValueError(f"Duplicate cover file: {local.name}")
        seen_images.add(data)
        if not existing:
            # Exclusive creation also protects a cover added while the download was running.
            with local.open("xb") as file:
                file.write(data)
        copyfile(local, output / local.name)
        manifest[f"/assets/covers/{local.name}"] = {
            "source": f"https://www.pexels.com/photo/{photo}/",
            "license": sources["license"],
        }

    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def build():
    print("Starting build process...")

    os.makedirs(OUT_DIR, exist_ok=True)

    posts = []
    if os.path.exists(POSTS_DIR):
        print(f"Files in posts directory: {os.listdir(POSTS_DIR)}")

        # Preserve the catalog order for navigation without publishing drafts.
        approved = [name for name in sorted(os.listdir(POSTS_DIR), reverse=True)
                    if name in MIR_MER_POSTS or re.fullmatch(r"(?:0[1-9]|1[0-9]|2[0-4])-[a-z0-9-]+\.md", name)]
        prepare_covers((name[:-3] for name in approved), OUT_DIR)
        for position, fname in enumerate(approved):
            previous_slug = approved[position - 1][:-3] if position else None
            next_slug = approved[position + 1][:-3] if position + 1 < len(approved) else None
            slug = fname[:-3]
            print(f"Processing: {fname}")

            try:
                with open(os.path.join(POSTS_DIR, fname), "r", encoding="utf-8") as f:
                    meta, body = parse_frontmatter(f.read())
                    inner_meta, body = parse_frontmatter(body.lstrip())
                    for field, seo_field in (("title", "seo_title"), ("description", "meta_description")):
                        meta[field] = inner_meta.get(seo_field) or meta.get(seo_field) or meta[field]
                    cat_key = meta["category"] if meta["category"] in CATALOGS else "money"
                    cat_data = CATALOGS[cat_key]
                    body = re.sub(r"^# [^\n]+\n+", "", body, count=1)
                    # Replace outdated price-bearing invitations with the current funnel.
                    if cat_key == "money":
                        body = re.sub(
                            r"(?ms)^## Приглашение\s*\n.*?(?=^## |^\*[^\n]+\*\s*$|\Z)",
                            "## Приглашение\n\n"
                            "Узнали в этом сценарии себя? На игре «Территория Денег» "
                            "можно бережно исследовать своё отношение к деньгам и заметить привычные сценарии.\n\n"
                            "[Узнать об игре и форматах](https://iraskaz.ru/denga) · "
                            "[Написать в Telegram слово «ДЕНЬГА»](https://t.me/m/v1xQykjKZTVi) — "
                            "Ирина подскажет подходящий формат и актуальные условия.\n\n",
                            body,
                        )
                    if cat_key == "mir-mer":
                        book_link = (f"{MIR_MER_BOOK}?utm_source=blog&amp;utm_medium=referral"
                                     f"&amp;utm_campaign=mir_mer&amp;utm_content={slug}")
                        body += (f"\n\n[mir-mer-format]: {MIR_MER_CTA}\n"
                                 f"[mir-mer-book]: {book_link}\n")
                    html_body = markdown.markdown(body, extensions=["extra", "tables", "toc"])
                    html_body = html_body.replace(
                        "<table>", '<div class="article-table" role="region" aria-label="Таблица" tabindex="0"><table>'
                    ).replace("</table>", "</table></div>")

                    cover_url = f"/assets/covers/{slug}.jpg"

                    toc = generate_toc(html_body)
                    if cat_key == "traffic":
                        sidebar_cta = """<h3>Трафик и продажи</h3>
        <p>Узнайте подробнее о форматах работы</p>
        <a href="https://iraskaz.ru/traffic_sales" class="cta-button">Трафик и продажи</a>"""
                    elif cat_key == "mir-mer":
                        sidebar_cta = f"""<h3>Мир Мер</h3>
        <p>Книга Ирины Крюковой, рабочие материалы и уроки. Один из форматов включает личную сессию.</p>
        <a href="{book_link}" class="cta-button">Книга и три тарифа</a>
        <a href="{MIR_MER_CTA}" class="cta-button">Написать Ирине в Telegram</a>"""
                    else:
                        sidebar_cta = f"""<h3>Состояние и состоятельность</h3>
        <p>Пройдите тест или выберите настрой «Состояние и состоятельность»</p>
        <a href="{cat_data['channel']}" class="cta-button">Открыть тест и настрой</a>
        <a href="https://iraskaz.ru/denga" class="cta-button">Территория Денег</a>"""

                    html_content = f"""
<div class="article-top"><a href="/">← Все статьи</a></div>
<div class="article-container">
  <div class="article-content">
    <h1 class="article-title">{meta['title']}</h1>
    <div class="article-meta">
      <span class="article-date">{meta['date']}</span>
      <span class="article-category">{cat_data['name']}</span>
      {f'<span class="article-tags">{" · ".join(meta.get("tags", []))}</span>' if meta.get("tags") else ''}
    </div>
    <img class="article-cover" src="{cover_url}" alt="">
    <div class="article-body">
      {html_body}
    </div>
    <nav class="article-navigation" aria-label="Навигация по статьям">
      {f'<a href="/{previous_slug}.html">← Предыдущая</a>' if previous_slug else ''}
      <a href="/">К списку статей</a>
      {f'<a href="/{next_slug}.html">Следующая →</a>' if next_slug else ''}
    </nav>
  </div>

  <aside class="article-sidebar">
    <div class="toc-container">
      <h3 class="toc-title">Оглавление</h3>
      <nav class="toc-nav">
        {"".join([
          f'<a href="{toc_item["href"]}" class="toc-link toc-link-{toc_item["level"]}">'
          f'<span class="toc-number">{toc_item["number"]}</span>'
          f'<span class="toc-text">{toc_item["text"]}</span>'
          f'</a>'
          for toc_item in toc
        ]) if toc else '<p class="toc-empty">В статье пока нет оглавления</p>'}
      </nav>
    </div>

    <div class="article-cta">
      <div class="cta-box cta-box-gold">
        {sidebar_cta}
      </div>

      <div class="cta-box cta-box-blue">
        <h3>Основной сайт</h3>
        <p>Программы, метод «ХАРАШО» и полная база знаний</p>
        <a href="https://iraskaz.ru/" class="cta-button cta-button-white">Iraskaz.ru</a>
      </div>
    </div>
  </aside>
</div>
"""

                    article_schema = json.dumps({
                        "@context": "https://schema.org", "@type": "Article",
                        "headline": meta["title"], "description": meta["description"],
                        "datePublished": meta["date"], "image": SITE_URL + cover_url,
                        "mainEntityOfPage": f"{SITE_URL}/{slug}.html", "inLanguage": "ru",
                        "publisher": {"@type": "Organization", "name": "IraSkaZ", "url": SITE_URL},
                    }, ensure_ascii=False).replace("<", "\\u003c") if cat_key == "mir-mer" else ""
                    page = f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{meta['title']} — IraSkaZ | Журнал</title>
  <meta name="description" content="{__import__('html').escape(meta['description'], quote=True)}">
  <meta property="og:title" content="{__import__('html').escape(meta['title'], quote=True)}">
  <meta property="og:description" content="{__import__('html').escape(meta['description'], quote=True)}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="https://blog.iraskaz.ru/{slug}.html">
  <meta property="og:image" content="https://blog.iraskaz.ru{cover_url}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="author" content="Крюкова Ирина Сергеевна">
  <link rel="canonical" href="https://blog.iraskaz.ru/{slug}.html">
  {f'<script type="application/ld+json">{article_schema}</script>' if article_schema else ''}

  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;500;600;700&family=Manrope:wght@300;400;500;600&display=swap" rel="stylesheet">

  <style>
    :root {{
      --bg-primary: #042e32;
      --bg-secondary: #063d42;
      --bg-card: #08454b;
      --accent-cyan: #00f0ff;
      --accent-gold: #d4af37;
      --accent-gold-light: #e8c547;
      --text-primary: #f0f7f7;
      --text-secondary: #9ec4c7;
      --text-muted: #6b8d8f;
      --font-heading: 'Playfair Display', Georgia, serif;
      --font-body: 'Manrope', -apple-system, BlinkMacSystemFont, sans-serif;
    }}

    * {{
      margin: 0;
      padding: 0;
      box-sizing: border-box;
    }}

    body {{
      font-family: var(--font-body);
      background: var(--bg-primary);
      color: var(--text-primary);
      line-height: 1.8;
      -webkit-font-smoothing: antialiased;
    }}

    /* Header */
    .site-header {{
      background: linear-gradient(135deg, var(--bg-secondary) 0%, var(--bg-primary) 100%);
      padding: 32px 24px;
      border-bottom: 1px solid rgba(212, 175, 55, 0.3);
      position: sticky;
      top: 0;
      z-index: 100;
    }}

    .header-container {{
      max-width: 1200px;
      margin: 0 auto;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}

    .brand {{
      font-family: var(--font-heading);
      font-size: 28px;
      font-weight: 600;
      background: repeating-linear-gradient(115deg, rgba(255,255,255,.24) 0 1px, transparent 1px 4px), linear-gradient(135deg, var(--accent-gold) 0%, var(--accent-gold-light) 50%, var(--accent-gold) 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
      text-decoration: none;
      letter-spacing: 0.5px;
    }}

    .header-nav {{
      display: flex;
      gap: 24px;
      align-items: center;
    }}

    .header-nav a {{
      color: var(--text-secondary);
      text-decoration: none;
      font-size: 14px;
      font-weight: 500;
      transition: color 0.3s ease;
    }}

    .header-nav a:hover {{
      color: var(--accent-cyan);
    }}

    /* Main */
    .site-main {{
      max-width: 1200px;
      margin: 0 auto;
      padding: 48px 24px;
    }}

    .hero {{
      text-align: center;
      margin-bottom: 64px;
    }}

    .hero h1 {{
      font-family: var(--font-heading);
      font-size: 42px;
      font-weight: 700;
      margin-bottom: 16px;
      background: linear-gradient(135deg, var(--text-primary) 0%, var(--text-secondary) 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }}

    .hero p {{
      font-size: 16px;
      color: var(--text-secondary);
      max-width: 600px;
      margin: 0 auto;
    }}

    /* Filter */
    .filter-container {{
      display: flex;
      justify-content: center;
      gap: 12px;
      margin-bottom: 48px;
      flex-wrap: wrap;
    }}

    .filter-btn {{
      padding: 10px 24px;
      border: 1px solid rgba(212, 175, 55, 0.3);
      border-radius: 24px;
      background: var(--bg-card);
      color: var(--text-secondary);
      font-size: 14px;
      cursor: pointer;
      transition: all 0.3s ease;
    }}

    .filter-btn:hover, .filter-btn.active {{
      border-color: var(--accent-gold);
      background: linear-gradient(135deg, rgba(212, 175, 55, 0.1), rgba(212, 175, 55, 0.2));
      color: var(--accent-gold);
    }}

    /* Grid */
    .articles-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr));
      gap: 24px;
      margin-bottom: 64px;
    }}

    .article-card {{
      position: relative;
      background: var(--bg-secondary);
      border: 1px solid rgba(212, 175, 55, 0.2);
      border-radius: 16px;
      overflow: hidden;
      transition: all 0.4s ease;
      cursor: pointer;
    }}

    .article-card:hover {{
      border-color: var(--accent-gold);
      transform: translateY(-4px);
      box-shadow: 0 12px 40px rgba(0, 0, 0, 0.3);
    }}

    .card-image {{
      height: 180px;
      background: radial-gradient(circle at 72% 25%, rgba(0,240,255,.32), transparent 30%), radial-gradient(circle at 28% 75%, rgba(212,175,55,.48), transparent 35%), repeating-linear-gradient(135deg, transparent 0 8px, rgba(255,255,255,.045) 9px 10px), linear-gradient(135deg, #103e45, #113c38 50%, #51432d);
      display: flex;
      align-items: center;
      justify-content: center;
      border-bottom: 1px solid rgba(212, 175, 55, 0.2);
      position: relative;
    }}

    .card-image svg {{ width: 100%; height: 100%; display: block; }}
    .card-read {{ display: inline-block; margin-top: 18px; color: var(--accent-gold-light); text-decoration: none; font-weight: 600; }}
    .card-read::after {{ content: ''; position: absolute; inset: 0; }}
    .article-card:focus-within {{ outline: 2px solid var(--accent-cyan); outline-offset: 3px; }}
    .card-image::after {{
      content: '';
      position: absolute;
      bottom: 0;
      left: 0;
      right: 0;
      height: 50%;
      background: linear-gradient(to top, var(--bg-secondary), transparent);
    }}

    .card-image-placeholder {{
      font-size: 64px;
      opacity: 0.3;
    }}

    .card-image-text {{
      font-family: var(--font-heading);
      font-size: 32px;
      font-weight: 600;
      color: var(--accent-gold);
    }}

    .card-content {{
      padding: 24px;
    }}

    .card-meta {{
      display: flex;
      gap: 12px;
      margin-bottom: 12px;
      font-size: 12px;
      color: var(--accent-gold);
    }}

    .card-title {{
      font-family: var(--font-heading);
      font-size: 20px;
      font-weight: 600;
      margin-bottom: 12px;
      line-height: 1.4;
    }}

    .card-title a {{
      color: var(--text-primary);
      text-decoration: none;
      transition: color 0.3s ease;
    }}

    .card-title a:hover {{
      color: var(--accent-gold);
    }}

    .card-excerpt {{
      font-size: 14px;
      color: var(--text-secondary);
      line-height: 1.7;
      display: -webkit-box;
      -webkit-line-clamp: 3;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }}

    /* Article Page */
    .article-page .site-main {{
      padding: 32px 24px;
    }}

    .article-page {{
      min-height: 100vh;
      background: var(--bg-primary);
    }}

    .article-page .hero {{
      display: none;
    }}

    .article-container {{
      display: grid;
      grid-template-columns: 1fr;
      gap: 32px;
      max-width: 1200px;
      margin: 0 auto;
    }}

    .article-container {{
      grid-template-columns: minmax(0, 3fr) minmax(220px, 1fr);
    }}
    .article-top {{ max-width: 1200px; margin: 0 auto 20px; }}
    .article-top a, .article-navigation a {{ color: var(--accent-gold-light); text-decoration: none; }}
    .article-navigation {{ display: flex; flex-wrap: wrap; gap: 20px; justify-content: space-between; margin-top: 40px; padding-top: 24px; border-top: 1px solid rgba(212,175,55,.3); }}

    @media (max-width: 900px) {{
      .article-container {{
        grid-template-columns: minmax(0, 1fr);
      }}

      .article-sidebar {{
        order: -1;
      }}
    }}

    .article-content {{
      background: var(--bg-secondary);
      border: 1px solid rgba(212, 175, 55, 0.2);
      border-radius: 16px;
      padding: 40px;
    }}

    .article-title {{
      font-family: var(--font-heading);
      font-size: 36px;
      font-weight: 700;
      margin-bottom: 24px;
      line-height: 1.3;
    }}

    .article-meta {{
      display: flex;
      gap: 16px;
      margin-bottom: 32px;
      font-size: 14px;
      color: var(--accent-gold);
      flex-wrap: wrap;
    }}

    .article-meta span {{
      padding: 6px 16px;
      background: rgba(212, 175, 55, 0.1);
      border-radius: 12px;
    }}

    .article-cover {{
      display: block;
      width: 100%;
      aspect-ratio: 2 / 1;
      object-fit: cover;
      border-radius: 12px;
      margin-bottom: 32px;
    }}

    .article-body {{
      font-size: 18px;
      line-height: 1.9;
    }}

    .article-body p {{
      margin-bottom: 24px;
    }}

    .article-table {{ overflow-x: auto; }}
    .article-table th, .article-table td {{ padding: .35rem .6rem; vertical-align: top; }}

    .article-body h2 {{
      font-family: var(--font-heading);
      font-size: 28px;
      font-weight: 600;
      margin: 48px 0 24px 0;
      color: var(--text-primary);
      scroll-margin-top: 100px;
    }}

    .article-body h3 {{
      font-family: var(--font-heading);
      font-size: 22px;
      font-weight: 500;
      margin: 32px 0 20px 0;
      color: var(--text-primary);
      scroll-margin-top: 100px;
    }}

    .article-body h4 {{
      font-size: 18px;
      font-weight: 500;
      margin: 24px 0 16px 0;
      color: var(--accent-gold);
    }}

    .article-body ul {{
      margin: 24px 0;
      padding-left: 32px;
    }}

    .article-body li {{
      margin-bottom: 12px;
      line-height: 1.8;
    }}

    .article-body ol {{
      margin: 24px 0;
      padding-left: 32px;
    }}

    .article-body ol li {{
      margin-bottom: 12px;
      line-height: 1.8;
    }}

    /* TOC */
    .article-sidebar {{
      position: sticky;
      top: 100px;
    }}

    .toc-container {{
      background: var(--bg-card);
      border: 1px solid rgba(212, 175, 55, 0.2);
      border-radius: 12px;
      padding: 24px;
      margin-bottom: 32px;
    }}

    .toc-title {{
      font-family: var(--font-heading);
      font-size: 18px;
      font-weight: 600;
      margin-bottom: 16px;
      color: var(--accent-gold);
    }}

    .toc-nav {{
      list-style: none;
    }}

    .toc-link {{
      display: block;
      padding: 6px 0;
      font-size: 14px;
      color: var(--text-secondary);
      text-decoration: none;
      transition: all 0.3s ease;
      border-left: 2px solid transparent;
    }}

    .toc-link:hover {{
      color: var(--accent-gold);
      border-left-color: var(--accent-gold);
    }}

    .toc-link-h2 {{
      font-weight: 600;
      font-size: 15px;
    }}

    .toc-link-h3 {{
      padding-left: 24px;
      font-size: 14px;
    }}

    /* CTA Boxes */
    .article-cta {{
      display: flex;
      flex-direction: column;
      gap: 20px;
    }}

    .cta-box {{
      padding: 24px;
      border-radius: 12px;
      text-align: center;
    }}

    .cta-box-gold {{
      background: linear-gradient(135deg, rgba(212, 175, 55, 0.15), rgba(212, 175, 55, 0.1));
      border: 1px solid var(--accent-gold);
    }}

    .cta-box-blue {{
      background: linear-gradient(135deg, rgba(0, 240, 255, 0.1), rgba(0, 240, 255, 0.05));
      border: 1px solid rgba(0, 240, 255, 0.3);
    }}

    .cta-box h3 {{
      font-family: var(--font-heading);
      font-size: 18px;
      font-weight: 600;
      margin-bottom: 12px;
      color: var(--accent-gold);
    }}

    .cta-box p {{
      font-size: 14px;
      color: var(--text-secondary);
      margin-bottom: 16px;
    }}

    .cta-button {{
      display: inline-block;
      padding: 12px 32px;
      background: var(--accent-gold);
      color: var(--bg-primary);
      text-decoration: none;
      font-size: 14px;
      font-weight: 600;
      border-radius: 24px;
      transition: all 0.3s ease;
    }}

    .cta-button:hover {{
      transform: translateY(-2px);
      box-shadow: 0 4px 16px rgba(212, 175, 55, 0.4);
    }}

    .cta-button-white {{
      background: var(--accent-cyan);
      color: var(--bg-primary);
    }}

    .cta-button-white:hover {{
      box-shadow: 0 4px 16px rgba(0, 240, 255, 0.4);
    }}

    /* Footer */
    .site-footer {{
      background: linear-gradient(135deg, var(--bg-secondary) 0%, var(--bg-primary) 100%);
      border-top: 1px solid rgba(212, 175, 55, 0.3);
      padding: 48px 24px;
      margin-top: 64px;
    }}

    .footer-container {{
      max-width: 1200px;
      margin: 0 auto;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 32px;
    }}

    .footer-section {{
      padding: 0 16px;
    }}

    .footer-section h4 {{
      font-family: var(--font-heading);
      font-size: 16px;
      font-weight: 600;
      margin-bottom: 20px;
      color: var(--accent-gold);
    }}

    .footer-section a {{
      display: block;
      color: var(--text-secondary);
      text-decoration: none;
      font-size: 14px;
      margin-bottom: 12px;
      transition: color 0.3s ease;
    }}

    .footer-section a:hover {{
      color: var(--accent-cyan);
    }}

    .footer-bottom {{
      max-width: 1200px;
      margin: 48px auto 0;
      padding-top: 32px;
      border-top: 1px solid rgba(212, 175, 55, 0.2);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 16px;
    }}

    .footer-bottom span {{
      font-size: 13px;
      color: var(--text-muted);
    }}

    /* Responsive */
    @media (max-width: 768px) {{
      .hero h1 {{
        font-size: 32px;
      }}

      .header-nav {{
        gap: 12px;
      }}

      .header-nav a {{
        font-size: 13px;
      }}

      .article-content {{
        padding: 24px;
      }}

      .article-title {{
        font-size: 28px;
      }}

      .toc-container {{
        position: static;
      }}
    }}
  </style>
</head>
<body>
  <header class="site-header">
    <div class="header-container">
      <a href="/" class="brand">IraSkaZ | Журнал</a>
      <nav class="header-nav">
        <a href="https://iraskaz.ru/">Iraskaz.ru</a>
        <a href="https://t.me/IraSkaZ_present">Реализация Замысла</a>
      </nav>
    </div>
  </header>

  <main class="site-main">
    {html_content if html_content else ""}
  </main>

  <footer class="site-footer">
    <div class="footer-container">
      <div class="footer-section">
        <h4>Направления</h4>
        <a href="https://iraskaz.ru/">Основной сайт</a>
        <a href="https://iraskaz.ru/traffic_sales">Трафик и продажи</a>
        <a href="https://iraskaz.ru/lichny-brend">Личное развитие</a>
        <a href="https://iraskaz.ru/denga">Деньги</a>
      </div>

      <div class="footer-section">
        <h4>Документы</h4>
        <a href="https://iraskaz.ru/oferta">Оферта</a>
        <a href="https://iraskaz.ru/privacy_agreements">Политика конфиденциальности</a>
        <a href="https://iraskaz.ru/personal_data_agreement">Согласие на обработку данных</a>
      </div>

      <div class="footer-section">
        <h4>Каналы</h4>
        <a href="https://t.me/IraSkaZ_present">Реализация Замысла</a>
        <a href="https://t.me/ganesha_dengi_bot">Тест и настрой «Состояние и состоятельность»</a>
      </div>

      <div class="footer-section">
        <h4>Контакты</h4>
        <a href="mailto:hello@iraskaz.ru">hello@iraskaz.ru</a>
      </div>
    </div>

    <div class="footer-bottom">
      <span>© Крюкова Ирина Сергеевна<br>K.I.S. ~ Ira SkaZ</span>
      <span>2003-2026 | Все права защищены</span>
    </div>
  </footer>

  <script>
    // Smooth scroll for TOC links
    document.querySelectorAll('.toc-link').forEach(link => {{
      link.addEventListener('click', function(e) {{
        e.preventDefault();
        const target = document.querySelector(this.getAttribute('href'));
        if (target) {{
          target.scrollIntoView({{
            behavior: 'smooth',
            block: 'start'
          }});
        }}
      }});
    }});

    // Highlight active TOC section
    const observer = new IntersectionObserver((entries) => {{
      entries.forEach(entry => {{
        if (entry.isIntersecting) {{
          document.querySelectorAll('.toc-link').forEach(link => {{
            link.classList.remove('active');
            if (link.getAttribute('href') === '#' + entry.target.id) {{
              link.classList.add('active');
            }}
          }});
        }}
      }});
    }}, {{ threshold: 0.5 }});

    document.querySelectorAll('.article-body h2, .article-body h3').forEach(header => {{
      observer.observe(header);
    }});
  </script>
</body>
</html>"""

                    with open(os.path.join(OUT_DIR, f"{slug}.html"), "w", encoding="utf-8") as out:
                        out.write(page)

                    posts.append({
                        "date": meta["date"],
                        "slug": slug,
                        "cover_url": cover_url,
                        "title": meta["title"],
                        "description": meta["description"],
                        "cat_key": cat_key,
                        "cat_data": cat_data
                    })
                    print(f"  Created: {slug}.html")

            except Exception as e:
                print(f"  ERROR: {e}")
                import traceback
                traceback.print_exc()
                sys.exit(1)

    for old_slug, target in REDIRECTS.items():
        if any(post["slug"] == target for post in posts):
            (Path(OUT_DIR) / f"{old_slug}.html").write_text(
                f'<!doctype html><html lang="ru"><meta charset="utf-8">'
                f'<link rel="canonical" href="https://blog.iraskaz.ru/{target}.html">'
                f'<meta http-equiv="refresh" content="0; url=/{target}.html">'
                f'<title>Статья переехала</title><a href="/{target}.html">Открыть статью</a></html>',
                encoding="utf-8",
            )

    # Create index page with articles
    if posts:
        posts.sort(key=lambda x: x["date"], reverse=True)

        hero = """
  <div class="hero">
    <h1>Журнал IraSkaZ</h1>
    <p>ХАРАшо: единство тела, дела, денег и отношений с Богом. Автор метода и клуба — Ирина Крюкова.</p>
  </div>
"""

        filter_buttons = ""
        for cat_key, cat_data in CATALOGS.items():
            filter_buttons += f"""
    <button class="filter-btn" data-category="{cat_key}" onclick="filterArticles('{cat_key}')">{cat_data['name']}</button>
  """

        cards = ""
        for post in posts:
            cat_name = post["cat_data"]["name"]
            cards += f"""
  <article class="article-card" data-category="{post['cat_key']}">
    <div class="card-image" aria-hidden="true">
      <img src="{post['cover_url']}" alt="" loading="lazy">
    </div>
    <div class="card-content">
      <div class="card-meta">
        <span>{post['date']}</span>
        <span>{cat_name}</span>
      </div>
      <h2 class="card-title">
        <a href="/{post['slug']}.html">{post['title']}</a>
      </h2>
      <p class="card-excerpt">{post['description']}</p>
      <a class="card-read" href="/{post['slug']}.html" aria-label="Читать: {__import__('html').escape(post['title'], quote=True)}">Читать далее →</a>
    </div>
  </article>
"""

        index_html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Блог и статьи — IraSkaZ | Журнал</title>
  <meta name="description" content="Статьи Ирины Крюковой (IraSkaZ) о самости, мышлении и реализации замысла">

  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;500;600;700&family=Manrope:wght@300;400;500;600&display=swap" rel="stylesheet">

  <style>
    :root {{
      --bg-primary: #042e32;
      --bg-secondary: #063d42;
      --bg-card: #08454b;
      --accent-cyan: #00f0ff;
      --accent-gold: #d4af37;
      --accent-gold-light: #e8c547;
      --text-primary: #f0f7f7;
      --text-secondary: #9ec4c7;
      --text-muted: #6b8d8f;
      --font-heading: 'Playfair Display', Georgia, serif;
      --font-body: 'Manrope', -apple-system, BlinkMacSystemFont, sans-serif;
    }}

    * {{
      margin: 0;
      padding: 0;
      box-sizing: border-box;
    }}

    body {{
      font-family: var(--font-body);
      background: var(--bg-primary);
      color: var(--text-primary);
      line-height: 1.8;
      -webkit-font-smoothing: antialiased;
    }}

    /* Header */
    .site-header {{
      background: linear-gradient(135deg, var(--bg-secondary) 0%, var(--bg-primary) 100%);
      padding: 32px 24px;
      border-bottom: 1px solid rgba(212, 175, 55, 0.3);
      position: sticky;
      top: 0;
      z-index: 100;
    }}

    .header-container {{
      max-width: 1200px;
      margin: 0 auto;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}

    .brand {{
      font-family: var(--font-heading);
      font-size: 28px;
      font-weight: 600;
      background: repeating-linear-gradient(115deg, rgba(255,255,255,.24) 0 1px, transparent 1px 4px), linear-gradient(135deg, var(--accent-gold) 0%, var(--accent-gold-light) 50%, var(--accent-gold) 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
      text-decoration: none;
      letter-spacing: 0.5px;
    }}

    .header-nav {{
      display: flex;
      gap: 24px;
      align-items: center;
    }}

    .header-nav a {{
      color: var(--text-secondary);
      text-decoration: none;
      font-size: 14px;
      font-weight: 500;
      transition: color 0.3s ease;
    }}

    .header-nav a:hover {{
      color: var(--accent-cyan);
    }}

    /* Main */
    .site-main {{
      max-width: 1200px;
      margin: 0 auto;
      padding: 48px 24px;
    }}

    .hero {{
      text-align: center;
      margin-bottom: 64px;
    }}

    .hero h1 {{
      font-family: var(--font-heading);
      font-size: 42px;
      font-weight: 700;
      margin-bottom: 16px;
      background: linear-gradient(135deg, var(--text-primary) 0%, var(--text-secondary) 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }}

    .hero p {{
      font-size: 16px;
      color: var(--text-secondary);
      max-width: 600px;
      margin: 0 auto;
    }}

    /* Filter */
    .filter-container {{
      display: flex;
      justify-content: center;
      gap: 12px;
      margin-bottom: 48px;
      flex-wrap: wrap;
    }}

    .filter-btn {{
      padding: 10px 24px;
      border: 1px solid rgba(212, 175, 55, 0.3);
      border-radius: 24px;
      background: var(--bg-card);
      color: var(--text-secondary);
      font-size: 14px;
      cursor: pointer;
      transition: all 0.3s ease;
    }}

    .filter-btn:hover, .filter-btn.active {{
      border-color: var(--accent-gold);
      background: linear-gradient(135deg, rgba(212, 175, 55, 0.1), rgba(212, 175, 55, 0.2));
      color: var(--accent-gold);
    }}

    /* Grid */
    .articles-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr));
      gap: 24px;
      margin-bottom: 64px;
    }}

    .article-card {{
      position: relative;
      background: var(--bg-secondary);
      border: 1px solid rgba(212, 175, 55, 0.2);
      border-radius: 16px;
      overflow: hidden;
      transition: all 0.4s ease;
      cursor: pointer;
    }}

    .article-card:hover {{
      border-color: var(--accent-gold);
      transform: translateY(-4px);
      box-shadow: 0 12px 40px rgba(0, 0, 0, 0.3);
    }}

    .card-image {{
      height: 180px;
      background: radial-gradient(circle at 72% 25%, rgba(0,240,255,.32), transparent 30%), radial-gradient(circle at 28% 75%, rgba(212,175,55,.48), transparent 35%), repeating-linear-gradient(135deg, transparent 0 8px, rgba(255,255,255,.045) 9px 10px), linear-gradient(135deg, #103e45, #113c38 50%, #51432d);
      display: flex;
      align-items: center;
      justify-content: center;
      border-bottom: 1px solid rgba(212, 175, 55, 0.2);
      position: relative;
    }}

    .card-image img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
    .card-read {{ display: inline-block; margin-top: 18px; color: var(--accent-gold-light); text-decoration: none; font-weight: 600; }}
    .card-read::after {{ content: ''; position: absolute; inset: 0; }}
    .article-card:focus-within {{ outline: 2px solid var(--accent-cyan); outline-offset: 3px; }}
    .card-image::after {{
      content: '';
      position: absolute;
      bottom: 0;
      left: 0;
      right: 0;
      height: 50%;
      background: linear-gradient(to top, var(--bg-secondary), transparent);
    }}

    .card-image-placeholder {{
      font-size: 64px;
      opacity: 0.3;
    }}

    .card-image-text {{
      font-family: var(--font-heading);
      font-size: 32px;
      font-weight: 600;
      color: var(--accent-gold);
    }}

    .card-content {{
      padding: 24px;
    }}

    .card-meta {{
      display: flex;
      gap: 12px;
      margin-bottom: 12px;
      font-size: 12px;
      color: var(--accent-gold);
    }}

    .card-title {{
      font-family: var(--font-heading);
      font-size: 20px;
      font-weight: 600;
      margin-bottom: 12px;
      line-height: 1.4;
    }}

    .card-title a {{
      color: var(--text-primary);
      text-decoration: none;
      transition: color 0.3s ease;
    }}

    .card-title a:hover {{
      color: var(--accent-gold);
    }}

    .card-excerpt {{
      font-size: 14px;
      color: var(--text-secondary);
      line-height: 1.7;
      display: -webkit-box;
      -webkit-line-clamp: 3;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }}

    /* Footer */
    .site-footer {{
      background: linear-gradient(135deg, var(--bg-secondary) 0%, var(--bg-primary) 100%);
      border-top: 1px solid rgba(212, 175, 55, 0.3);
      padding: 48px 24px;
      margin-top: 64px;
    }}

    .footer-container {{
      max-width: 1200px;
      margin: 0 auto;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 32px;
    }}

    .footer-section {{
      padding: 0 16px;
    }}

    .footer-section h4 {{
      font-family: var(--font-heading);
      font-size: 16px;
      font-weight: 600;
      margin-bottom: 20px;
      color: var(--accent-gold);
    }}

    .footer-section a {{
      display: block;
      color: var(--text-secondary);
      text-decoration: none;
      font-size: 14px;
      margin-bottom: 12px;
      transition: color 0.3s ease;
    }}

    .footer-section a:hover {{
      color: var(--accent-cyan);
    }}

    .footer-bottom {{
      max-width: 1200px;
      margin: 48px auto 0;
      padding-top: 32px;
      border-top: 1px solid rgba(212, 175, 55, 0.2);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 16px;
    }}

    .footer-bottom span {{
      font-size: 13px;
      color: var(--text-muted);
    }}

    /* Responsive */
    @media (max-width: 768px) {{
      .hero h1 {{
        font-size: 32px;
      }}

      .header-nav {{
        gap: 12px;
      }}

      .header-nav a {{
        font-size: 13px;
      }}

      .article-content {{
        padding: 24px;
      }}

      .article-title {{
        font-size: 28px;
      }}

      .toc-container {{
        position: static;
      }}
    }}
  </style>
</head>
<body>
  <header class="site-header">
    <div class="header-container">
      <a href="/" class="brand">IraSkaZ | Журнал</a>
      <nav class="header-nav">
        <a href="https://iraskaz.ru/">Iraskaz.ru</a>
        <a href="https://t.me/IraSkaZ_present">Реализация Замысла</a>
      </nav>
    </div>
  </header>

  <main class="site-main">
    {hero}

    <div class="filter-container">
      <button class="filter-btn active" data-category="all" onclick="filterArticles('all')">Все статьи</button>
      {filter_buttons}
    </div>

    <div class="articles-grid">
      {cards}
    </div>
  </main>

  <footer class="site-footer">
    <div class="footer-container">
      <div class="footer-section">
        <h4>Направления</h4>
        <a href="https://iraskaz.ru/">Основной сайт</a>
        <a href="https://iraskaz.ru/traffic_sales">Трафик и продажи</a>
        <a href="https://iraskaz.ru/lichny-brend">Личное развитие</a>
        <a href="https://iraskaz.ru/denga">Деньги</a>
      </div>

      <div class="footer-section">
        <h4>Документы</h4>
        <a href="https://iraskaz.ru/oferta">Оферта</a>
        <a href="https://iraskaz.ru/privacy_agreements">Политика конфиденциальности</a>
        <a href="https://iraskaz.ru/personal_data_agreement">Согласие на обработку данных</a>
      </div>

      <div class="footer-section">
        <h4>Каналы</h4>
        <a href="https://t.me/IraSkaZ_present">Реализация Замысла</a>
        <a href="https://t.me/ganesha_dengi_bot">Тест и настрой «Состояние и состоятельность»</a>
      </div>

      <div class="footer-section">
        <h4>Контакты</h4>
        <a href="mailto:hello@iraskaz.ru">hello@iraskaz.ru</a>
      </div>
    </div>

    <div class="footer-bottom">
      <span>© Крюкова Ирина Сергеевна<br>K.I.S. ~ Ira SkaZ</span>
      <span>2003-2026 | Все права защищены</span>
    </div>
  </footer>

  <script>
    function filterArticles(category) {{
      document.querySelectorAll('.filter-btn').forEach(btn => {{
        btn.classList.remove('active');
        if (btn.dataset.category === category) {{
          btn.classList.add('active');
        }}
      }});

      document.querySelectorAll('.article-card').forEach(card => {{
        if (category === 'all' || card.dataset.category === category) {{
          card.style.display = 'block';
        }} else {{
          card.style.display = 'none';
        }}
      }});
    }}
  </script>
</body>
</html>"""

        with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as out:
            out.write(index_html)
        print("Created: index.html")
    else:
        print("No posts found!")

    # Create category pages
    sitemap_paths = ["/", *(f"/{post['slug']}.html" for post in posts)]
    for cat_key, cat_data in CATALOGS.items():
        cat_posts = [p for p in posts if p["cat_key"] == cat_key]
        if cat_posts:
            cat_cards = ""
            for post in cat_posts:
                cat_cards += f"""
  <article class="article-card">
    <div class="card-image" aria-hidden="true">
      <img src="{post['cover_url']}" alt="" loading="lazy">
    </div>
    <div class="card-content">
      <div class="card-meta">
        <span>{post['date']}</span>
      </div>
      <h2 class="card-title">
        <a href="/{post['slug']}.html">{post['title']}</a>
      </h2>
      <p class="card-excerpt">{post['description']}</p>
      <a class="card-read" href="/{post['slug']}.html" aria-label="Читать: {__import__('html').escape(post['title'], quote=True)}">Читать далее →</a>
    </div>
  </article>
"""

            category_intro = (
                '<p>Практические статьи о том, как привлекать клиентов и доводить заявки до оплаты.</p>'
                '<p><a class="card-read" href="https://iraskaz.ru/traffic_sales">Клуб «Министерство трафика и продаж»</a></p>'
                if cat_key == "traffic" else f"<p>Статьи по теме {cat_data['name']}</p>"
            )
            cat_html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{cat_data['name']} — {cat_data['path']} — IraSkaZ | Журнал</title>
  <meta name="description" content="{cat_data['name']} Ирины Крюковой (IraSkaZ)">

  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;500;600;700&family=Manrope:wght@300;400;500;600&display=swap" rel="stylesheet">

  <style>
    :root {{
      --bg-primary: #042e32;
      --bg-secondary: #063d42;
      --bg-card: #08454b;
      --accent-cyan: #00f0ff;
      --accent-gold: #d4af37;
      --accent-gold-light: #e8c547;
      --text-primary: #f0f7f7;
      --text-secondary: #9ec4c7;
      --text-muted: #6b8d8f;
      --font-heading: 'Playfair Display', Georgia, serif;
      --font-body: 'Manrope', -apple-system, BlinkMacSystemFont, sans-serif;
    }}

    * {{
      margin: 0;
      padding: 0;
      box-sizing: border-box;
    }}

    body {{
      font-family: var(--font-body);
      background: var(--bg-primary);
      color: var(--text-primary);
      line-height: 1.8;
      -webkit-font-smoothing: antialiased;
    }}

    .site-header {{
      background: linear-gradient(135deg, var(--bg-secondary) 0%, var(--bg-primary) 100%);
      padding: 32px 24px;
      border-bottom: 1px solid rgba(212, 175, 55, 0.3);
      position: sticky;
      top: 0;
      z-index: 100;
    }}

    .header-container {{
      max-width: 1200px;
      margin: 0 auto;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}

    .brand {{
      font-family: var(--font-heading);
      font-size: 28px;
      font-weight: 600;
      background: repeating-linear-gradient(115deg, rgba(255,255,255,.24) 0 1px, transparent 1px 4px), linear-gradient(135deg, var(--accent-gold) 0%, var(--accent-gold-light) 50%, var(--accent-gold) 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
      text-decoration: none;
      letter-spacing: 0.5px;
    }}

    .header-nav {{
      display: flex;
      gap: 24px;
      align-items: center;
    }}

    .header-nav a {{
      color: var(--text-secondary);
      text-decoration: none;
      font-size: 14px;
      font-weight: 500;
      transition: color 0.3s ease;
    }}

    .header-nav a:hover {{
      color: var(--accent-cyan);
    }}

    .site-main {{
      max-width: 1200px;
      margin: 0 auto;
      padding: 48px 24px;
    }}

    .hero {{
      text-align: center;
      margin-bottom: 48px;
    }}

    .hero h1 {{
      font-family: var(--font-heading);
      font-size: 36px;
      font-weight: 700;
      margin-bottom: 16px;
      background: linear-gradient(135deg, var(--text-primary) 0%, var(--text-secondary) 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }}

    .hero p {{
      font-size: 16px;
      color: var(--text-secondary);
      max-width: 600px;
      margin: 0 auto;
    }}

    .articles-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr));
      gap: 24px;
    }}

    .article-card {{
      position: relative;
      background: var(--bg-secondary);
      border: 1px solid rgba(212, 175, 55, 0.2);
      border-radius: 16px;
      overflow: hidden;
      transition: all 0.4s ease;
      cursor: pointer;
    }}

    .article-card:hover {{
      border-color: var(--accent-gold);
      transform: translateY(-4px);
      box-shadow: 0 12px 40px rgba(0, 0, 0, 0.3);
    }}

    .card-image {{
      height: 180px;
      background: radial-gradient(circle at 72% 25%, rgba(0,240,255,.32), transparent 30%), radial-gradient(circle at 28% 75%, rgba(212,175,55,.48), transparent 35%), repeating-linear-gradient(135deg, transparent 0 8px, rgba(255,255,255,.045) 9px 10px), linear-gradient(135deg, #103e45, #113c38 50%, #51432d);
      display: flex;
      align-items: center;
      justify-content: center;
      border-bottom: 1px solid rgba(212, 175, 55, 0.2);
      position: relative;
    }}

    .card-image img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
    .card-read {{ display: inline-block; margin-top: 18px; color: var(--accent-gold-light); text-decoration: none; font-weight: 600; }}
    .card-read::after {{ content: ''; position: absolute; inset: 0; }}
    .article-card:focus-within {{ outline: 2px solid var(--accent-cyan); outline-offset: 3px; }}
    .card-image::after {{
      content: '';
      position: absolute;
      bottom: 0;
      left: 0;
      right: 0;
      height: 50%;
      background: linear-gradient(to top, var(--bg-secondary), transparent);
    }}

    .card-image-text {{
      font-family: var(--font-heading);
      font-size: 32px;
      font-weight: 600;
      color: var(--accent-gold);
    }}

    .card-content {{
      padding: 24px;
    }}

    .card-meta {{
      display: flex;
      gap: 12px;
      margin-bottom: 12px;
      font-size: 12px;
      color: var(--accent-gold);
    }}

    .card-title {{
      font-family: var(--font-heading);
      font-size: 20px;
      font-weight: 600;
      margin-bottom: 12px;
      line-height: 1.4;
    }}

    .card-title a {{
      color: var(--text-primary);
      text-decoration: none;
      transition: color 0.3s ease;
    }}

    .card-title a:hover {{
      color: var(--accent-gold);
    }}

    .card-excerpt {{
      font-size: 14px;
      color: var(--text-secondary);
      line-height: 1.7;
      display: -webkit-box;
      -webkit-line-clamp: 3;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }}

    .site-footer {{
      background: linear-gradient(135deg, var(--bg-secondary) 0%, var(--bg-primary) 100%);
      border-top: 1px solid rgba(212, 175, 55, 0.3);
      padding: 48px 24px;
      margin-top: 64px;
    }}

    .footer-container {{
      max-width: 1200px;
      margin: 0 auto;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 32px;
    }}

    .footer-section {{
      padding: 0 16px;
    }}

    .footer-section h4 {{
      font-family: var(--font-heading);
      font-size: 16px;
      font-weight: 600;
      margin-bottom: 20px;
      color: var(--accent-gold);
    }}

    .footer-section a {{
      display: block;
      color: var(--text-secondary);
      text-decoration: none;
      font-size: 14px;
      margin-bottom: 12px;
      transition: color 0.3s ease;
    }}

    .footer-section a:hover {{
      color: var(--accent-cyan);
    }}

    .footer-bottom {{
      max-width: 1200px;
      margin: 48px auto 0;
      padding-top: 32px;
      border-top: 1px solid rgba(212, 175, 55, 0.2);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 16px;
    }}

    .footer-bottom span {{
      font-size: 13px;
      color: var(--text-muted);
    }}

    @media (max-width: 768px) {{
      .hero h1 {{
        font-size: 28px;
      }}
    }}
  </style>
</head>
<body>
  <header class="site-header">
    <div class="header-container">
      <a href="/" class="brand">IraSkaZ | Журнал</a>
      <nav class="header-nav">
        <a href="https://iraskaz.ru/">Iraskaz.ru</a>
        <a href="https://t.me/IraSkaZ_present">Реализация Замысла</a>
      </nav>
    </div>
  </header>

  <main class="site-main">
    <div class="hero">
      <h1>{cat_data['name']}</h1>
      {category_intro}
    </div>

    <div class="articles-grid">
      {cat_cards}
    </div>
  </main>

  <footer class="site-footer">
    <div class="footer-container">
      <div class="footer-section">
        <h4>Направления</h4>
        <a href="https://iraskaz.ru/">Основной сайт</a>
        <a href="https://iraskaz.ru/traffic_sales">Трафик и продажи</a>
        <a href="https://iraskaz.ru/lichny-brend">Личное развитие</a>
        <a href="https://iraskaz.ru/denga">Деньги</a>
      </div>

      <div class="footer-section">
        <h4>Документы</h4>
        <a href="https://iraskaz.ru/oferta">Оферта</a>
        <a href="https://iraskaz.ru/privacy_agreements">Политика конфиденциальности</a>
        <a href="https://iraskaz.ru/personal_data_agreement">Согласие на обработку данных</a>
      </div>

      <div class="footer-section">
        <h4>Каналы</h4>
        <a href="https://t.me/IraSkaZ_present">Реализация Замысла</a>
        <a href="https://t.me/ganesha_dengi_bot">Тест и настрой «Состояние и состоятельность»</a>
      </div>

      <div class="footer-section">
        <h4>Контакты</h4>
        <a href="mailto:hello@iraskaz.ru">hello@iraskaz.ru</a>
      </div>
    </div>

    <div class="footer-bottom">
      <span>© Крюкова Ирина Сергеевна<br>K.I.S. ~ Ira SkaZ</span>
      <span>2003-2026 | Все права защищены</span>
    </div>
  </footer>
</body>
</html>"""

            with open(os.path.join(OUT_DIR, f"{cat_data['path']}.html"), "w", encoding="utf-8") as out:
                out.write(cat_html)
            sitemap_paths.append(f"/{cat_data['path']}.html")
            print(f"Created: {cat_data['path']}.html")

    urls = "\n".join(f"  <url><loc>{SITE_URL}{path}</loc></url>" for path in dict.fromkeys(sitemap_paths))
    (Path(OUT_DIR) / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f'{urls}\n</urlset>\n', encoding="utf-8",
    )
    (Path(OUT_DIR) / "robots.txt").write_text(f"User-agent: *\nSitemap: {SITE_URL}/sitemap.xml\n", encoding="utf-8")
    print("\nBuild completed successfully!")

if __name__ == "__main__":
    build()
