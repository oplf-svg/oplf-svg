#!/usr/bin/env python3
"""Checks the profile page, README.md.

  check_page.py          everything: what can be seen in the files, every link but the one to a person, and the claims
                         against the list on the site. CI runs this on every pull request
  check_page.py --here   only what can be seen in the files, without the network

A page is refused as long as SITE or NAME is empty, so nothing can be shown before the site has an address.
No page at all is fine: it can be taken away again.
A branch that must not be merged yet has a file HOLD, with one line that says why, and until when. Everything is
checked as usual, but the result is red.
The workflow, LICENSE and NOTICE are pinned by their fingerprints, so this step also guards the step of the tests.
"""

import hashlib
import html
import pathlib
import re
import subprocess
import sys
import unicodedata
import urllib.request

SITE = "https://d1uid3ba1puocj.cloudfront.net"  # the copy on AWS, without a slash at the end
NAME = "Luis Orozco"  # as it stands in the heading of the page
REACH = "https://www.linkedin.com/in/lforozcop/"  # may stand on the page. A person opens it, not this program

LABS = "https://github.com/oplf-svg/cloud-labs"
LINKS = {
    f"{LABS}/blob/main/.github/workflows/sign-in.yml",
    f"{LABS}/blob/main/bootstrap/scripts/check_sign_in.py",
    f"{LABS}/pull/5",
    f"{LABS}/blob/main/.github/scripts/blocked_terms.py",
    f"{LABS}/blob/main/site/e2e/recorder.spec.ts",
    # The repos, each by its address on GitHub.
    *(f"https://github.com/oplf-svg/{repo}" for repo in ("cloud-labs", "webhook-platform", "event-pipeline-lab", "ai-ops-agent", "k8s-platform-lab")),
    # The copy of the site on Azure. Its claims are read from SITE.
    "https://ashy-bush-02adbbb10.8.azurestaticapps.net/",
}
PAGES = ("/", "/proof/", "/at-a-glance/", "/live/")  # the pages of the site that the profile may link to
FILES = {".gitignore", "HOLD", "LICENSE", "NOTICE", "README.md", ".github/workflows/ci.yml", ".github/scripts/check_page.py", ".github/scripts/test_check_page.py", ".github/scripts/test_red.py"}
# Read once by a person. A change to one of them has to change its line here too, in the same pull request.
PINNED = {
    ".github/workflows/ci.yml": "c8402d021cd6a603a717f7dd10ce8b4c2ec077b17f629a85309771e7b46bdcf7",
    "LICENSE": "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
    "NOTICE": "6916a8efe513390d7ed7068148d05bfd7584f2ed3d5d943d825bb6410865cfdf",
}
LINK = re.compile(r"\[([^\[\]]+)\]\(([^()\s]+)\)")
CLAIM = re.compile(r"^- (.+?\.)(?: (Limit: .+))? \[[^\[\]]+\]\([^()\s]+\)$")
LONGEST = 3500


def plain(name):
    # Letters of the Latin alphabet, with or without accents; not the signs and look-alikes that are also called LATIN.
    return name == name.strip() and all(one in " .'-" or ord(one) < 0x250 and unicodedata.category(one) in ("Lu", "Ll") and unicodedata.name(one, "").startswith("LATIN ") for one in name)


