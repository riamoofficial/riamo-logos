#!/usr/bin/env python3
"""Importe des logos depuis 3 sources gratuites et les enregistre dans imported/.

Sources (dans cet ordre de priorité si un logo existe dans plusieurs) :
  1. SVGL            https://api.svgl.app                      (sans clé)
  2. Devicon         github.com/devicons/devicon               (sans clé, logos et icônes tech)
  3. Worldvectorlogo https://worldvectorlogo.com/api/v1        (clé gratuite requise)

Utilisation (automatique sur Cloudflare Pages) :
    python3 import_logos.py && python3 build.py

Variables d'environnement (toutes facultatives) :
    WORLDVECTORLOGO_API_KEY   clé gratuite ; sans elle, cette source est ignorée
    IMPORT_SOURCES            défaut "svgl,devicon,worldvectorlogo"
    IMPORT_MAX_LOGOS          défaut 4000 (Cloudflare Pages limite à 20 000 fichiers)
    IMPORT_MAX_SECONDS        défaut 780 (le build Cloudflare s'arrête à 20 min)
    WVL_MAX_CALLS             défaut 30 (le plan gratuit offre 1 000 appels par mois)

Le script ne casse jamais la mise en ligne : une source en panne est ignorée.
Aucun module à installer (bibliothèque standard Python uniquement).
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "imported"
SVG_DIR = OUT / "svg"
DATA = OUT / "logos_imported.json"
UA = "RiamoLogosBuild/2.0 (+https://riamologos.pages.dev)"
MAX_BYTES = 400_000
START = time.time()

# ---------- Catégories (français) ----------
CAT_FR = {
    "software": "Logiciel", "ai": "Intelligence artificielle", "library": "Bibliothèque",
    "framework": "Framework", "social": "Réseaux sociaux", "browser": "Navigateur",
    "hosting": "Hébergement", "database": "Base de données", "design": "Design",
    "language": "Langage", "payment": "Paiement", "tools": "Outils", "devtools": "Outils développeur",
    "devtool": "Outils développeur", "cybersecurity": "Cybersécurité", "marketplace": "Marketplace",
    "cloud": "Cloud", "hardware": "Matériel", "crypto": "Cryptomonnaie", "music": "Musique",
    "video": "Vidéo", "education": "Éducation", "entertainment": "Divertissement",
    "ecommerce": "E-commerce", "e-commerce": "E-commerce", "game": "Jeux vidéo", "games": "Jeux vidéo",
    "gaming": "Jeux vidéo", "monitoring": "Supervision", "analytics": "Statistiques",
    "auth": "Authentification", "authentication": "Authentification", "cms": "CMS",
    "ide": "Éditeur de code", "editor": "Éditeur de code", "platform": "Plateforme",
    "community": "Communauté", "company": "Entreprise", "finance": "Finance", "bank": "Finance",
    "automotive": "Automobile", "car": "Automobile", "food": "Alimentation", "fashion": "Mode",
    "sport": "Sport", "sports": "Sport", "technology": "Technologie", "travel": "Voyage",
    "airline": "Voyage", "telecom": "Télécoms", "media": "Médias", "retail": "Commerce",
    "health": "Santé", "energy": "Énergie", "software development": "Outils développeur",
}
DEV_TAGS = {
    "programming language": "Langages de programmation", "language": "Langages de programmation",
    "framework": "Frameworks", "library": "Bibliothèques", "database": "Bases de données",
    "devops": "Cloud et DevOps", "cloud": "Cloud et DevOps", "ci/cd": "Cloud et DevOps",
    "ide": "Éditeurs de code", "editor": "Éditeurs de code", "testing": "Tests",
    "ui": "Design et interface", "design": "Design et interface", "os": "Systèmes d'exploitation",
    "operating system": "Systèmes d'exploitation", "cms": "CMS", "hosting": "Hébergement",
    "version control": "Outils développeur", "mobile": "Mobile", "game": "Jeux vidéo",
    "ai": "Intelligence artificielle", "machine learning": "Intelligence artificielle",
    "css": "Web", "html": "Web", "web": "Web", "css-framework": "Frameworks",
}


def slugify(text):
    table = str.maketrans("àâäéèêëîïôöùûüçñ ", "aaaeeeeiioouuucn-")
    out = str(text).lower().translate(table).replace("&", " et ").replace("+", " plus ")
    out = "".join(c if c.isalnum() else "-" for c in out)
    return re.sub(r"-+", "-", out).strip("-")


def log(msg):
    print(msg, flush=True)


def http_get(url, headers=None, retries=2, timeout=30, limit=60_000_000):
    last = None
    for i in range(retries):
        try:
            hdr = {"User-Agent": UA}
            hdr.update(headers or {})
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(limit)
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (401, 403, 404, 429):  # inutile de réessayer
                break
            time.sleep(1 + i)
        except Exception as exc:
            last = exc
            time.sleep(1 + i)
    raise last


def get_json(url, **kw):
    return json.loads(http_get(url, **kw).decode("utf-8"))


def clean_tags(tags):
    out = []
    for t in tags or []:
        if isinstance(t, str) and t.strip() and t.strip().lower() not in out:
            out.append(t.strip().lower())
    return out[:6]


def map_category(raw, table, default):
    """raw : texte, liste ou None -> catégorie française."""
    items = raw if isinstance(raw, list) else [raw]
    for r in items:
        if isinstance(r, str) and r.strip():
            hit = table.get(r.strip().lower())
            if hit:
                return hit
    return default


def clean_svg(raw):
    """SVG nettoyé, ou None s'il est dangereux, trop gros ou invalide."""
    if len(raw) > MAX_BYTES:
        return None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if "<svg" not in text.lower():
        return None
    if re.search(r"<script|<foreignObject|javascript:|\son\w+\s*=|<iframe|<embed|<object|<!ENTITY", text, re.I):
        return None
    return text


