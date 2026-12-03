#!/usr/bin/env python3
"""Génère le site statique Riamo Logos dans le dossier dist/.

Utilisation :
    python3 import_logos.py    (télécharge les logos dans imported/)
    python3 build.py           (fabrique le site dans dist/)

Chaque logo reçoit sa propre page HTML (lisible par Google sans JavaScript).
Catégories paginées, page « Tous les logos » avec recherche, sitemap.xml,
robots.txt. Aucun module à installer.
"""
import json
import math
import shutil
import sys
from collections import Counter
from html import escape
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
PAGE_SIZE = 120          # logos par page de catégorie

site = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
DOMAIN = site["domain"].rstrip("/")
NAME = site["name"]
SOCIAL = site.get("social", {})

SOURCES = {
    "svgl": ("SVGL", "https://svgl.app"),
    "devicon": ("Devicon", "https://devicon.dev"),
    "worldvectorlogo": ("Worldvectorlogo", "https://worldvectorlogo.com"),
}


def slugify(text):
    table = str.maketrans("àâäéèêëîïôöùûüçñ ", "aaaeeeeiioouuucn-")
    out = str(text).lower().translate(table)
    return "".join(c for c in out if c.isalnum() or c == "-").strip("-")


# ---------- Logos : les vôtres (logos.json) + importés (imported/) ----------
own = json.loads((ROOT / "logos.json").read_text(encoding="utf-8"))
IMPORTED_JSON = ROOT / "imported" / "logos_imported.json"
imported = json.loads(IMPORTED_JSON.read_text(encoding="utf-8")) if IMPORTED_JSON.exists() else []

for it in imported:
    it["imported"] = True
    cat = it["category"].lower()
    cols = ", ".join(it.get("colors") or [])
    tags = ", ".join(it.get("tags") or [])
    it["description"] = (
        f"Téléchargez le logo {it['name']} en SVG gratuitement. Ce logo de la catégorie {cat} "
        "est un fichier vectoriel : il garde sa netteté à toutes les tailles, de la petite icône au grand format."
    )
    extra = []
    if tags:
        extra.append(f"Mots-clés : {tags}.")
    if cols:
        extra.append(f"Couleurs principales du fichier : {cols}.")
    it["story"] = " ".join(extra + [
        "La marque et son logo appartiennent à leur propriétaire. Le fichier est présenté ici à titre "
        "d'information : consultez la charte graphique officielle de la marque avant tout usage."
    ])

logos = own + imported
if not logos:
    sys.exit("ERREUR : aucun logo. Lancez d'abord  python3 import_logos.py  (ou remplissez logos.json).\n"
             "Le site actuellement en ligne reste inchangé.")

categories = sorted({l["category"] for l in logos}, key=str.casefold)
cat_count = Counter(l["category"] for l in logos)
top_categories = [c for c, _ in cat_count.most_common(6)]
by_cat = {c: sorted([l for l in logos if l["category"] == c], key=lambda x: x["name"].casefold()) for c in categories}
used_sources = sorted({l["source"] for l in imported if l.get("source") in SOURCES})

CREDIT = "Les logos de marques appartiennent à leurs propriétaires. Ne publiez que des logos dont vous avez les droits."
if used_sources:
    CREDIT += " Fichiers fournis par " + ", ".join(SOURCES[s][0] for s in used_sources) + "."

_vb = (ROOT / "logo-wordmark-blanc.svg").read_text(encoding="utf-8")
BRAND_W = round(float(__import__("re").search(r'viewBox="0 0 ([\d.]+) 64"', _vb).group(1)) * 38 / 64)
HAS_OG = (ROOT / "og-image.png").exists()
HAS_LOGO_PNG = (ROOT / "logo-512.png").exists()
OG_META = (
    f'<meta property="og:image" content="{DOMAIN}/og-image.png">\n'
    '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
    '<meta name="twitter:card" content="summary_large_image">'
    if HAS_OG else '<meta name="twitter:card" content="summary">'
)


