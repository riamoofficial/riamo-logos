# Riamo Logos

Site de logos à télécharger en SVG : https://riamologos.pages.dev

Site statique : chaque logo a sa propre page HTML (lisible par Google), plus
catégories, pages « À propos », « Confidentialité », « Sécurité du compte »,
`sitemap.xml` et `robots.txt`.

## Fichiers

- `site.json` : nom, adresse, liens (bot Telegram, application, GitHub) et réseaux sociaux
- `logos.json` : la liste des logos (une entrée = une page)
- `import_logos.py` : importe automatiquement les logos de la bibliothèque libre SVGL (https://svgl.app)
- `build.py` : fabrique le site dans le dossier `dist/`
- `style.css`, `favicon.svg`, `logo.svg`, `logo-wordmark-blanc.svg` : style et logo Riamo Logos
- `og-image.png`, `logo-512.png` : images de partage (facultatives)

## Fabriquer le site

```
python3 import_logos.py && python3 build.py
```

Aucun module à installer. Le résultat est dans le dossier `dist/`.
`import_logos.py` télécharge les logos (SVGL, Devicon, Worldvectorlogo) dans `imported/` ;
`build.py` crée une page par logo, les catégories, la recherche, le sitemap.
Sans logos importés ni dans `logos.json`, `build.py` s'arrête avec une erreur
(le site déjà en ligne reste alors inchangé).

## Cloudflare Pages (depuis GitHub)

- Framework preset : None
- Build command : `python3 import_logos.py && python3 build.py`
- Build output directory : `dist`

### Variables d'environnement (facultatives)

| Nom | Rôle | Défaut |
|---|---|---|
| `WORLDVECTORLOGO_API_KEY` | clé gratuite Worldvectorlogo ; sans elle cette source est ignorée | (vide) |
| `IMPORT_SOURCES` | sources utilisées | `svgl,devicon,worldvectorlogo` |
| `IMPORT_MAX_LOGOS` | nombre maximum de logos (Cloudflare limite à 20 000 fichiers) | `4000` |
| `IMPORT_MAX_SECONDS` | durée maximum de l'import | `780` |
| `WVL_MAX_CALLS` | appels maximum à l'API Worldvectorlogo (plan gratuit : 1 000 par mois) | `30` |

## Vos propres logos

Ajoutez-les dans `logos.json` (voir l'historique du dépôt pour le format) : ils s'ajoutent aux logos importés.
