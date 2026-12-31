"""Build the static sites from site-src/: mnemecho.com (the learner app, pages/ into
site/) and the developer site at api.mnemecho.com (dev/ into site-dev/, served by
the app server on the API hostname). The two are kept apart so mnemecho.com shows
only the learner app.

Each page in site-src/pages/<lang>/<name>.html starts with header lines
(title:, description:), a line '---', then its body HTML. The build wraps every
body in one layout, so the header, language switch and company footer never drift
between pages. Stdlib only; Cloudflare Pages serves site/ as built (no build step).

    python3 tools/build_site.py          build
    python3 tools/build_site.py --check  build, then fail on a placeholder or dash
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "site-src"
OUT = ROOT / "site"
OUT_DEV = ROOT / "site-dev"
LANGS = ("en", "nl")

CHROME = {
    "en": {
        "nav": [("", "Learn Dutch"), ("pricing", "Pricing")],
        "dev_nav": [("", "Pronunciation API"), ("docs", "Docs"), ("pricing", "Plans"), ("status", "Status")],
        "sign_in": "Sign in",
        "toc": "On this page",
        "switch": "Nederlands",
        "legal": [("terms", "Terms"), ("privacy", "Privacy"), ("refunds", "Refunds"), ("credits", "Credits")],
        "company": "mnemEcho is a product of",
        "vat": "VAT",
        "draft": "Draft: these terms are not in force yet. They take effect when paid plans open.",
        "skip": "Skip to content",
    },
    "nl": {
        "nav": [("", "Nederlands leren"), ("pricing", "Prijzen")],
        "dev_nav": [("", "Uitspraak-API"), ("docs", "Docs"), ("pricing", "Abonnementen"), ("status", "Status")],
        "sign_in": "Inloggen",
        "toc": "Op deze pagina",
        "switch": "English",
        "legal": [("terms", "Voorwaarden"), ("privacy", "Privacy"), ("refunds", "Terugbetaling"), ("credits", "Credits")],
        "company": "mnemEcho is een product van",
        "vat": "btw",
        "draft": "Concept: deze voorwaarden gelden nog niet. Ze gaan in wanneer de betaalde abonnementen openen.",
        "skip": "Naar de inhoud",
    },
}
LEGAL_PAGES = {"terms", "privacy", "refunds"}

# Plain links to mnemEcho's own channels on every page of both sites (2026-12-11). Inline SVG
# in currentColor: nothing is loaded from LinkedIn or Telegram, so privacy is unchanged.
SOCIAL = [
    ("https://www.linkedin.com/company/mnemecho", "LinkedIn",
     "M4 2h16a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z"
     "M7 5.4a1.6 1.6 0 1 0 0 3.2a1.6 1.6 0 1 0 0-3.2zM5.6 10h2.8v8H5.6z"
     "M10.5 10h2.7v1.2c.5-.8 1.5-1.4 2.8-1.4c2.2 0 3.2 1.3 3.2 3.8V18h-2.8v-4"
     "c0-1.2-.4-1.9-1.4-1.9s-1.7.7-1.7 1.9v4h-2.8z"),
    ("https://t.me/mnemecho", "Telegram",
     "M12 2a10 10 0 1 0 0 20a10 10 0 1 0 0-20z"
     "M6.3 11.6l10.2-3.9c.5-.2.9.1.8.8l-1.7 8.1c-.1.6-.5.7-1 .5l-2.6-1.9-1.3 1.2"
     "c-.1.1-.3.3-.6.3l.2-2.7 4.9-4.4c.2-.2 0-.3-.3-.1l-6 3.8-2.6-.8c-.6-.2-.6-.6.1-.9z"),
    # The capital E matters: the lower case address failed once (marketing, 2026-12-29).
    ("https://www.facebook.com/mnemEcho", "Facebook",
     "M12 2a10 10 0 0 0-1.6 19.9v-7H7.9V12h2.5V9.8c0-2.5 1.5-3.9 3.8-3.9c1.1 0 2.2.2 2.2.2"
     "v2.5h-1.2c-1.2 0-1.6.8-1.6 1.5V12h2.7l-.4 2.9h-2.3v7A10 10 0 0 0 12 2z"),
]


def social_links(lang: str, named: bool = False) -> str:
    """The channel links: icons alone, or (footer) each with its name beside it."""
    on = "on" if lang == "en" else "op"
    return '<span class="social">' + "".join(
        f'<a href="{url}" target="_blank" rel="noopener" aria-label="{label}" title="{label}">'
        f'<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">'
        f'<path fill="currentColor" fill-rule="evenodd" d="{d}"/></svg>{net if named else ""}</a>'
        for url, net, d in SOCIAL for label in [f"mnemEcho {on} {net}"]) + "</span>"


def url_of(lang: str, name: str) -> str:
    return f"/{lang}/{name + '/' if name else ''}"


def read_page(path: Path) -> tuple[dict[str, str], str]:
    head, sep, body = path.read_text(encoding="utf-8").partition("\n---\n")
    if not sep:
        raise ValueError(f"{path}: no '---' line after the header")
    meta = dict(line.split(":", 1) for line in head.strip().splitlines())
    return {k.strip(): v.strip() for k, v in meta.items()}, body


def include(text: str, lang: str) -> str:
    """{{> name}} is site-src/parts/name.<lang>.html, for a piece two pages share."""
    return re.sub(r"\{\{> (\w+)\}\}\n?",
                  lambda m: (SRC / "parts" / f"{m.group(1)}.{lang}.html").read_text(encoding="utf-8"), text)


def fill(text: str, site: dict) -> str:
    """{{key}} from site.json; an unknown key is an error, never left in the page."""
    def one(m: re.Match) -> str:
        key = m.group(1)
        if key not in site:
            raise KeyError(f"unknown placeholder {{{{{key}}}}}")
        return html.escape(str(site[key]))
    return re.sub(r"\{\{(\w+)\}\}", one, text)


BAND_PAGES = {"", "pricing", "terms", "privacy", "refunds", "credits", "docs", "status"}


def postcode_together(address: str) -> str:
    """'4815 GW Breda' stays on one line, so the town never stands alone under the rest."""
    street, _, town = html.escape(address).rpartition(", ")
    return f"{street}, " + town.replace(" ", "&nbsp;")


def header(lang: str, name: str, site: dict, dev: bool = False) -> str:
    """The logo, the menu and the language switch. The learner site's menu ends with Sign
    in, the app's own address: it opens the app, or the sign in page first."""
    c = CHROME[lang]
    other = "nl" if lang == "en" else "en"
    current = ' aria-current="page"'
    nav = "".join(
        f'<a href="{url_of(lang, n)}"{current if n == name else ""}>{label}</a>'
        for n, label in c["dev_nav" if dev else "nav"])
    if not dev:
        nav += f'<a class="nav-in" href="{site["app_url"]}">{c["sign_in"]}</a>'
    twin = "" if name == "404" else name
    return f"""<header class="top">
  <a class="brand" href="{url_of(lang, "")}" aria-label="mnemEcho">
    <img class="logo-light" src="/assets/mnemecho-lockup.svg" alt="mnemEcho" width="150" height="31">
    <img class="logo-dark" src="/assets/mnemecho-lockup-dark.svg" alt="" width="150" height="31">
  </a>
  <nav class="nav">{nav}</nav>
  <a class="lang" href="{url_of(other, twin)}" hreflang="{other}" lang="{other}" data-lang="{other}">{c["switch"]}</a>
</header>"""