def problems(text, site, name):
    """Says what is wrong with a page."""
    if not site:
        yield "the site has no address yet, so there can be no page"
    if not name:
        yield "the owner's name is not set, so there can be no page"
    elif not plain(name):
        yield "the name has something in it that is not plain"
    heading = f"# {name}\n"
    if not text.startswith(heading):
        yield "the page does not start with the owner's name as its heading"
    if not text.strip():
        yield "the page is empty"
    if len(text) > LONGEST:
        yield f"longer than {LONGEST} characters"
    # Only the name in the heading may have letters with accents.
    if odd := sorted({f"U+{ord(one):04X}" for one in text.removeprefix(heading) if one != "\n" and not " " <= one <= "~"}):
        yield f"characters that are not plain: {', '.join(odd)}"
    for word in ("DRAFT", "SITE_ADDRESS", "OWNER_NAME", "TODO"):
        if word in text:
            yield f"still says {word}"
    addresses = [address for _, address in LINK.findall(text)]
    for address in addresses:
        if not (address in LINKS or address == REACH or site and address in {f"{site}{page}" for page in PAGES}):
            yield f"a link that is not on the list: {address}"
    if site and not {f"{site}/", f"{site}/proof/"} & set(addresses):
        yield "no link to the site"
    # What is left without its links has to be plain text: no image, HTML, table, code, math, mention or bare address.
    if "![" in text:
        yield "has an image"
    rest = LINK.sub(r"\1", text)
    for sign in ("[", "]", "<", ">", "|", "`", "~", "$", "&", "@", "\\", "://", "www."):
        if sign in rest:
            yield f"has {sign} outside of a link"
    # GitHub shows :octocat: and the like as a picture.
    if emoji := re.search(r":[A-Za-z0-9_+-]+:", rest):
        yield f"has the emoji code {emoji[0]}"
    for number, line in enumerate(text.split("\n"), 1):
        if line.startswith("- ") and not CLAIM.match(line):
            yield f"line {number} is in the list, but is not a claim with a link"
        if re.match(r"([*+]|\d+[.)])\s", line):
            yield f"line {number} is a list of another kind"
        if re.match(r"\s+\S", line):
            yield f"line {number} is indented"


def claims(text):
    """Every claim of the page, and its limit if it names one."""
    return [found.groups() for found in map(CLAIM.match, text.split("\n")) if found]


def not_proven(text, page):
    """Says which claims are not, word for word, among the proven ones of the site's page, with the limit of the site or none."""
    start = page.find('id="status-proven"')
    if start < 0:
        yield "the list of proven claims was not found on the site"
        return
    # Up to the next group, whatever it is called: what is only shown or rehearsed is not proven.
    end = page.find('id="status-', start + 1)
    parts = page[start : end if end > start else None].split('<p class="text">')[1:]
    limits = {}
    for part in parts:
        limit = part.split('<p class="limit">')[1].split("</p>")[0] if '<p class="limit">' in part else None
        limits[html.unescape(part.split("</p>")[0])] = limit and html.unescape(limit)
    for one, limit in claims(text):
        # Here the reader does not see the recorder, so the page says where it is.
        words = one.replace("The recorder on the site ", "The recorder ")
        if words not in limits:
            yield f"not among the proven claims of the site: {one}"
        elif limit != limits[words]:
            yield f"its limit is not the one of the site, word for word: {one}"


def fetch(address):
    with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "page-check"}), timeout=30) as answer:
        return answer.read().decode("utf-8", errors="replace")


def opened(text, site, get=fetch):
    """Opens every link but REACH. Says what does not open, and what the site does not say."""
    for address in sorted({address for _, address in LINK.findall(text)} - {REACH}):
        try:
            get(address)
        except OSError as problem:
            yield f"{address} does not open: {problem}"
    try:
        yield from not_proven(text, get(f"{site}/proof/"))
    except OSError as problem:
        yield f"the site's claims do not open: {problem}"


def why_not_yet(hold):
    # A link is not followed: the log is public, and the file it leads to may not be.
    if hold.is_symlink() or not hold.is_file():
        return "HOLD is not a plain file"
    return hold.read_text(encoding="utf-8", errors="replace").split("\n")[0]


def main(arguments, root=".", look=opened):
    listed = subprocess.run(["git", "-C", root, "ls-files", "-z"], check=True, capture_output=True, text=True).stdout
    names = [name for name in listed.split("\0") if name]
    found = [f"a file that does not belong here: {name}" for name in names if name not in FILES]
    for name, wanted in PINNED.items():
        path = pathlib.Path(root, name)
        if path.is_symlink() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != wanted:
            found.append(f"{name} is not the one that was read")
    waits = "HOLD" in names
    if waits:
        print(f"Not to be merged yet: {why_not_yet(pathlib.Path(root, 'HOLD'))}")
    page = pathlib.Path(root, "README.md")
    if page.is_symlink():
        found.append("README.md is a link to another file")
    elif page.exists():
        text = page.read_text(encoding="utf-8", errors="replace")
        found += problems(text, SITE, NAME)
        # A page that is refused anyway is not opened: its links may lead anywhere.
        if "--here" not in arguments and not found:
            found += look(text, SITE)
    else:
        print("There is no page.")
    for one in found:
        print(f"refused: {one}")
    if not found:
        print("Nothing else refused." if waits else "Nothing refused.")
    return 1 if found or waits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
