import urllib.parse

from flask import current_app, render_template_string, request, session, url_for

import config
from core.i18n import tr

_NAV_ITEMS = []

_NAV_ICONS = {
    "nav_browse": "👕",
    "nav_shops": "🏪",
    "nav_offers": "🏷️",
    "nav_qr": "📱",
    "nav_dashboard": "📦",
    "nav_my_offers": "🏷️",
    "nav_login": "🔑",
    "nav_register": "➕",
    "nav_approvals": "🛡️",
    "nav_logout": "🚪",
}

_ACCOUNT_KEYS = {
    "nav_dashboard",
    "nav_my_offers",
    "nav_logout",
    "nav_login",
    "nav_register",
    "nav_approvals",
}

_UI_LABELS = {
    "en": {
        "menu_btn": "Open menu",
        "close_label": "Close menu",
        "sec_shop": "Shop & Browse",
        "sec_account": "Owner & Admin",
        "sec_lang": "Language",
        "signed_in": "Signed in",
    },
    "hi": {
        "menu_btn": "मेन्यू खोलें",
        "close_label": "मेन्यू बंद करें",
        "sec_shop": "शॉप और कपड़े",
        "sec_account": "ओनर और एडमिन",
        "sec_lang": "भाषा",
        "signed_in": "लॉगिन",
    },
    "pa": {
        "menu_btn": "ਮੇਨੂ ਖੋਲ੍ਹੋ",
        "close_label": "ਮੇਨੂ ਬੰਦ ਕਰੋ",
        "sec_shop": "ਸ਼ਾਪ ਅਤੇ ਕੱਪੜੇ",
        "sec_account": "ਓਨਰ ਅਤੇ ਐਡਮਿਨ",
        "sec_lang": "ਭਾਸ਼ਾ",
        "signed_in": "ਲਾਗਇਨ",
    },
}


def register_nav_item(label_key, endpoint, role="all", order=50):
    """Allows plug-in modules to register menu links without duplicates."""
    for existing in _NAV_ITEMS:
        if existing["endpoint"] == endpoint and existing["role"] == role:
            existing["label_key"] = label_key
            existing["order"] = order
            return
    _NAV_ITEMS.append({
        "label_key": label_key,
        "endpoint": endpoint,
        "role": role,
        "order": order,
    })


def inject_nav():
    """Provides grouped nav items & language state to the compact hamburger drawer."""
    is_owner = "shop_id" in session
    shop_items = []
    account_items = []

    for item in sorted(_NAV_ITEMS, key=lambda x: x["order"]):
        role = item["role"]
        if role == "owner" and not is_owner:
            continue
        if role == "guest" and is_owner:
            continue
        if item["endpoint"] not in current_app.view_functions:
            continue

        entry = {
            "label": tr(item["label_key"]),
            "label_key": item["label_key"],
            "icon": _NAV_ICONS.get(item["label_key"], "•"),
            "endpoint": item["endpoint"],
            "url": url_for(item["endpoint"]),
            "active": (request.endpoint == item["endpoint"]),
        }
        if role in ("owner", "guest") or item["label_key"] in _ACCOUNT_KEYS:
            account_items.append(entry)
        else:
            shop_items.append(entry)

    current_lang = session.get("lang", config.DEFAULT_LANGUAGE)
    if current_lang not in _UI_LABELS:
        current_lang = "en"

    raw_next = request.full_path if request.query_string else request.path
    if not raw_next or not raw_next.startswith("/") or raw_next.startswith("//"):
        raw_next = "/"

    return {
        "nav_items": shop_items + account_items,
        "nav_shop_items": shop_items,
        "nav_account_items": account_items,
        "current_lang": current_lang,
        "ui_labels": _UI_LABELS[current_lang],
        "nav_next_encoded": urllib.parse.quote(raw_next, safe=""),
    }