def share_tags(title: str, description: str, lang: str, url: str, site: dict) -> str:
    """What a chat or a feed shows for a shared link (tools/share_image.py makes the picture)."""
    e = html.escape
    picture = f'{site["base_url"]}/assets/share-{lang}.png'
    return "\n".join([
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="mnemEcho">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(description)}">',
        f'<meta property="og:url" content="{url}">',
        f'<meta property="og:image" content="{picture}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta name="twitter:card" content="summary_large_image">']) + "\n"


TOC_PAGES = {"terms", "privacy"}


def with_contents(body: str, label: str) -> str:
    """A legal page with a list of its own headings beside the text. Headings without an
    id get one: a7 for 'A7. Payment', else the place in the page."""
    links = []

    def one(m: re.Match) -> str:
        level, attrs, text = m.groups()
        found = re.search(r'id="([^"]+)"', attrs)
        clause = re.match(r"([A-Z]\d+)\.", text)
        anchor = found.group(1) if found else clause.group(1).lower() if clause else f"part-{len(links) + 1}"
        links.append(f'<li><a class="{"toc-sub" if level == "3" else "toc-part"}" href="#{anchor}">{text}</a></li>')
        return f'<h{level} id="{anchor}">{text}</h{level}>'

    body = re.sub(r"<h([23])([^>]*)>(.*?)</h\1>", one, body)
    nav = (f'<nav class="page-toc" aria-label="{label}"><p>{label}</p><ul>' + "".join(links) + "</ul></nav>\n")
    if '<section class="band band-doc">\n' not in body:
        raise ValueError("a page with contents needs a band-doc section")
    return body.replace('<section class="band band-doc">\n', '<section class="band band-doc has-toc">\n' + nav, 1)