# ---------- Logos dessinés (logos.json avec "shape") ----------
def shape_svg(shape, fill):
    if shape == "circle":
        return f'<circle cx="100" cy="100" r="80" fill="{fill}"/>'
    if shape == "square":
        return f'<rect x="30" y="30" width="140" height="140" rx="28" fill="{fill}"/>'
    if shape == "triangle":
        return f'<polygon points="100,22 178,172 22,172" fill="{fill}"/>'
    if shape == "diamond":
        return f'<polygon points="100,18 182,100 100,182 18,100" fill="{fill}"/>'
    if shape == "hexagon":
        return f'<polygon points="100,20 170,60 170,140 100,180 30,140 30,60" fill="{fill}"/>'
    if shape == "star":
        pts = []
        for i in range(10):
            r = 84 if i % 2 == 0 else 36
            a = -math.pi / 2 + i * math.pi / 5
            pts.append(f"{100 + r * math.cos(a):.1f},{102 + r * math.sin(a):.1f}")
        return f'<polygon points="{" ".join(pts)}" fill="{fill}"/>'
    raise ValueError(f"Forme inconnue : {shape}")


def logo_svg(logo):
    c1, c2 = logo["colors"]
    dy = 140 if logo["shape"] == "triangle" else 124
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" '
        f'role="img" aria-label="Logo {escape(logo["name"])}">'
        f'{shape_svg(logo["shape"], c1)}'
        f'<text x="100" y="{dy}" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" '
        f'font-size="72" font-weight="700" fill="{c2}">{escape(logo["letter"])}</text></svg>'
    )


# ---------- Gabarit commun ----------
def layout(title, desc, path, body, extra_head=""):
    url = f"{DOMAIN}{path}"
    cat_links = "".join(
        f'<a href="/categorie/{slugify(c)}">{escape(c)}</a>' for c in top_categories
    ) + ('<a href="/categories">Toutes les catégories</a>' if len(categories) > len(top_categories) else "") \
        + '<a href="/tous-les-logos">Tous les logos</a>'
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(desc)}">
<link rel="canonical" href="{url}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<meta property="og:type" content="website">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(desc)}">
<meta property="og:url" content="{url}">
{OG_META}
<link rel="stylesheet" href="/style.css">
{extra_head}
</head>
<body>
<header class="top">
  <a class="brand" href="/"><img src="/logo-wordmark-blanc.svg" alt="{escape(NAME)}" width="{BRAND_W}" height="38"></a>
  <nav>{cat_links}<a href="/a-propos">À propos</a></nav>
</header>
<main>
{body}
</main>
<footer>
  {social_block()}
  <p>{escape(NAME)} · <a href="/">Accueil</a> · <a href="/a-propos">À propos de nous</a> · <a href="/confidentialite">Confidentialité</a> · <a href="/securite-du-compte">Sécurité du compte</a>{footer_links()}</p>
  <p class="small">{escape(CREDIT)}</p>
</footer>
</body>
</html>
"""


def social_block(title="Suivez Riamo Logos"):
    if not SOCIAL:
        return ""
    links = " ".join(
        f'<a class="soc" href="{escape(u)}" rel="me noopener" target="_blank">{escape(n)}</a>'
        for n, u in SOCIAL.items()
    )
    return f'<div class="social"><strong>{escape(title)} :</strong> {links}</div>'


def footer_links():
    out = ""
    if site.get("bot_url"):
        out += f' · <a href="{escape(site["bot_url"])}" rel="noopener">Bot Telegram</a>'
    if site.get("app_url"):
        out += f' · <a href="{escape(site["app_url"])}" rel="noopener">Application</a>'
    if site.get("github_url"):
        out += f' · <a href="{escape(site["github_url"])}" rel="noopener">GitHub</a>'
    return out


def card(logo):
    return (
        f'<a class="card item" href="/logo/{logo["slug"]}">'
        f'<img src="/logos/{logo["slug"]}.svg" alt="Logo {escape(logo["name"])}" width="120" height="120" loading="lazy">'
        f'<span>{escape(logo["name"])}</span></a>'
    )


def breadcrumb_ld(items):
    elems = []
    for i, (label, path) in enumerate(items, 1):
        elems.append(
            f'{{"@type":"ListItem","position":{i},"name":{json.dumps(label, ensure_ascii=False)},'
            f'"item":"{DOMAIN}{path}"}}'
        )
    return (
        '<script type="application/ld+json">'
        '{"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":['
        + ",".join(elems) + "]}</script>"
    )


def write(path, content):
    name = path.lstrip("/")
    if name and "." not in name.split("/")[-1]:
        name += ".html"
    target = DIST / (name or "index.html")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


FILTER_JS = """<script>
/* Recherche facultative : tous les liens existent déjà dans le HTML. */
var q=document.getElementById('q');
function filt(){var v=q.value.toLowerCase();
document.querySelectorAll('.item').forEach(function(c){c.style.display=c.textContent.toLowerCase().indexOf(v)>-1?'':'none';});
document.querySelectorAll('.az-block').forEach(function(b){var any=b.querySelector('.item:not([style*="none"])');b.style.display=any?'':'none';});}
q.addEventListener('input',filt);
var p=new URLSearchParams(location.search).get('q');if(p){q.value=p;filt();}
</script>"""


# ---------- Construction ----------
def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    for fname in ("style.css", "favicon.svg", "logo.svg", "logo-512.png", "logo-wordmark-blanc.svg", "og-image.png"):
        if (ROOT / fname).exists():
            shutil.copy(ROOT / fname, DIST / fname)

    urls = ["/", "/a-propos", "/confidentialite", "/securite-du-compte", "/categories", "/tous-les-logos"]

    # Fichiers SVG des logos
    (DIST / "logos").mkdir()
    for l in logos:
        if l.get("imported"):
            shutil.copy(ROOT / "imported" / "svg" / l["file"], DIST / "logos" / f"{l['slug']}.svg")
        else:
            write(f"/logos/{l['slug']}.svg", logo_svg(l))

    # Accueil
    cat_blocks = ""
    for c in top_categories:
        items = by_cat[c]
        more = f'<p><a href="/categorie/{slugify(c)}">Voir les {len(items)} logos {escape(c.lower())} →</a></p>' if len(items) > 8 else ""
        cat_blocks += (
            f'<section><h2><a href="/categorie/{slugify(c)}">{escape(c)}</a></h2>'
            f'<div class="grid">{"".join(card(l) for l in items[:8])}</div>{more}</section>'
        )
    cta = ""
    if site.get("bot_url"):
        cta += f'<a class="btn" href="{escape(site["bot_url"])}" rel="noopener">Ouvrir le bot Telegram</a> '
    if site.get("app_url"):
        cta += f'<a class="btn alt" href="{escape(site["app_url"])}" rel="noopener">Voir l\'application</a>'
    home = f"""
