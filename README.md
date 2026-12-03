# Riamo Logos

Site de logos à télécharger en SVG : https://riamologos.pages.dev

Site statique : chaque logo a sa propre page HTML (lisible par Google), plus
catégories, pages « À propos », « Confidentialité », « Sécurité du compte »,
`sitemap.xml` et `robots.txt`.

## Fichiers

- `site.json` : nom, adresse, liens (bot Telegram, application, GitHub) et réseaux sociaux
- `logos.json` : la liste des logos (une entrée = une page)
- `build.py` : fabrique le site dans le dossier `dist/`
- `style.css`, `favicon.svg`, `logo.svg`, `logo-wordmark-blanc.svg` : style et logo Riamo Logos
- `og-image.png`, `logo-512.png` : images de partage (facultatives)

## Fabriquer le site

```
python3 build.py
```

Aucun module à installer. Le résultat est dans le dossier `dist/`.

## Cloudflare Pages (depuis GitHub)

- Framework preset : None
- Build command : `python3 build.py`
- Build output directory : `dist`