def colors_of(svg, limit=4):
    found, neutral = [], []
    for m in re.findall(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", svg):
        h = m.upper()
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        h = "#" + h
        bucket = neutral if h in ("#FFFFFF", "#000000") else found
        if h not in bucket:
            bucket.append(h)
    return (found + neutral)[:limit]


# ---------- Source 1 : SVGL ----------
def svgl_candidates(api, site_base):
    items = get_json(api)
    if not isinstance(items, list):
        raise ValueError("réponse SVGL inattendue")
    out = []
    for it in items:
        if not isinstance(it, dict) or not it.get("title"):
            continue
        route = it.get("route")
        if isinstance(route, dict):
            route = route.get("light") or next(iter(route.values()), None)
        if not isinstance(route, str):
            continue
        site = it.get("url") if isinstance(it.get("url"), str) else ""
        out.append({
            "source": "svgl",
            "name": str(it["title"]).strip(),
            "category": map_category(it.get("category"), CAT_FR, None) or _fallback_cat(it.get("category")),
            "url": urllib.parse.urljoin(site_base.rstrip("/") + "/", route),
            "website": site if site.startswith(("http://", "https://")) else "",
            "tags": clean_tags(it.get("category") if isinstance(it.get("category"), list) else []),
        })
    return out


def _fallback_cat(cat):
    if isinstance(cat, list) and cat:
        cat = cat[0]
    if isinstance(cat, str) and cat.strip():
        return cat.strip()[:1].upper() + cat.strip()[1:]
    return "Autres"


# ---------- Source 2 : Devicon ----------
def devicon_candidates(json_url, icons_base):
    data = get_json(json_url)
    if not isinstance(data, list):
        raise ValueError("réponse Devicon inattendue")
    out = []
    for it in data:
        if not isinstance(it, dict) or not it.get("name"):
            continue
        svgs = ((it.get("versions") or {}).get("svg")) or []
        if not svgs:
            continue
        version = next((v for v in ("original", "plain", "line") if v in svgs), svgs[0])
        name = it["name"]
        alt = it.get("altnames")
        display = alt[0] if isinstance(alt, list) and alt and isinstance(alt[0], str) else name
        tags = clean_tags(it.get("tags"))
        out.append({
            "source": "devicon",
            "name": display.strip() if display.strip() != display.strip().lower() else display.strip().capitalize(),
            "category": map_category(tags, DEV_TAGS, "Technologie"),
            "url": f"{icons_base.rstrip('/')}/{name}/{name}-{version}.svg",
            "website": "",
            "tags": tags,
            "color": it.get("color") if isinstance(it.get("color"), str) else "",
        })
    return out


# ---------- Source 3 : Worldvectorlogo ----------
def wvl_candidates(base, key, max_calls):
    if not key:
        log("[worldvectorlogo] ignorée : aucune clé (variable WORLDVECTORLOGO_API_KEY absente).")
        return []
    out, seen = [], set()
    for page in range(1, max_calls + 1):
        qs = urllib.parse.urlencode({"page": page, "per_page": 100, "limit": 100, "api_key": key})
        try:
            data = get_json(f"{base.rstrip('/')}/logos?{qs}", retries=1)
        except Exception as exc:
            log(f"[worldvectorlogo] arrêt page {page} : {exc}")
            break
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            items = next((data[k] for k in ("logos", "data", "results", "items") if isinstance(data.get(k), list)), [])
        else:
            items = []
        new = 0
        for it in items:
            if not isinstance(it, dict):
                continue
            slug, url = it.get("slug"), it.get("svg_url")
            if not slug or not isinstance(url, str) or slug in seen:
                continue
            seen.add(slug)
            new += 1
            name = re.sub(r"\s+logo$", "", str(it.get("name") or slug).strip(), flags=re.I) or slug
            tags = clean_tags(it.get("tags"))
            out.append({
                "source": "worldvectorlogo",
                "name": name,
                "category": map_category(tags, CAT_FR, "Marques"),
                "url": url,
                "website": "",
                "tags": tags,
            })
        if not new:
            break
    return out


# ---------- Téléchargement ----------
def main():
    ap = argparse.ArgumentParser()
    env = os.environ.get
    ap.add_argument("--sources", default=env("IMPORT_SOURCES", "svgl,devicon,worldvectorlogo"))
    ap.add_argument("--max-logos", type=int, default=int(env("IMPORT_MAX_LOGOS", "4000")))
    ap.add_argument("--max-seconds", type=int, default=int(env("IMPORT_MAX_SECONDS", "780")))
    ap.add_argument("--svgl-api", default="https://api.svgl.app")
    ap.add_argument("--svgl-site", default="https://svgl.app")
    ap.add_argument("--devicon-json", default="https://raw.githubusercontent.com/devicons/devicon/master/devicon.json")
    ap.add_argument("--devicon-icons", default="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons")
    ap.add_argument("--wvl-api", default="https://worldvectorlogo.com/api/v1")
    ap.add_argument("--wvl-max-calls", type=int, default=int(env("WVL_MAX_CALLS", "30")))
    args = ap.parse_args()
    deadline = START + args.max_seconds

    wanted = [s.strip() for s in args.sources.split(",") if s.strip()]
    candidates = []
    adapters = {
        "svgl": lambda: svgl_candidates(args.svgl_api, args.svgl_site),
        "devicon": lambda: devicon_candidates(args.devicon_json, args.devicon_icons),
        "worldvectorlogo": lambda: wvl_candidates(args.wvl_api, env("WORLDVECTORLOGO_API_KEY", ""), args.wvl_max_calls),
    }
    for src in wanted:
        if src not in adapters:
            log(f"[import] source inconnue ignorée : {src}")
            continue
        try:
            got = adapters[src]()
            log(f"[{src}] {len(got)} logos trouvés.")
            candidates += got
        except Exception as exc:
            log(f"[{src}] source ignorée ({exc}).")

    # Doublons : même nom dans 2 sources -> on garde la 1re ; dans la même source -> suffixe -2, -3…
    jobs, owner = [], {}
    for c in candidates:
        base = slugify(c["name"]) or "logo"
        slug, n = base, 2
        while slug in owner:
            if owner[slug] != c["source"]:
                slug = None
                break
            slug = f"{base}-{n}"
            n += 1
        if slug is None:
            continue
        owner[slug] = c["source"]
        c["slug"] = slug
        jobs.append(c)
        if len(jobs) >= args.max_logos:
            break

    SVG_DIR.mkdir(parents=True, exist_ok=True)

    def fetch(c):
        if time.time() > deadline:
            return None
        try:
            svg = clean_svg(http_get(c["url"], retries=2))
        except Exception:
            return None
        if not svg:
            return None
        (SVG_DIR / f"{c['slug']}.svg").write_text(svg, encoding="utf-8")
        cols = colors_of(svg)
        if c.get("color", "").startswith("#") and c["color"].upper() not in cols:
            cols = [c["color"].upper()] + cols[:3]
        return {
            "name": c["name"], "slug": c["slug"], "category": c["category"],
            "file": f"{c['slug']}.svg", "website": c.get("website", ""),
            "colors": cols, "tags": c.get("tags", []), "source": c["source"],
        }

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = [r for r in pool.map(fetch, jobs) if r]

    if not results:
        log("[import] aucun logo valide récupéré. L'import précédent (s'il existe) est conservé.")
        return 0
    results.sort(key=lambda r: r["name"].casefold())
    DATA.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    by = {}
    for r in results:
        by[r["source"]] = by.get(r["source"], 0) + 1
    log(f"[import] {len(results)} logos enregistrés sur {len(jobs)} tentés " + str(by)
        + f" en {time.time() - START:.0f} s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