<section class="hero">
  <h1>{escape(NAME)} : {len(logos)} logos à télécharger en SVG</h1>
  <p>{escape(site["description"])}</p>
  <form class="search" action="/tous-les-logos" method="get">
    <input name="q" type="search" placeholder="Chercher un logo…" aria-label="Chercher un logo">
    <button class="btn" type="submit">Chercher</button>
  </form>
  <p><a href="/categories">Parcourir les {len(categories)} catégories</a> · <a href="/tous-les-logos">Voir tous les logos</a></p>
  <p>{cta}</p>
  {social_block("Retrouvez-nous")}
</section>
{cat_blocks}
"""
    org = ("<script type=\"application/ld+json\">" + json.dumps({
        "@context": "https://schema.org", "@type": "Organization", "name": NAME, "url": DOMAIN + "/",
        "logo": DOMAIN + ("/logo-512.png" if HAS_LOGO_PNG else "/logo.svg"), "sameAs": list(SOCIAL.values())},
        ensure_ascii=False) + "</script>")
    write("/index.html", layout(f"{NAME} : {len(logos)} logos à télécharger en SVG", site["description"], "/", home, org))

    # Toutes les catégories
    cat_list = "".join(
        f'<li><a href="/categorie/{slugify(c)}">{escape(c)}</a> ({cat_count[c]})</li>' for c in categories
    )
    write("/categories", layout(f"Toutes les catégories de logos | {NAME}",
                                f"Parcourez les {len(categories)} catégories de logos à télécharger en SVG sur {NAME}.",
                                "/categories",
                                f'<nav class="crumbs"><a href="/">Accueil</a> › Catégories</nav>'
                                f'<h1>Toutes les catégories ({len(categories)})</h1><ul class="cats">{cat_list}</ul>'))

    # Pages de catégories (paginées)
    for c in categories:
        items = by_cat[c]
        slug = slugify(c)
        pages = max(1, math.ceil(len(items) / PAGE_SIZE))
        sample = ", ".join(l["name"] for l in items[:5])
        for p in range(1, pages + 1):
            path = f"/categorie/{slug}" if p == 1 else f"/categorie/{slug}/page-{p}"
            if p > 1:
                urls.append(path)
            else:
                urls.append(path)
            chunk = items[(p - 1) * PAGE_SIZE: p * PAGE_SIZE]
            prev_path = None if p == 1 else (f"/categorie/{slug}" if p == 2 else f"/categorie/{slug}/page-{p - 1}")
            next_path = None if p == pages else f"/categorie/{slug}/page-{p + 1}"
            pager = ""
            if pages > 1:
                pager = '<div class="pager">' + (f'<a href="{prev_path}">← Précédent</a>' if prev_path else "<span></span>") \
                    + f"<span>Page {p} / {pages}</span>" + (f'<a href="{next_path}">Suivant →</a>' if next_path else "<span></span>") + "</div>"
            body = (
                f'<nav class="crumbs"><a href="/">Accueil</a> › {escape(c)}</nav>'
                f"<h1>Logos {escape(c.lower())}{'' if p == 1 else f' (page {p})'}</h1>"
                f"<p>{len(items)} logos dans la catégorie {escape(c.lower())}, à télécharger en SVG. Parmi eux : {escape(sample)}.</p>"
                f'{pager}<div class="grid">{"".join(card(l) for l in chunk)}</div>{pager}'
            )
            title = f"Logos {c.lower()} à télécharger" + ("" if p == 1 else f" - page {p}") + f" | {NAME}"
            write(path, layout(title, f"Téléchargez {len(items)} logos de la catégorie {c.lower()} en SVG sur {NAME} : {sample}…"[:300],
                               path, body, breadcrumb_ld([("Accueil", "/"), (c, f"/categorie/{slug}")])))

    # Pages logo
    for l in logos:
        path = f"/logo/{l['slug']}"
        urls.append(path)
        same = by_cat[l["category"]]
        idx = next(i for i, x in enumerate(same) if x["slug"] == l["slug"])
        related = [same[(idx + k) % len(same)] for k in range(1, min(6, len(same) - 1) + 1)]
        if len(related) < 3:
            related += [x for x in logos if x["category"] != l["category"] and x["slug"] != l["slug"]][: 3 - len(related)]
        cols = ", ".join(l.get("colors") or []) or "—"
        rows = f'<tr><th>Couleurs</th><td>{escape(cols)}</td></tr>'
        if l.get("tags"):
            rows += f'<tr><th>Mots-clés</th><td>{escape(", ".join(l["tags"]))}</td></tr>'
        if l.get("website"):
            host = urlparse(l["website"]).netloc.replace("www.", "")
            rows += f'<tr><th>Site officiel</th><td><a href="{escape(l["website"])}" rel="nofollow noopener" target="_blank">{escape(host)}</a></td></tr>'
        if l.get("source") in SOURCES:
            sname, surl = SOURCES[l["source"]]
            rows += f'<tr><th>Source du fichier</th><td><a href="{surl}" rel="nofollow noopener" target="_blank">{sname}</a></td></tr>'
        cat_slug = slugify(l["category"])
        body = f"""
