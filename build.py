#!/usr/bin/env python3
"""Rebuild hanisiraj.com from the workspace sources.

    python3 build.py            # rebuild the site in this folder
    python3 build.py --publish  # rebuild, commit and push (GitHub Pages redeploys)

Sources (relative to the workspace root, the folder above this repo):
  reference/portfolio-v2/site-mock-v10/              homepage + emails.html (v10.src.html, emails.src.html, build.py, img/)
  reference/cv/Hani_Siraj_CV_2026.pdf                the CV the homepage links to
  reference/portfolio-v2/case-studies/lifecykel/     case study (index.html + assets it references)
  reference/portfolio-v2/case-studies/steak-king-uk/ case study (index.html + assets it references)
  reference/portfolio-v2/case-studies/bendon/        case study (index.html + assets it references)
  reference/portfolio-v2/case-studies/seelbachs/     case study (index.html + assets it references)
  reference/portfolio-v2/case-studies/steak-king-hk/  case study (index.html + assets it references)
  reference/portfolio-v2/case-studies/nooma/          case study (index.html + assets it references)
  reference/portfolio-v2/case-studies/pistachio-papi/ case study (index.html + assets it references)

Each case study is encrypted with StatiCrypt. The passphrase is read from
keys/hanisiraj-com-case-study-password.txt (gitignored). The unencrypted pages
are only ever written to a temporary folder, never into this repo.
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SITE = Path(__file__).resolve().parent
WORKSPACE = SITE.parent
PORTFOLIO = WORKSPACE / "reference" / "portfolio-v2"
HOME_SRC = PORTFOLIO / "site-mock-v10"
CASES_SRC = PORTFOLIO / "case-studies"
# slug: (asset folder prefixes the page may reference, gate title, strings that must not survive encryption)
CASES = {
    "lifecykel": (("assets/", "art/web/"), "Lifecykel case study",
                  ("Lifecykel subscription playbook", "art/web/cover", "Zaymo")),
    "steak-king-uk": (("assets-v3/webp/", "art/web/"), "Steak King UK case study",
                      ("Steak King UK launch playbook", "assets-v3/webp")),
    "bendon": (("assets/", "art/web/"), "Bendon case study",
               ("The store data playbook", "assets/nz-flow", "NZ$327,042")),
    "seelbachs": (("assets/", "art/web/"), "Seelbach's case study",
                  ("The live stock playbook", "assets/block-", "US$59,548")),
    "steak-king-hk": (("assets/",), "Steak King Hong Kong case study",
                      ("The big-day playbook", "assets/hype", "1,009,505")),
    "nooma": (("assets/",), "NOOMA case study",
              ("The subscriber playbook", "assets/welcome-", "55.8%")),
    "pistachio-papi": (("assets/",), "Pistachio Papi case study",
                       ("How we resurrected", "assets/st-", "793%")),
}
# True publishes the case studies as plain pages; False puts the StatiCrypt password gate back on all of them.
OPEN_CASES = True
PASSWORD_FILE = WORKSPACE / "keys" / "hanisiraj-com-case-study-password.txt"
STATICRYPT = "staticrypt@3.5.4"

ROBOTS = '<meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex">'
# The homepage is public and should show up in Google. Case studies stay noindex while gated:
# when one is opened up, drop it from CASES' encryption and add its URL to sitemap.xml.
HOME_ROBOTS = '<meta name="robots" content="index, follow, max-image-preview:large">'
SITE_URL = "https://hanisiraj.com/"
HOME_TITLE = "Hani Siraj | Retention & Email Marketing"
HOME_DESCRIPTION = ("Retention marketer for e-commerce brands. Over $50 million in email-attributed revenue "
                    "for brands across the US, UK, Australia, New Zealand and Hong Kong.")
LINKEDIN = "https://www.linkedin.com/in/hani-siraj-7758a2135/"
CV_PATH = "cv/Hani_Siraj_CV_2026.pdf"
GENERATED = ["index.html", "emails.html", "ai.html", "cv", "img", "case-studies"]
# Files inside a generated folder that no page references but other things link to, so a rebuild must keep them.
# img/sig holds the email signature images: mail already sent points at these URLs.
KEEP = ["img/sig"]


def must_replace(text: str, old: str, new: str, label: str) -> str:
    """Replace exactly one occurrence, or stop the build so a changed source is noticed."""
    count = text.count(old)
    if count != 1:
        sys.exit(f"build stopped: expected 1 '{label}' in the source, found {count}")
    return text.replace(old, new)


def set_robots(page: str, robots: str = ROBOTS) -> str:
    page, n = re.subn(r'<meta name="robots"[^>]*>', robots, page)
    if n == 0:
        page = page.replace("<head>", "<head>\n" + robots, 1)
    if robots not in page:
        sys.exit("build stopped: could not place the robots meta")
    return page


# Favicon files (Hani's face on a sand sticker) live at the repo root, like share.png.
ICONS = "\n".join([
    '<link rel="icon" href="/favicon.ico" sizes="48x48">',
    '<link rel="icon" href="/favicon.png" type="image/png">',
    '<link rel="apple-touch-icon" href="/apple-touch-icon.png">',
    '<script src="/favicon-wave.js" defer></script>',  # the 👋 that waves in the tab icon
])


def add_icons(page: str) -> str:
    if ICONS in page:
        return page
    if page.count("<head>") != 1:
        sys.exit("build stopped: could not place the favicon links")
    return page.replace("<head>", "<head>\n" + ICONS, 1)


# GA4 + Microsoft Clarity, configured in analytics.js at the repo root (like favicon-wave.js).
ANALYTICS = '<script src="/analytics.js" defer></script>'
# The "Scroll for more" sticker for pages whose next section is scroll-linked (scroll-cue.js, repo root).
SCROLL_CUE = '<script src="/scroll-cue.js" defer></script>'


def add_analytics(page: str) -> str:
    if ANALYTICS in page:
        return page
    if page.count("<head>") != 1:
        sys.exit("build stopped: could not place the analytics script")
    return page.replace("<head>", "<head>\n" + ANALYTICS + "\n" + SCROLL_CUE, 1)


def add_head(page: str) -> str:
    """Favicons and analytics: every published page gets both."""
    return add_analytics(add_icons(page))


def home_seo_head() -> str:
    """Search and link-preview tags for the homepage (share.png lives at the repo root)."""
    person = json.dumps({
        "@context": "https://schema.org", "@type": "Person", "name": "Hani Siraj",
        "url": SITE_URL, "jobTitle": "Retention and email marketing strategist",
        "sameAs": [LINKEDIN],
    })
    image = SITE_URL + "share.png"
    return "\n".join([
        f'<meta name="description" content="{html.escape(HOME_DESCRIPTION)}">',
        f'<link rel="canonical" href="{SITE_URL}">',
        '<meta property="og:type" content="website">',
        f'<meta property="og:url" content="{SITE_URL}">',
        f'<meta property="og:title" content="{html.escape(HOME_TITLE)}">',
        f'<meta property="og:description" content="{html.escape(HOME_DESCRIPTION)}">',
        f'<meta property="og:image" content="{image}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:image" content="{image}">',
        f'<script type="application/ld+json">{person}</script>',
    ])


def copy_refs(page: str, src_root: Path, out_root: Path, prefixes: tuple[str, ...]) -> int:
    """Copy every local file the page references under the given folder prefixes."""
    pattern = r"""["'(]((?:%s)[^"')\s]+)""" % "|".join(re.escape(p) for p in prefixes)
    refs = sorted(set(re.findall(pattern, page)))
    for ref in refs:
        src = src_root / ref
        if not src.is_file():
            sys.exit(f"build stopped: {ref} is referenced but missing in {src_root}")
        dst = out_root / ref
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return len(refs)


def render_home() -> dict[str, str]:
    """The homepage and the all-emails page as strings. Touches no files, so a source problem
    stops the build before anything in this repo is deleted."""
    # The mockup's build.py holds the rows, stickers, email wall and case cards; load everything
    # above its __main__ block (which only writes the local preview).
    mock = (HOME_SRC / "build.py").read_text()
    ns: dict = {"__file__": str(HOME_SRC / "build.py"), "__name__": "home_mock"}
    exec(mock.split("\nif __name__ ==")[0], ns)

    # A case card links only to a case study this build publishes; the rest read "Coming soon".
    # Clean URLs: GitHub Pages serves ai.html at /ai and emails.html at /emails, so no link shows ".html".
    pages = ns["render"]("img/", lambda slug: f"case-studies/{slug}/" if slug in CASES else None, CV_PATH,
                         home="/", emails="/emails", ai="/ai")

    home = add_head(set_robots(pages["index.html"], HOME_ROBOTS))
    home = must_replace(home, "<title>Hani Siraj</title>",
                        f"<title>{html.escape(HOME_TITLE)}</title>\n" + home_seo_head(), "homepage title")
    emails = add_head(set_robots(pages["emails.html"]))  # the email wall stays out of search
    ai = add_head(set_robots(pages["ai.html"]))  # the agents page: reachable from the homepage, kept out of search for now
    for name, page in (("index.html", home), ("emails.html", emails), ("ai.html", ai)):
        if "@IMG" in page:
            sys.exit(f"build stopped: unresolved @IMG left in {name}")
    if not (WORKSPACE / "reference" / CV_PATH).is_file():
        sys.exit(f"build stopped: the CV is missing (reference/{CV_PATH})")
    return {"index.html": home, "emails.html": emails, "ai.html": ai}


def build_home(pages: dict[str, str]) -> None:
    n = 0
    for name, page in pages.items():
        n += copy_refs(page, HOME_SRC, SITE, ("img/",))
        (SITE / name).write_text(page)
    # The CV pill opens the real CV (the 19/12/2026 version: no phone number, no location).
    (SITE / "cv").mkdir(exist_ok=True)
    shutil.copy2(WORKSPACE / "reference" / CV_PATH, SITE / CV_PATH)
    print(f"homepage: index.html + emails.html + ai.html + {n} image references + {CV_PATH}")


def build_case_study(slug: str) -> None:
    prefixes, title, leak_markers = CASES[slug]
    src = CASES_SRC / slug
    page = (src / "index.html").read_text()
    # The CV pill opens the real CV, which the homepage build copies to /cv/.
    if page.count('href="../../cv/Hani_Siraj_CV_2026.pdf"') != 1:
        sys.exit(f"build stopped: expected 1 CV link in the {slug} page")
    page = add_head(set_robots(page))

    out = SITE / "case-studies" / slug
    n = copy_refs(page, src, out, prefixes)

    if OPEN_CASES:
        # Hani opened every case study on 19/12/2026 ("open without a password ... happy to start sharing").
        # The pages stay out of search engines (noindex) until he asks for them to be findable.
        (out / "index.html").write_text(page)
        print(f"{slug}: open index.html + {n} images")
        return

    if not PASSWORD_FILE.is_file():
        sys.exit(f"build stopped: passphrase file missing ({PASSWORD_FILE.relative_to(WORKSPACE)})")
    password = PASSWORD_FILE.read_text().strip()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "index.html").write_text(page)
        env = dict(os.environ, STATICRYPT_PASSWORD=password)
        subprocess.run(
            ["npx", "--yes", STATICRYPT, "index.html", "-d", "encrypted", "--short",
             "--config", "false", "--remember", "30",
             "--template-title", title,
             "--template-instructions", "This case study is private for now. Enter the password Hani sent you.",
             "--template-button", "OPEN",
             "--template-color-primary", "#c0412e", "--template-color-secondary", "#f3ede2"],
            cwd=tmp_path, env=env, check=True, stdout=subprocess.DEVNULL,
        )
        shell = (tmp_path / "encrypted" / "index.html").read_text()

    shell = add_head(set_robots(shell))
    if any(marker in shell for marker in leak_markers):
        sys.exit(f"build stopped: the encrypted {slug} page still contains plain text from the case study")
    if not all(marker in page for marker in leak_markers):
        sys.exit(f"build stopped: a leak marker for {slug} is no longer in the source, so the check proves nothing")
    (out / "index.html").write_text(shell)
    print(f"{slug}: encrypted index.html + {n} images")


def publish() -> None:
    subprocess.run(["git", "add", "-A"], cwd=SITE, check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=SITE).returncode == 0:
        print("nothing changed, nothing to publish")
        return
    subprocess.run(["git", "commit", "-q", "-m", "Update: rebuild site from sources"], cwd=SITE, check=True)
    subprocess.run(["git", "push", "-q", "origin", "main"], cwd=SITE, check=True)
    print("pushed: GitHub Pages redeploys in a minute or two")


def main() -> None:
    pages = render_home()  # before anything is deleted: a source problem must not empty the repo
    with tempfile.TemporaryDirectory() as tmp:
        kept = [name for name in KEEP if (SITE / name).is_dir()]
        for name in kept:
            shutil.copytree(SITE / name, Path(tmp) / name)
        for name in GENERATED:
            target = SITE / name
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
        build_home(pages)
        for name in kept:
            shutil.copytree(Path(tmp) / name, SITE / name, dirs_exist_ok=True)
    for slug in CASES:
        build_case_study(slug)
    if "--publish" in sys.argv:
        publish()


if __name__ == "__main__":
    main()