def render(lang: str, name: str, meta: dict, body: str, site: dict, dev: bool = False) -> str:
    c = CHROME[lang]
    # The developer site has its own API terms; every other legal page is mnemecho.com's.
    legal = " · ".join(
        f'<a href="{url_of(lang, n) if (n == "terms" or not dev) else site["learner_url"] + url_of(lang, n)}">{label}</a>'
        for n, label in c["legal"])
    alternates = "".join(
        f'<link rel="alternate" hreflang="{l}" href="{site["base_url"]}{url_of(l, name)}">' for l in LANGS)
    draft = (f'<p class="draft" role="note">{c["draft"]}</p>'
             if site["legal_draft"] and name in LEGAL_PAGES else "")
    title = meta["title"] if not name else f'{meta["title"]} · mnemEcho'
    # Paddle's checkout runs on the learner pricing page only (phase 187).
    checkout = (f'<script src="{PADDLE_JS}" defer></script>\n'
                '<script src="/assets/checkout.js" defer></script>\n'
                if name == "pricing" and not dev else "")
    # Pages in the band layout (site.css, .bands): every page of both sites today.
    bands = " bands" if name in BAND_PAGES else ""
    # .learn: mnemecho.com's own layout; the API site keeps the centred one.
    bands += "" if dev else " learn"
    if not dev and name in TOC_PAGES:
        body = with_contents(body, c["toc"])
    share = "" if dev else share_tags(title, meta["description"], lang, site["base_url"] + url_of(lang, name), site)
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(meta["description"])}">
<link rel="canonical" href="{site["base_url"]}{url_of(lang, name)}">
{share}{alternates}<link rel="alternate" hreflang="x-default" href="{site["base_url"]}/">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/assets/favicon-32.png" sizes="32x32">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<link rel="stylesheet" href="/assets/site.css">
<script src="/assets/site.js" defer></script>
{checkout}</head>
<body class="page-{name or ('api' if dev else 'home')}{bands}">
<a class="skip" href="#main">{c["skip"]}</a>
{header(lang, name, site, dev)}
<main id="main">
{draft}{fill(include(body, lang), site)}
</main>
<footer class="foot">
  <p>{c["company"]} {html.escape(site["company"])} · KvK {site["kvk"]} · {c["vat"]} {site["vat"]} · {postcode_together(site["address"])}</p>
  <p class="foot-contact"><a href="mailto:{site["contact"]}">{site["contact"]}</a>{social_links(lang, named=True)}</p>
  <p class="foot-legal">{legal}</p>