<nav class="crumbs"><a href="/">Accueil</a> › <a href="/categorie/{cat_slug}">{escape(l["category"])}</a> › {escape(l["name"])}</nav>
<h1>Logo {escape(l["name"])} : télécharger en SVG</h1>
<div class="logo-box"><img src="/logos/{l["slug"]}.svg" alt="Logo {escape(l["name"])}" width="240" height="240"></div>
<p><a class="btn" href="/logos/{l["slug"]}.svg" download="{l["slug"]}.svg">Télécharger le SVG</a></p>
<h2>À propos du logo {escape(l["name"])}</h2>
<p>{escape(l["description"])}</p>
<p>{escape(l["story"])}</p>
<h2>Informations</h2>
<table>
<tr><th>Marque</th><td>{escape(l["name"])}</td></tr>
<tr><th>Catégorie</th><td><a href="/categorie/{cat_slug}">{escape(l["category"])}</a></td></tr>
{rows}
<tr><th>Format</th><td>SVG (vectoriel, sans perte de qualité)</td></tr>
</table>
<h2>Logos similaires</h2>
<div class="grid">{"".join(card(x) for x in related)}</div>
"""
        meta = f"Téléchargez le logo {l['name']} ({l['category'].lower()}) en SVG gratuitement : fichier vectoriel net à toutes les tailles."
        write(path, layout(f"Logo {l['name']} : télécharger en SVG | {NAME}", meta, path, body,
                           breadcrumb_ld([("Accueil", "/"), (l["category"], f"/categorie/{cat_slug}"), (l["name"], path)])))

    # Tous les logos (liste compacte si beaucoup de logos) + recherche
    all_sorted = sorted(logos, key=lambda x: x["name"].casefold())
    if len(all_sorted) > 300:
        blocks, cur, letter = [], [], None
        for l in all_sorted:
            first = slugify(l["name"])[:1].upper() or "#"
            first = first if first.isalpha() else "#"
            if first != letter:
                if cur:
                    blocks.append((letter, cur))
                letter, cur = first, []
            cur.append(l)
        blocks.append((letter, cur))
        listing = "".join(
            f'<section class="az-block"><h2>{lt}</h2><ul class="az">'
            + "".join(f'<li class="item"><a href="/logo/{x["slug"]}">{escape(x["name"])}</a></li>' for x in grp)
            + "</ul></section>" for lt, grp in blocks)
    else:
        listing = f'<div class="grid">{"".join(card(l) for l in all_sorted)}</div>'
    all_body = f"""<nav class="crumbs"><a href="/">Accueil</a> › Tous les logos</nav>
