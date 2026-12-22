# hanisiraj.com

Hani Siraj's portfolio site, served by GitHub Pages at https://hanisiraj.com.

The files here are generated. Edit the sources in the workspace, then run:

    python3 build.py --publish

- Homepage source: `reference/portfolio-v2/site-mock-v10/`
- Steak King UK case study source: `reference/portfolio-v2/case-studies/steak-king-uk/`

The case study is password protected with StatiCrypt. Its images are public files.
The homepage is indexable (title, description, share card, robots.txt, sitemap.xml). Case studies carry a robots noindex meta while they are password protected. `share.png`, `robots.txt` and `sitemap.xml` live in this repo, not in the workspace sources.

## Analytics
Every page loads `analytics.js` (repo root, added to each page's head by `build.py`): Google Analytics 4
(property "hanisiraj.com", measurement ID G-MDDBT61GXT) and Microsoft Clarity (project zx22hcjow5), both on
hanisiraj@gmail.com. It tracks link clicks (CV, LinkedIn, email, case studies), the audit form (start, errors,
sent = `generate_lead`), video plays, emails opened full size, sections reached and scroll depth.

- Leave your own visits out: open https://hanisiraj.com/?notrack once per browser/phone (`?track` undoes it).
- Personal links: `https://hanisiraj.com/?ref=<name>` tags that visitor with the GA4 custom dimension
  "Ref code" and the Clarity custom tag `ref`. Channel links use normal `utm_source`/`utm_medium` tags.