</footer>
</body>
</html>
"""


ROOT_INDEX = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>mnemEcho</title>
<meta name="description" content="{description}">
{share}<link rel="alternate" hreflang="en" href="{base}/en/">
<link rel="alternate" hreflang="nl" href="{base}/nl/">
<link rel="alternate" hreflang="x-default" href="{base}/">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/site.css">
<script>
(function () {{
  var pick = null;
  try {{ pick = localStorage.getItem("lang"); }} catch (e) {{}}
  if (pick !== "en" && pick !== "nl") {{
    pick = /^nl\\b/i.test(navigator.language || "") ? "nl" : "en";
    try {{ localStorage.setItem("lang", pick); }} catch (e) {{}}
  }}
  location.replace("/" + pick + "/");
}})();
</script>
</head>
<body class="page-root">
<main id="main" class="chooser">
  <img class="logo-light" src="/assets/mnemecho-lockup.svg" alt="mnemEcho" width="220" height="45">
  <img class="logo-dark" src="/assets/mnemecho-lockup-dark.svg" alt="mnemEcho" width="220" height="45">
  <p><a href="/en/" hreflang="en">English</a> · <a href="/nl/" hreflang="nl" lang="nl">Nederlands</a></p>
  <p>{social}</p>
</main>
</body>
</html>
"""