<h1>Tous les logos ({len(logos)})</h1>
<input id="q" type="search" placeholder="Chercher un logo…" aria-label="Chercher un logo">
<div style="margin-top:12px">{listing}</div>
{FILTER_JS}"""
    write("/tous-les-logos", layout(f"Tous les logos à télécharger en SVG | {NAME}",
                                    f"La liste complète des {len(logos)} logos à télécharger en SVG sur {NAME}, avec recherche.",
                                    "/tous-les-logos", all_body))

    # À propos
    src_txt = ""
    if used_sources:
        src_txt = "<h2>Sources des fichiers</h2><p>Les fichiers de logos proviennent de bibliothèques ouvertes : " + ", ".join(
            f'<a href="{SOURCES[s][1]}" rel="nofollow noopener" target="_blank">{SOURCES[s][0]}</a>' for s in used_sources) + ".</p>"
    about = f"""
<nav class="crumbs"><a href="/">Accueil</a> › À propos de nous</nav>
<h1>À propos de nous</h1>
<p>{escape(NAME)} est un site de logos à télécharger au format SVG. Chaque logo a sa propre page, avec une description, ses couleurs, sa catégorie et des logos similaires, pour trouver vite le bon fichier.</p>
<h2>Notre mission</h2>
<p>Rendre les logos faciles à trouver et à télécharger, dans un format vectoriel (SVG) qui garde sa qualité à toutes les tailles.</p>
<h2>Ce que nous proposons</h2>
<ul>
<li>Un site web avec des logos classés par catégorie et une recherche.</li>
<li>Une application et un bot Telegram pour retrouver les logos plus vite.</li>
<li>Des chaînes et comptes sur les réseaux sociaux pour suivre les nouveautés.</li>
</ul>
{src_txt}
{social_block("Contact et réseaux")}
<h2>Droits et retrait</h2>
<p>Les marques et logos cités appartiennent à leurs propriétaires respectifs. Si vous êtes titulaire des droits d'un logo et souhaitez son retrait ou une correction, contactez-nous via l'un de nos comptes ci-dessus : nous traitons chaque demande rapidement.</p>
<p>Voir aussi : <a href="/confidentialite">Politique de confidentialité</a> · <a href="/securite-du-compte">Sécurité du compte</a>.</p>
"""
    write("/a-propos", layout(f"À propos de nous | {NAME}", f"Qui sommes-nous : {NAME}, logos à télécharger en SVG, avec application et bot Telegram.", "/a-propos", about))

    privacy = f"""
<nav class="crumbs"><a href="/">Accueil</a> › Politique de confidentialité</nav>
<h1>Politique de confidentialité</h1>
<p class="small">Dernière mise à jour : 2 décembre 2026</p>
<p>Cette page explique quelles informations {escape(NAME)} peut traiter, pourquoi, et comment exercer vos droits.</p>
<h2>1. Données que nous collectons</h2>
<p>Le site ne demande ni inscription, ni formulaire, ni mot de passe. Nous ne collectons donc pas directement de données personnelles (nom, e-mail, téléphone) lorsque vous consultez ou téléchargez un logo. La recherche de logos s'effectue dans votre navigateur.</p>
<h2>2. Données techniques</h2>
<p>Notre hébergeur, Cloudflare, enregistre des journaux techniques (adresse IP, type de navigateur, pages demandées, date et heure). Ils servent uniquement au fonctionnement, à la sécurité et à la protection contre les abus du site.</p>
<h2>3. Cookies et suivi</h2>
<p>Le site n'utilise ni cookie publicitaire ni outil de suivi. Si cela change, cette page sera mise à jour et votre accord sera demandé quand la loi l'exige.</p>
<h2>4. Bot Telegram et application</h2>
<p>Si vous utilisez notre bot Telegram, Telegram traite vos données selon sa propre politique de confidentialité. Nous recevons uniquement les informations nécessaires au service, comme les messages que vous nous envoyez et votre identifiant Telegram. Nous ne vendons ni ne partageons ces données à des fins publicitaires.</p>
<h2>5. Services et liens externes</h2>
<p>Le site contient des liens vers YouTube, Instagram, Facebook, Snapchat, TikTok, Telegram, GitHub et vers les sites officiels des marques. Ces services ont leurs propres règles de confidentialité, sur lesquelles nous n'avons pas de contrôle.</p>
<h2>6. Vos droits</h2>
<p>Vous pouvez demander l'accès, la rectification, l'effacement de vos données ou vous opposer à leur traitement. Contactez-nous via nos réseaux ci-dessous. Vous pouvez aussi saisir l'autorité de protection des données de votre pays (en France, la CNIL).</p>
{social_block("Nous contacter")}
<h2>7. Modifications</h2>
<p>Nous pouvons modifier cette politique. La date de mise à jour en haut de page indique la dernière version.</p>
"""
    write("/confidentialite", layout(f"Politique de confidentialité | {NAME}", f"Politique de confidentialité de {NAME} : données traitées, cookies, vos droits.", "/confidentialite", privacy))

    security = f"""
