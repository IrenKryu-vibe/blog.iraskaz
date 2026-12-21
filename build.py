import os
import re
import markdown
import sys

POSTS_DIR = "posts"
OUT_DIR = "_site"
CATALOGS = {
    "traffic": {"name": "Трафик и продажи", "path": "traffic_sales", "channel": "https://t.me/traffic_sales"},
    "mentoring": {"name": "Личное развитие", "path": "lichny-brend", "channel": "https://t.me/IraSkaZ_case"},
    "money": {"name": "Деньги", "path": "denga", "channel": "https://t.me/ganesha_dengi_bot"}
}

def parse_frontmatter(text):
    meta = {"title": "Без названия", "date": "", "description": "", "category": ""}
    body = text
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    if match:
        raw_meta, body = match.groups()
        for line in raw_meta.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower()] = v.strip().strip('"').strip("'")
    return meta, body

def build():
    print("Starting build process...")
    print(f"Posts directory: {POSTS_DIR}")
    print(f"Output directory: {OUT_DIR}")
    print(f"Posts directory exists: {os.path.exists(POSTS_DIR)}")

    if os.path.exists(POSTS_DIR):
        print(f"Files in posts directory: {os.listdir(POSTS_DIR)}")

    os.makedirs(OUT_DIR, exist_ok=True)

    posts = []
    if os.path.exists(POSTS_DIR):
        print("\nProcessing posts:")
        for fname in sorted(os.listdir(POSTS_DIR), reverse=True):
            if not fname.endswith(".md"):
                continue
            print(f"Processing: {fname}")
            slug = fname[:-3]
            full_path = os.path.join(POSTS_DIR, fname)
            print(f"Full path: {full_path}")

            try:
                with open(full_path, "r", encoding="utf-8") as f:
                    content = f.read()
                    print(f"File content length: {len(content)}")

                    meta, body = parse_frontmatter(content)
                    print(f"Metadata: title={meta['title']}, category={meta.get('category', 'N/A')}")

                    html_body = markdown.markdown(body, extensions=["extra", "tables"])

                    cat_key = meta.get("category", "traffic")
                    cat_path = CATALOGS.get(cat_key, CATALOGS["traffic"])["path"]

                    # Write article
                    article_html = f"""
            <article>
              <h1>{meta['title']}</h1>
              <div class="meta">{meta['date']}</div>
              {html_body}
              <div class="cta-box">
                <strong>Что дальше?</strong><br>
                {f'<a href="{CATALOGS[cat_key]["channel"]}">Перейти в канал «{CATALOGS[cat_key]["name"]}»</a><br>' if cat_key else ''}
                Программы, диагностика и метод «ХАРАШО» — на <a href="https://iraskaz.ru/">iraskaz.ru</a>.
              </div>
            </article>
            """
                    page = f"""
<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{meta['title']} — IraSkaZ</title>
  <meta name="description" content="{meta['description']}">
  <style>
    :root {{
      --bg: #042e32;
      --bg-card: #063d42;
      --accent: #00f0ff;
      --gold: #d4af37;
      --text: #f0f7f7;
      --muted: #9ec4c7;
    }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.7;
    }}
    header, footer {{
      max-width: 820px;
      margin: 0 auto;
      padding: 24px 20px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid rgba(0, 240, 255, 0.15);
    }}
    footer {{
      border-bottom: none;
      border-top: 1px solid rgba(0, 240, 255, 0.15);
      margin-top: 60px;
      font-size: 14px;
      color: var(--muted);
      flex-wrap: wrap;
      gap: 12px;
    }}
    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .brand {{ font-weight: 700; font-size: 20px; color: var(--gold); letter-spacing: 0.5px; }}
    main {{ max-width: 820px; margin: 40px auto; padding: 0 20px; }}
    h1 {{ color: #ffffff; font-size: 32px; line-height: 1.25; margin-bottom: 12px; }}
    h2, h3 {{ color: var(--accent); margin-top: 32px; }}
    .meta {{ color: var(--gold); font-size: 14px; margin-bottom: 28px; }}
    .card {{
      background: var(--bg-card);
      border: 1px solid rgba(0, 240, 255, 0.2);
      border-radius: 12px;
      padding: 24px;
      margin-bottom: 20px;
    }}
    .card h2 {{ margin-top: 0; font-size: 22px; }}
    .cta-box {{
      margin-top: 48px;
      padding: 24px;
      border-radius: 12px;
      background: linear-gradient(135deg, rgba(0,240,255,0.1), rgba(212,175,55,0.12));
      border: 1px solid var(--gold);
    }}
  </style>
</head>
<body>
  <header>
    <a href="/" class="brand">IraSkaZ | Журнал</a>
    <nav>
      <a href="https://iraskaz.ru/">Основной сайт</a> &nbsp;·&nbsp;
      <a href="https://t.me/IraSkaZ_present">Реализация Замысла</a>
    </nav>
  </header>
  <main>
    {article_html}
  </main>
  <footer>
    <span>© Крюкова Ирина Сергеевна (IraSkaZ / К.И.С.)</span>
    <span>
      <a href="https://iraskaz.ru/">iraskaz.ru</a> ·
      <a href="https://t.me/IraSkaZ_present">Реализация Замысла</a> ·
      <a href="https://t.me/ganesha_dengi_bot">Ganesha: Деньги</a> ·
      <a href="mailto:hello@iraskaz.ru">hello@iraskaz.ru</a>
    </span>
  </footer>
</body>
</html>
"""
                    with open(os.path.join(OUT_DIR, f"{slug}.html"), "w", encoding="utf-8") as out:
                        out.write(page)
                    print(f"  Created: {slug}.html")

                    posts.append((meta["date"], slug, meta["title"], meta["description"], cat_path, cat_key))
            except Exception as e:
                print(f"  ERROR: {e}")
                sys.exit(1)

    print(f"\nTotal posts: {len(posts)}")

    if posts:
        posts.sort(key=lambda x: x[0], reverse=True)

        # Create index
        cards = []
        for date, slug, title, desc, cat_path, cat_key in posts:
            cards.append(f"""
        <div class="card">
          <div class="meta">{date} · <a href="/{cat_path}.html">{CATALOGS.get(cat_path, CATALOGS['traffic'])['name']}</a></div>
          <h2><a href="/{slug}.html">{title}</a></h2>
          <p>{desc}</p>
        </div>
        """)

        index_content = f"<h1>Статьи и заметки</h1>\n{''.join(cards)}"
        index_html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Блог и статьи — IraSkaZ</title>
  <meta name="description" content="Статьи Ирины Крюковой (IraSkaZ) о самости, мышлении и реализации замысла">
  <style>
    :root {{
      --bg: #042e32;
      --bg-card: #063d42;
      --accent: #00f0ff;
      --gold: #d4af37;
      --text: #f0f7f7;
      --muted: #9ec4c7;
    }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.7;
    }}
    header, footer {{
      max-width: 820px;
      margin: 0 auto;
      padding: 24px 20px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid rgba(0, 240, 255, 0.15);
    }}
    footer {{
      border-bottom: none;
      border-top: 1px solid rgba(0, 240, 255, 0.15);
      margin-top: 60px;
      font-size: 14px;
      color: var(--muted);
      flex-wrap: wrap;
      gap: 12px;
    }}
    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .brand {{ font-weight: 700; font-size: 20px; color: var(--gold); letter-spacing: 0.5px; }}
    main {{ max-width: 820px; margin: 40px auto; padding: 0 20px; }}
    h1 {{ color: #ffffff; font-size: 32px; line-height: 1.25; margin-bottom: 12px; }}
    h2, h3 {{ color: var(--accent); margin-top: 32px; }}
    .meta {{ color: var(--gold); font-size: 14px; margin-bottom: 28px; }}
    .card {{
      background: var(--bg-card);
      border: 1px solid rgba(0, 240, 255, 0.2);
      border-radius: 12px;
      padding: 24px;
      margin-bottom: 20px;
    }}
    .card h2 {{ margin-top: 0; font-size: 22px; }}
    .cta-box {{
      margin-top: 48px;
      padding: 24px;
      border-radius: 12px;
      background: linear-gradient(135deg, rgba(0,240,255,0.1), rgba(212,175,55,0.12));
      border: 1px solid var(--gold);
    }}
  </style>
</head>
<body>
  <header>
    <a href="/" class="brand">IraSkaZ | Журнал</a>
    <nav>
      <a href="https://iraskaz.ru/">Основной сайт</a> &nbsp;·&nbsp;
      <a href="https://t.me/IraSkaZ_present">Реализация Замысла</a>
    </nav>
  </header>
  <main>
    {index_content}
  </main>
  <footer>
    <span>© Крюкова Ирина Сергеевна (IraSkaZ / К.И.С.)</span>
    <span>
      <a href="https://iraskaz.ru/">iraskaz.ru</a> ·
      <a href="https://t.me/IraSkaZ_present">Реализация Замысла</a> ·
      <a href="https://t.me/ganesha_dengi_bot">Ganesha: Деньги</a> ·
      <a href="mailto:hello@iraskaz.ru">hello@iraskaz.ru</a>
    </span>
  </footer>
</body>
</html>
"""
        with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as out:
            out.write(index_html)
        print("Created: index.html")

        # Create category pages
        for cat_key, cat_data in CATALOGS.items():
            cat_posts = [p for p in posts if p[5] == cat_key]
            if cat_posts:
                cat_cards = []
                for date, slug, title, desc, cat_path, _ in cat_posts:
                    cat_cards.append(f"""
            <div class="card">
              <div class="meta">{date}</div>
              <h2><a href="/{slug}.html">{title}</a></h2>
              <p>{desc}</p>
            </div>
            """)
                catalog_html = f"<h1>{cat_data['name']}</h1>\n{''.join(cat_cards)}"
                catalog_page = f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{cat_data['name']} — {cat_data['path']} — IraSkaZ</title>
  <meta name="description" content="{cat_data['name']} Ирины Крюковой (IraSkaZ)">
  <style>
    :root {{
      --bg: #042e32;
      --bg-card: #063d42;
      --accent: #00f0ff;
      --gold: #d4af37;
      --text: #f0f7f7;
      --muted: #9ec4c7;
    }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.7;
    }}
    header, footer {{
      max-width: 820px;
      margin: 0 auto;
      padding: 24px 20px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid rgba(0, 240, 255, 0.15);
    }}
    footer {{
      border-bottom: none;
      border-top: 1px solid rgba(0, 240, 255, 0.15);
      margin-top: 60px;
      font-size: 14px;
      color: var(--muted);
      flex-wrap: wrap;
      gap: 12px;
    }}
    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .brand {{ font-weight: 700; font-size: 20px; color: var(--gold); letter-spacing: 0.5px; }}
    main {{ max-width: 820px; margin: 40px auto; padding: 0 20px; }}
    h1 {{ color: #ffffff; font-size: 32px; line-height: 1.25; margin-bottom: 12px; }}
    h2, h3 {{ color: var(--accent); margin-top: 32px; }}
    .meta {{ color: var(--gold); font-size: 14px; margin-bottom: 28px; }}
    .card {{
      background: var(--bg-card);
      border: 1px solid rgba(0, 240, 255, 0.2);
      border-radius: 12px;
      padding: 24px;
      margin-bottom: 20px;
    }}
    .card h2 {{ margin-top: 0; font-size: 22px; }}
    .cta-box {{
      margin-top: 48px;
      padding: 24px;
      border-radius: 12px;
      background: linear-gradient(135deg, rgba(0,240,255,0.1), rgba(212,175,55,0.12));
      border: 1px solid var(--gold);
    }}
  </style>
</head>
<body>
  <header>
    <a href="/" class="brand">IraSkaZ | Журнал</a>
    <nav>
      <a href="https://iraskaz.ru/">Основной сайт</a> &nbsp;·&nbsp;
      <a href="https://t.me/IraSkaZ_present">Реализация Замысла</a>
    </nav>
  </header>
  <main>
    {catalog_html}
  </main>
  <footer>
    <span>© Крюкова Ирина Сергеевна (IraSkaZ / К.И.С.)</span>
    <span>
      <a href="https://iraskaz.ru/">iraskaz.ru</a> ·
      <a href="https://t.me/IraSkaZ_present">Реализация Замысла</a> ·
      <a href="https://t.me/ganesha_dengi_bot">Ganesha: Деньги</a> ·
      <a href="mailto:hello@iraskaz.ru">hello@iraskaz.ru</a>
    </span>
  </footer>
</body>
</html>
"""
                with open(os.path.join(OUT_DIR, f"{cat_data['path']}.html"), "w", encoding="utf-8") as out:
                    out.write(catalog_page)
                print(f"Created: {cat_data['path']}.html")
    else:
        print("No posts found!")

    print("\nBuild completed successfully!")

if __name__ == "__main__":
    build()
