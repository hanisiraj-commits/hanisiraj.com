#!/usr/bin/env python3
"""Rebuild hanisiraj.com from the workspace sources.

    python3 build.py            # rebuild the site in this folder
    python3 build.py --publish  # rebuild, commit and push (GitHub Pages redeploys)

Sources (relative to the workspace root, the folder above this repo):
  reference/portfolio-v2/site-mock-v10/              homepage (v10.src.html + build.py + img/)
  reference/portfolio-v2/case-studies/steak-king-uk/ case study (index.html + assets it references)
  reference/portfolio-v2/case-studies/bendon/        case study (index.html + assets it references)
  reference/portfolio-v2/case-studies/seelbachs/     case study (index.html + assets it references)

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
    "steak-king-uk": (("assets-v3/webp/", "art/web/"), "Steak King UK case study",
                      ("Steak King UK launch playbook", "assets-v3/webp")),
    "bendon": (("assets/", "art/web/"), "Bendon case study",
               ("The store data playbook", "assets/nz-flow", "NZ$327,042")),
    "seelbachs": (("assets/", "art/web/"), "Seelbach's case study",
                  ("The live stock playbook", "assets/block-", "US$59,548")),
}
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
GENERATED = ["index.html", "img", "case-studies"]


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


def build_home() -> None:
    # Reuse the row and sticker definitions from the mockup's own build.py
    # (everything before it reads and writes files, which points at old paths).
    mock = (HOME_SRC / "build.py").read_text()
    ns: dict = {"__file__": str(HOME_SRC / "build.py")}
    exec(mock.split("\nsrc = (")[0], ns)

    page = (HOME_SRC / "v10.src.html").read_text()
    page = (page.replace("<!--ROWS-->", ns["rows"]())
                .replace("<!--ROW1-->", ns["stickers"](ns["ROW1"], 0))
                .replace("<!--ROW2-->", ns["stickers"](ns["ROW2"], 3)))

    # No public CV PDF (it carries a phone number and personal email): CV pill goes to LinkedIn.
    page = must_replace(page, 'href="@IMG/../cv/Hani_Siraj_CV_2026.pdf"', f'href="{LINKEDIN}"', "homepage CV link")
    # Verified figures and the one live case link.
    page = must_replace(page, "£0 to £50k+ a month", "£0 to £112k a month", "Steak King UK figure")
    page = must_replace(page, "350k to 1M+", "276K to 1M+", "SharkNinja figure")
    page = must_replace(page, '<a href="#case-steak-king-uk">', '<a href="case-studies/steak-king-uk/">', "Steak King UK link")
    # Bendon: real tile in place of the "to come" placeholder. No client figure on the public homepage.
    page = must_replace(
        page,
        '<article class="cs t7"><img class="cv" src="@IMG/covers/bendon.jpg" alt="" loading="lazy"><div><span class="l">Bendon Lingerie</span><p class="d n">TO COME</p></div><p>TO COME: headline result and one-line description.</p></article>',
        '<article class="cs t7 sm"><img class="cv" src="@IMG/covers/bendon-store.jpg" alt="" loading="lazy"><div><span class="l">Bendon Lingerie</span><p class="d n">Record month</p></div><p>Offline store data the brand had overlooked for four years, put to work in email.</p><a href="case-studies/bendon/">Read the case</a></article>',
        "Bendon tile")
    page = must_replace(page, ".cs.t7{grid-column:span 4;border-style:dashed;box-shadow:none;background:transparent;transform:rotate(-.6deg)}",
                        ".cs.t7{grid-column:span 4;background:#fff;transform:rotate(-.6deg)}", "Bendon tile style")
    page = must_replace(page, ".cases .cs.t7{box-shadow:none}", "", "Bendon tile mobile style")
    page = must_replace(page, '<a href="#case-seelbachs">', '<a href="case-studies/seelbachs/">', "Seelbach's link")

    page = page.replace("@IMG/", "img/")
    page = set_robots(page, HOME_ROBOTS)
    page = must_replace(page, "<title>Hani Siraj</title>",
                        f"<title>{html.escape(HOME_TITLE)}</title>\n" + home_seo_head(), "homepage title")
    if "@IMG" in page:
        sys.exit("build stopped: unresolved @IMG left in the homepage")
    n = copy_refs(page, HOME_SRC, SITE, ("img/",))
    (SITE / "index.html").write_text(page)
    print(f"homepage: index.html + {n} images")


def build_case_study(slug: str) -> None:
    prefixes, title, leak_markers = CASES[slug]
    src = CASES_SRC / slug
    page = (src / "index.html").read_text()
    page = must_replace(page, 'href="../../cv/Hani_Siraj_CV_2026.pdf"', f'href="{LINKEDIN}"', f"{slug} CV link")
    page = set_robots(page)

    out = SITE / "case-studies" / slug
    n = copy_refs(page, src, out, prefixes)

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

    shell = set_robots(shell)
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
    for name in GENERATED:
        target = SITE / name
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
    build_home()
    for slug in CASES:
        build_case_study(slug)
    if "--publish" in sys.argv:
        publish()


if __name__ == "__main__":
    main()