NOT_FOUND = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Not found · mnemEcho</title><link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/site.css"><script src="/assets/site.js" defer></script></head>
<body class="page-404 bands{learn}">
{header}
<main id="main"><section class="page-head">
<h1>Not found</h1>
<p class="lead">This page does not exist. <a href="/en/">Home</a> · <a href="/nl/" lang="nl">Naar de startpagina</a></p>
<p>{social}</p>
</section></main></body></html>
"""

PADDLE_JS = "https://cdn.paddle.com/paddle/v2/paddle.js"
# Paddle.js, its overlay frame and its calls; in sandbox it loads its stylesheet from
# sandbox-cdn.paddle.com (78b walk). Pricing pages only: '!' drops the site wide policy.
PADDLE_CDNS = "https://cdn.paddle.com https://sandbox-cdn.paddle.com"
CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self'; img-src 'self' data:; "
       "font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'")
PRICING_CSP = (f"default-src 'self'; script-src 'self' 'unsafe-inline' {PADDLE_CDNS}; "
               f"style-src 'self' 'unsafe-inline' {PADDLE_CDNS}; img-src 'self' data: https://*.paddle.com; "
               "font-src 'self' https://*.paddle.com; connect-src 'self' https://*.paddle.com; "
               "frame-src https://*.paddle.com; frame-ancestors 'none'; base-uri 'self'")
# The API pages moved to api.mnemecho.com (phase 186). Cloudflare Pages kept serving
# stored copies of the old ones on mnemecho.com after the split, which a cache purge
# does not clear; these rules run before any stored file. They lead to the learner
# home, never to the API (2026-11-10, owner pick).
REDIRECTS = "".join(
    f"/{lang}/{old} /{lang}/ 301\n/{lang}/{old}/* /{lang}/ 301\n"
    for lang in ("en", "nl") for old in ("api", "docs", "status", "plans"))


def redirects(site: dict) -> str:
    """The old API paths, then (phase 223) the short links a post or bio uses:
    /ig and /en/ig to the English home, /nl/ig to the Dutch, each with ?s=ig, and
    /ig/<campaign> with &c=<campaign>. 302, so a code can be pointed elsewhere.
    /ig/try/<ids> is the app's test page (its phrases by id, also the campaign); it
    stands above /ig/*, since the first rule that fits is the one used. No /en or /nl
    form: Cloudflare Pages allows 100 rules with a *."""
    out = REDIRECTS
    for code in site["source_codes"]:
        out += f"/{code}/try/* {site['app_url']}try/:splat?s={code}&c=:splat 302\n"
        for prefix, lang in (("", "en"), ("/en", "en"), ("/nl", "nl")):
            out += (f"{prefix}/{code} /{lang}/?s={code} 302\n"
                    f"{prefix}/{code}/* /{lang}/?s={code}&c=:splat 302\n")
    # Cloudflare counts every rule after the first one with a * against its 100, and drops
    # what is over with no word (2026-12-26: /wa and /ev were gone). So the plain ones first.
    rules = out.splitlines()
    plain = [r for r in rules if "*" not in r]
    starred = [r for r in rules if "*" in r]
    if len(starred) > 100:
        raise SystemExit(f"_redirects: {len(starred)} rules with a *, Cloudflare Pages takes 100")
    return "\n".join(plain + starred) + "\n"

HEADERS = f"""/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=()
  Content-Security-Policy: {CSP}
/en/pricing/*
  ! Content-Security-Policy
  Content-Security-Policy: {PRICING_CSP}
/nl/pricing/*
  ! Content-Security-Policy
  Content-Security-Policy: {PRICING_CSP}
/assets/*
  Cache-Control: public, max-age=86400
"""


LEARNER_DESCRIPTION = "mnemEcho: say real Dutch sentences from memory, with feedback on every sound."
DEV_DESCRIPTION = "The mnemEcho Pronunciation API for Dutch: practice feedback on a recording of a sentence."


def stamp_assets(page: str) -> str:
    """Add ?v=<content hash> to /assets/*.css and *.js links. Cloudflare keeps those
    files for a day, so without the stamp a deploy shows new pages with old styles."""
    def one(m: re.Match) -> str:
        digest = hashlib.sha256((SRC / "assets" / m.group(1)).read_bytes()).hexdigest()[:10]
        return f'"/assets/{m.group(1)}?v={digest}"'
    return re.sub(r'"/assets/([\w.-]+\.(?:css|js))"', one, page)


def build_one(site: dict, src: Path, out: Path, pages: list[str], dev: bool) -> list[Path]:
    """One static site: its pages in both languages, root chooser, 404, sitemap."""
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(SRC / "assets", out / "assets")
    written = []
    urls = []
    for lang in LANGS:
        for name in pages:
            meta, body = read_page(src / lang / f"{name or 'index'}.html")
            target = out / lang / name / "index.html" if name else out / lang / "index.html"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(render(lang, name, meta, body, site, dev), encoding="utf-8")
            written.append(target)
            urls.append(site["base_url"] + url_of(lang, name))
    description = DEV_DESCRIPTION if dev else LEARNER_DESCRIPTION
    (out / "index.html").write_text(
        ROOT_INDEX.format(
            base=site["base_url"], description=description, social=social_links("en"),
            share="" if dev else share_tags("mnemEcho", description, "en", site["base_url"] + "/", site)), encoding="utf-8")
    (out / "404.html").write_text(
        NOT_FOUND.format(
            header=header("en", "404", site, dev), learn="" if dev else " learn", social=social_links("en")), encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {site['base_url']}/sitemap.xml\n")
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{u}</loc><lastmod>{site['updated']}</lastmod></url>\n" for u in urls)
        + "</urlset>\n")
    written += [out / "index.html", out / "404.html"]
    for page in written:
        page.write_text(stamp_assets(page.read_text(encoding="utf-8")), encoding="utf-8")
    return written


def build() -> list[Path]:
    site = json.loads((SRC / "site.json").read_text(encoding="utf-8"))
    learner = dict(site, learner_url=site["base_url"])
    written = build_one(learner, SRC / "pages", OUT, site["pages"], dev=False)
    (OUT / "_headers").write_text(HEADERS, encoding="utf-8")
    (OUT / "_redirects").write_text(redirects(site), encoding="utf-8")
    dev =dict(site, base_url=site["dev_base_url"], learner_url=site["base_url"])
    written += build_one(dev, SRC / "dev", OUT_DEV, site["dev_pages"], dev=True)
    for name in ("llms.txt", "openapi.json"):
        shutil.copy(ROOT / name, OUT_DEV / name)
    written.append(OUT_DEV / "llms.txt")
    return written


def check(paths: list[Path]) -> list[str]:
    """Problems that must never ship: a placeholder, an em or en dash, a TODO."""
    bad = []
    for p in list(paths) + [ROOT / "README.md", ROOT / "openapi.json", ROOT / "CHANGELOG.md"]:
        text = p.read_text(encoding="utf-8")
        for pattern, why in ((r"PENDING|TODO|\{\{", "placeholder"), ("[–—]", "dash")):
            for m in re.finditer(pattern, text):
                line = text.count("\n", 0, m.start()) + 1
                bad.append(f"{p.relative_to(ROOT)}:{line}: {why}")
    return bad


if __name__ == "__main__":
    pages = build()
    print(f"built {len(pages)} pages into {OUT.relative_to(ROOT)}/")
    if "--check" in sys.argv:
        problems = check(pages)
        for line in problems:
            print(line)
        sys.exit(1 if problems else 0)
