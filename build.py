#!/usr/bin/env python3
"""Rebuild hanisiraj.com from the workspace sources.

    python3 build.py            # rebuild the site in this folder
    python3 build.py --publish  # rebuild, commit and push (GitHub Pages redeploys)

Sources (relative to the workspace root, the folder above this repo):
  reference/portfolio-v2/site-mock-v10/              homepage (v10.src.html + build.py + img/)
  reference/portfolio-v2/case-studies/steak-king-uk/ case study (index.html + assets it references)

The case study is encrypted with StatiCrypt. Its passphrase is read from
keys/hanisiraj-com-case-study-password.txt (gitignored). The unencrypted page
is only ever written to a temporary folder, never into this repo.
"""
from __future__ import annotations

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
CASE_SRC = PORTFOLIO / "case-studies" / "steak-king-uk"
PASSWORD_FILE = WORKSPACE / "keys" / "hanisiraj-com-case-study-password.txt"
STATICRYPT = "staticrypt@3.5.4"

ROBOTS = '<meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex">'
LINKEDIN = "https://www.linkedin.com/in/hani-siraj-7758a2135/"
GENERATED = ["index.html", "img", "case-studies"]


def must_replace(text: str, old: str, new: str, label: str) -> str:
    """Replace exactly one occurrence, or stop the build so a changed source is noticed."""
    count = text.count(old)
    if count != 1:
        sys.exit(f"build stopped: expected 1 '{label}' in the source, found {count}")
    return text.replace(old, new)


def set_robots(page: str) -> str:
    page, n = re.subn(r'<meta name="robots"[^>]*>', ROBOTS, page)
    if n == 0:
        page = page.replace("<head>", "<head>\n" + ROBOTS, 1)
    if ROBOTS not in page:
        sys.exit("build stopped: could not place the robots noindex meta")
    return page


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

    page = page.replace("@IMG/", "img/")
    page = set_robots(page)
    if "@IMG" in page:
        sys.exit("build stopped: unresolved @IMG left in the homepage")
    n = copy_refs(page, HOME_SRC, SITE, ("img/",))
    (SITE / "index.html").write_text(page)
    print(f"homepage: index.html + {n} images")


def build_case_study() -> None:
    page = (CASE_SRC / "index.html").read_text()
    page = must_replace(page, 'href="../../cv/Hani_Siraj_CV_2026.pdf"', f'href="{LINKEDIN}"', "case-study CV link")
    page = set_robots(page)

    out = SITE / "case-studies" / "steak-king-uk"
    n = copy_refs(page, CASE_SRC, out, ("assets-v3/webp/", "art/web/"))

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
             "--template-title", "Steak King UK case study",
             "--template-instructions", "This case study is private for now. Enter the password Hani sent you.",
             "--template-button", "OPEN",
             "--template-color-primary", "#c0412e", "--template-color-secondary", "#f3ede2"],
            cwd=tmp_path, env=env, check=True, stdout=subprocess.DEVNULL,
        )
        shell = (tmp_path / "encrypted" / "index.html").read_text()

    shell = set_robots(shell)
    if "Steak King UK launch playbook" in shell or "assets-v3/webp" in shell:
        sys.exit("build stopped: the encrypted page still contains plain text from the case study")
    (out / "index.html").write_text(shell)
    print(f"case study: encrypted index.html + {n} images")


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
    build_case_study()
    if "--publish" in sys.argv:
        publish()


if __name__ == "__main__":
    main()