<nav class="crumbs"><a href="/">Accueil</a> › Sécurité du compte</nav>
<h1>Sécurité du compte</h1>
<p class="small">Dernière mise à jour : 2 décembre 2026</p>
<p>La sécurité de vos comptes est importante. Voici ce que nous faisons et ce que vous pouvez faire pour rester protégé.</p>
<h2>Notre engagement</h2>
<ul>
<li>{escape(NAME)} ne vous demandera <strong>jamais</strong> votre mot de passe, un code de vérification ou vos coordonnées bancaires, ni par message ni par e-mail.</li>
<li>Le site n'a pas de compte utilisateur : il n'y a rien à pirater de ce côté.</li>
<li>Le site est servi en HTTPS (connexion chiffrée) via Cloudflare.</li>
</ul>
<h2>Nos comptes officiels</h2>
<p>Nos seuls comptes officiels sont ceux listés ci-dessous. Tout autre compte qui se fait passer pour {escape(NAME)} est une imitation.</p>
{social_block("Comptes officiels")}
<h2>Protéger vos comptes</h2>
<ul>
<li>Utilisez un mot de passe unique et long pour chaque service.</li>
<li>Activez la vérification en deux étapes (sur Telegram, Instagram, Facebook, TikTok, Snapchat, YouTube).</li>
<li>Ne cliquez pas sur un lien reçu d'un inconnu, même s'il promet des logos gratuits ou un cadeau.</li>
<li>Vérifiez l'adresse du site avant de saisir quoi que ce soit : l'adresse officielle est {escape(DOMAIN)}.</li>
<li>Téléchargez uniquement depuis des sources de confiance : un fichier piégé peut se cacher dans un faux logo.</li>
</ul>
<h2>Si votre compte est piraté</h2>
<ol>
<li>Changez immédiatement le mot de passe depuis un appareil sûr.</li>
<li>Déconnectez toutes les sessions actives dans les réglages du service.</li>
<li>Activez la vérification en deux étapes.</li>
<li>Prévenez vos contacts si des messages suspects ont été envoyés en votre nom.</li>
</ol>
<h2>Signaler un problème</h2>
<p>Vous avez repéré un faux compte, une faille ou un comportement suspect ? Écrivez-nous via l'un de nos comptes officiels ci-dessus, en décrivant le problème. Voir aussi notre <a href="/confidentialite">politique de confidentialité</a>.</p>
"""
    write("/securite-du-compte", layout(f"Sécurité du compte | {NAME}", "Sécurité du compte : nos engagements, comptes officiels et conseils pour protéger vos comptes.", "/securite-du-compte", security))

    write("/404", layout(f"Page introuvable | {NAME}", "Cette page n'existe pas.", "/404",
                         '<h1>Page introuvable</h1><p><a href="/">Retour à l\'accueil</a> · <a href="/tous-les-logos">Chercher un logo</a></p>'))

    # sitemap + robots
    entries = "".join(f"<url><loc>{DOMAIN}{u}</loc><lastmod>{site['lastmod']}</lastmod></url>" for u in urls)
    write("/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + entries + "</urlset>")
    write("/robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}/sitemap.xml\n")

    print(f"OK : {len(urls)} pages, {len(logos)} logos, {len(categories)} catégories dans {DIST}")


if __name__ == "__main__":
    main()
