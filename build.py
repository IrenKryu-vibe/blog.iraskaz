import os
import re
import markdown

POSTS_DIR = "posts"
OUT_DIR = "_site"
CATALOGS = {
    "traffic": {"name": "Трафик и продажи", "path": "traffic_sales", "channel": "https://t.me/traffic_sales"},
    "mentoring": {"name": "Личное развитие", "path": "lichny-brend", "channel": "https://t.me/IraSkaZ_case"},
    "money": {"name": "Деньги", "path": "denga", "channel": "https://t.me/ganesha_dengi_bot"}
}

TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} — IraSkaZ</title>
  <meta name="description" content="{description}">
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
    {content}
  </main>
  <footer>
    <span>© Крюкова Ирина Сергеевна (IraSkaZ / К.И.С.)</span>
    <span>
      <a href="https://iraskaz.ru/">iraskaz.ru</a> ·
      <a href="https://t.me/IraSkaZ_present">Реализация Замысла</a> ·
      <a href="https://t.me/traffic_sales">Трафик и продажи</a> ·
      <a href="https://t.me/IraSkaZ_case">Кейсы и разборы</a> ·
      <a href="https://t.me/ganesha_dengi_bot">Ganesha: Деньги</a> ·
      <a href="mailto:hello@iraskaz.ru">hello@iraskaz.ru</a>
    </span>
  </footer>
</body>
</html>
"""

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
    os.makedirs(OUT_DIR, exist_ok=True)
    posts = []

    if os.path.exists(POSTS_DIR):
        for fname in sorted(os.listdir(POSTS_DIR), reverse=True):
            if not fname.endswith(".md"):
                continue
            slug = fname[:-3]
            with open(os.path.join(POSTS_DIR, fname), "r", encoding="utf-8") as f:
                meta, body = parse_frontmatter(f.read())

            html_body = markdown.markdown(body, extensions=["extra", "tables"])
            article_html = f"""
            <article>
              <h1>{meta['title']}</h1>
              <div class="meta">{meta['date']}</div>
              {html_body}
              <div class="cta-box">
                <strong>Что дальше?</strong><br>
                {f'<a href="{CATALOGS[meta.get("category", "")]["channel"]}">Перейти в канал «{CATALOGS[meta.get("category", "")]["name"]}»</a><br>' if meta.get("category") else ''}
                Программы, диагностика и метод «ХАРАШО» — на <a href="https://iraskaz.ru/">iraskaz.ru</a>.
              </div>
            </article>
            """
            page = TEMPLATE.format(
                title=meta["title"],
                description=meta["description"],
                content=article_html,
            )
            cat_key = meta.get("category", "traffic")
            cat_path = CATALOGS.get(cat_key, CATALOGS["traffic"])["path"]
            with open(os.path.join(OUT_DIR, f"{slug}.html"), "w", encoding="utf-8") as out:
                out.write(page)

            posts.append((meta["date"], slug, meta["title"], meta["description"], cat_path, cat_key))

    posts.sort(key=lambda x: x[0], reverse=True)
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

    catalog_content = ""
    for cat_key, cat_data in CATALOGS.items():
        cat_posts = [p for p in posts if p[5] == cat_key]
        if cat_posts:
            cat_cards = []
            for date, slug, title, desc, cat_path, _ in cat_posts:
                cat_cards.append(f"""
            <div class="card">
              <div class="meta">{date} · <a href="/{cat_data['path']}.html">{cat_data['name']}</a></div>
              <h2><a href="/{slug}.html">{title}</a></h2>
              <p>{desc}</p>
            </div>
            """)
            catalog_content += f"""
      <h2>{cat_data['name']}</h2>
      {''.join(cat_cards)}
      """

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
            with open(os.path.join(OUT_DIR, f"{cat_data['path']}.html"), "w", encoding="utf-8") as out:
                out.write(TEMPLATE.format(
                    title=f"{cat_data['name']} — {cat_data['path']}",
                    description=f"{cat_data['name']} Ирины Крюковой (IraSkaZ)",
                    content=catalog_html,
                ))

if __name__ == "__main__":
    build()