BASE_HTML = """<!doctype html>
<html lang="{{ current_lang }}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#1e3a8a">
  <link rel="manifest" href="/manifest.json">
  <title>{% if page_title %}{{ page_title }} | {% endif %}{{ t['app_name'] }}</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, body { max-width: 100%; overflow-x: hidden; }
    body {
      font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
      background: #f3f4f6;
      color: #111827;
      line-height: 1.45;
      min-height: 100vh;
      display: flex;
      flex-direction: column;
    }

    /* ---------- Compact Single-Line Sticky Header ---------- */
    .sh-header {
      position: sticky;
      top: 0;
      z-index: 1000;
      height: 48px;
      background: #1e3a8a;
      color: #ffffff;
      padding: 0 12px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      box-shadow: 0 2px 6px rgba(15, 23, 42, 0.18);
    }
    .sh-brand {
      color: #ffffff;
      text-decoration: none;
      font-weight: 800;
      font-size: 1.05rem;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .sh-menu-btn {
      width: 40px;
      height: 36px;
      border: 1px solid rgba(255, 255, 255, 0.28);
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.14);
      color: #ffffff;
      font-size: 1.25rem;
      line-height: 1;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }
    .sh-menu-btn:hover,
    .sh-menu-btn:active { background: rgba(255, 255, 255, 0.26); }

    /* ---------- Slide-Out Side Drawer (hidden until ☰ is tapped) ---------- */
    .sh-backdrop {
      position: fixed;
      inset: 0;
      z-index: 1100;
      background: rgba(15, 23, 42, 0.48);
      opacity: 0;
      visibility: hidden;
      pointer-events: none;
      transition: opacity 0.2s ease, visibility 0.2s ease;
    }
    .sh-backdrop.open {
      opacity: 1;
      visibility: visible;
      pointer-events: auto;
    }
    .sh-drawer {
      position: fixed;
      top: 0;
      right: 0;
      bottom: 0;
      z-index: 1110;
      width: min(295px, 84vw);
      background: #ffffff;
      color: #111827;
      box-shadow: -8px 0 28px rgba(15, 23, 42, 0.22);
      transform: translateX(100%);
      visibility: hidden;
      pointer-events: none;
      transition: transform 0.22s ease, visibility 0.22s ease;
      display: flex;
      flex-direction: column;
      overflow-y: auto;
    }
    .sh-drawer.open {
      transform: translateX(0);
      visibility: visible;
      pointer-events: auto;
    }
    .sh-drawer-head {
      height: 50px;
      padding: 0 12px 0 16px;
      background: #1e3a8a;
      color: #ffffff;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-shrink: 0;
    }
    .sh-drawer-title {
      font-weight: 800;
      font-size: 1rem;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .sh-close-btn {
      width: 34px;
      height: 34px;
      border: none;
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.16);
      color: #ffffff;
      font-size: 1.1rem;
      font-weight: 700;
      cursor: pointer;
    }
    .sh-drawer-user {
      margin: 12px 12px 0;
      padding: 8px 10px;
      background: #dcfce7;
      color: #166534;
      border-radius: 8px;
      font-size: 0.84rem;
      font-weight: 600;
    }
    .sh-drawer-section {
      padding: 12px 12px 4px;
    }
    .sh-drawer-label {
      font-size: 0.72rem;
      font-weight: 800;
      color: #6b7280;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      padding: 0 6px 6px;
    }
    .sh-drawer-link {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 10px 10px;
      border-radius: 9px;
      text-decoration: none;
      color: #1f2937;
      font-weight: 600;
      font-size: 0.94rem;
      margin-bottom: 3px;
    }
    .sh-drawer-link:hover { background: #eff6ff; color: #1e3a8a; }
    .sh-drawer-link.active { background: #dbeafe; color: #1e3a8a; }
    .sh-drawer-link.danger { color: #991b1b; }
    .sh-drawer-link.danger:hover { background: #fee2e2; }
    .sh-lang-row {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 6px;
      padding-bottom: 12px;
    }
    .sh-lang-pill {
      text-align: center;
      text-decoration: none;
      padding: 7px 6px;
      border-radius: 8px;
      font-size: 0.8rem;
      font-weight: 700;
      background: #f3f4f6;
      color: #374151;
      border: 1px solid #e5e7eb;
    }
    .sh-lang-pill.active {
      background: #1e3a8a;
      color: #ffffff;
      border-color: #1e3a8a;
    }

    /* ---------- Shared Layout & UI Classes ---------- */
    .container {
      width: 100%;
      max-width: 1120px;
      margin: 0 auto;
      padding: 12px 14px 28px;
      flex: 1;
    }
    .card {
      background: #ffffff;
      border: 1px solid #e5e7eb;
      border-radius: 12px;
      padding: 14px 16px;
      margin-bottom: 14px;
      box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
    }
    .muted { color: #6b7280; font-size: 0.92rem; }
    .meta { color: #4b5563; font-size: 0.84rem; }
    .price { font-size: 1.15rem; font-weight: 800; color: #111827; }

    .btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 5px;
      padding: 8px 14px;
      border: none;
      border-radius: 8px;
      font-weight: 700;
      font-size: 0.9rem;
      text-decoration: none;
      cursor: pointer;
      transition: opacity 0.15s ease;
    }
    .btn:hover { opacity: 0.92; }
    .btn-sm { padding: 5px 10px; font-size: 0.8rem; border-radius: 7px; }
    .btn-primary { background: #1e3a8a; color: #ffffff; }
    .btn-secondary { background: #e5e7eb; color: #111827; }
    .btn-success { background: #15803d; color: #ffffff; }
    .btn-danger { background: #dc2626; color: #ffffff; }

    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.72rem;
      font-weight: 700;
      white-space: nowrap;
    }
    .badge-ok { background: #dcfce7; color: #166534; }
    .badge-no { background: #fee2e2; color: #991b1b; }
    .badge-warn { background: #fef3c7; color: #92400e; }
    .badge-info { background: #dbeafe; color: #1e40af; }

    .form-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
      gap: 10px;
      margin-bottom: 10px;
    }
    label {
      display: block;
      font-size: 0.82rem;
      font-weight: 700;
      color: #374151;
      margin-bottom: 4px;
    }
    input, select, textarea {
      width: 100%;
      padding: 8px 10px;
      border: 1px solid #d1d5db;
      border-radius: 8px;
      font-size: 0.92rem;
      background: #ffffff;
      color: #111827;
      font-family: inherit;
    }
    input[type="checkbox"], input[type="radio"] { width: auto; }
    input:focus, select:focus, textarea:focus {
      outline: 2px solid #93c5fd;
      border-color: #2563eb;
    }

    .row-actions {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
      align-items: center;
      margin-top: 8px;
    }
    .inline-form { display: inline-flex; align-items: center; gap: 6px; }
    .chip-row { display: flex; gap: 6px; flex-wrap: wrap; }

    .stats {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 10px;
      margin-bottom: 14px;
    }
    .stat-box {
      background: #ffffff;
      border: 1px solid #e5e7eb;
      border-radius: 10px;
      padding: 12px 10px;
      text-align: center;
    }
    .stat-num { font-size: 1.45rem; font-weight: 800; color: #1e3a8a; line-height: 1.15; }

    .items-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
      gap: 12px;
    }
    .item-card {
      background: #ffffff;
      border: 1px solid #e5e7eb;
      border-radius: 12px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }
    .item-img { width: 100%; height: 175px; object-fit: cover; background: #e5e7eb; }
    .item-placeholder {
      width: 100%; height: 175px; background: #e0e7ff;
      display: flex; align-items: center; justify-content: center; font-size: 3rem;
    }
    .item-body { padding: 12px; flex: 1; display: flex; flex-direction: column; gap: 5px; }

    .flash {
      padding: 9px 12px;
      border-radius: 8px;
      margin-bottom: 10px;
      font-size: 0.88rem;
      font-weight: 600;
    }
    .flash.success { background: #dcfce7; color: #166534; border: 1px solid #86efac; }
    .flash.danger { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; }
    .flash.warning { background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; }

    footer {
      text-align: center;
      padding: 12px;
      font-size: 0.78rem;
      color: #6b7280;
    }

    /* ---------- Phone-Screen Tightening (puts shop clothes right up top) ---------- */
    @media (max-width: 640px) {
      .container { padding: 8px 8px 20px; }
      .card { padding: 10px 11px; margin-bottom: 9px; border-radius: 10px; }
      main .other-stores-bar { padding: 6px 9px; margin-bottom: 8px; gap: 6px; }
      main .other-stores-btn { padding: 4px 10px; font-size: 0.75rem; }
      main .hero-acts {
        flex-wrap: nowrap;
        overflow-x: auto;
        -webkit-overflow-scrolling: touch;
        gap: 5px;
        padding-bottom: 2px;
        scrollbar-width: none;
      }
      main .hero-acts::-webkit-scrollbar { display: none; }
      main .hero-acts .btn {
        flex-shrink: 0;
        white-space: nowrap;
        padding: 5px 9px;
        font-size: 0.75rem;
      }
      main .tab-bar { gap: 5px; margin-bottom: 8px; scrollbar-width: none; }
      main .tab-bar::-webkit-scrollbar { display: none; }
      main .tab-pill { padding: 5px 10px; font-size: 0.77rem; }
      main .sec-head { margin: 10px 2px 6px; }
      main .sec-head h3 { font-size: 0.92rem; }
      main .fk-img-box { height: 112px; }
      .items-grid { grid-template-columns: 1fr; gap: 9px; }
    }

    @media print {
      .sh-header, .sh-backdrop, .sh-drawer, footer, .no-print { display: none !important; }
      body { background: #ffffff !important; }
      .container { max-width: 100% !important; padding: 0 !important; }
    }
  </style>
</head>
<body>
  <header class="sh-header no-print">
    <a href="/" class="sh-brand">👕 {{ t['app_name'] }}</a>
    <button
      type="button"
      class="sh-menu-btn"
      id="shMenuOpen"
      aria-label="{{ ui_labels['menu_btn'] }}"
      aria-expanded="false"
      aria-controls="shSideDrawer"
      title="{{ ui_labels['menu_btn'] }}"
    >☰</button>
  </header>

  <div class="sh-backdrop no-print" id="shBackdrop"></div>
  <aside class="sh-drawer no-print" id="shSideDrawer" aria-hidden="true">
    <div class="sh-drawer-head">
      <span class="sh-drawer-title">👕 {{ t['app_name'] }}</span>
      <button
        type="button"
        class="sh-close-btn"
        id="shMenuClose"
        aria-label="{{ ui_labels['close_label'] }}"
      >✕</button>
    </div>

    {% if session.get('shop_id') and session.get('shop_name') %}
      <div class="sh-drawer-user">✅ {{ ui_labels['signed_in'] }}: {{ session.get('shop_name') }}</div>
    {% endif %}

    {% if nav_shop_items %}
      <div class="sh-drawer-section">
        <div class="sh-drawer-label">{{ ui_labels['sec_shop'] }}</div>
        {% for item in nav_shop_items %}
          <a
            href="{{ item['url'] }}"
            class="sh-drawer-link{% if item['active'] %} active{% endif %}"
          ><span>{{ item['icon'] }}</span><span>{{ item['label'] }}</span></a>
        {% endfor %}
      </div>
    {% endif %}

    {% if nav_account_items %}
      <div class="sh-drawer-section">
        <div class="sh-drawer-label">{{ ui_labels['sec_account'] }}</div>
        {% for item in nav_account_items %}
          <a
            href="{{ item['url'] }}"
            class="sh-drawer-link{% if item['active'] %} active{% endif %}{% if item['label_key'] == 'nav_logout' %} danger{% endif %}"
          ><span>{{ item['icon'] }}</span><span>{{ item['label'] }}</span></a>
        {% endfor %}
      </div>
    {% endif %}

    <div class="sh-drawer-section" style="margin-top:auto;">
      <div class="sh-drawer-label">{{ ui_labels['sec_lang'] }}</div>
      <div class="sh-lang-row">
        <a href="/set_lang/en?next={{ nav_next_encoded }}" class="sh-lang-pill{% if current_lang == 'en' %} active{% endif %}">English</a>
        <a href="/set_lang/hi?next={{ nav_next_encoded }}" class="sh-lang-pill{% if current_lang == 'hi' %} active{% endif %}">हिंदी</a>
        <a href="/set_lang/pa?next={{ nav_next_encoded }}" class="sh-lang-pill{% if current_lang == 'pa' %} active{% endif %}">ਪੰਜਾਬੀ</a>
      </div>
    </div>
  </aside>

  <main class="container">
    {% with messages = get_flashed_messages(with_categories=true) %}
      {% if messages %}
        {% for category, msg in messages %}
          <div class="flash {{ category }}">{{ msg }}</div>
        {% endfor %}
      {% endif %}
    {% endwith %}

    {{ body_content | safe }}
  </main>

  <footer class="no-print">{{ t['app_name'] }}</footer>

  <script>
    (function () {
      const openBtn = document.getElementById("shMenuOpen");
      const closeBtn = document.getElementById("shMenuClose");
      const drawer = document.getElementById("shSideDrawer");
      const backdrop = document.getElementById("shBackdrop");

      function setMenu(open) {
        if (!drawer || !backdrop || !openBtn) return;
        drawer.classList.toggle("open", open);
        backdrop.classList.toggle("open", open);
        drawer.setAttribute("aria-hidden", open ? "false" : "true");
        openBtn.setAttribute("aria-expanded", open ? "true" : "false");
        document.body.style.overflow = open ? "hidden" : "";
      }

      if (openBtn) openBtn.addEventListener("click", () => setMenu(true));
      if (closeBtn) closeBtn.addEventListener("click", () => setMenu(false));
      if (backdrop) backdrop.addEventListener("click", () => setMenu(false));
      if (drawer) {
        drawer.querySelectorAll("a").forEach((a) => {
          a.addEventListener("click", () => setMenu(false));
        });
      }
      document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") setMenu(false);
      });

      if ("serviceWorker" in navigator) {
        navigator.serviceWorker.register("/sw.js").catch(() => {});
      }
    })();
  </script>
</body>
</html>
"""


def render_page(body_html, title="", **context):
    """Renders a module template safely inside the shared mobile-first layout."""
    body_rendered = render_template_string(body_html, **context)
    return render_template_string(
        BASE_HTML,
        page_title=title,
        body_content=body_rendered,
        title=title,
        **context,
    )
