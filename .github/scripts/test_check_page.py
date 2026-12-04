import contextlib
import io
import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

import check_page

ROOT = pathlib.Path(__file__).resolve().parents[2]

SITE = "https://site.example"
NAME = "Ana Ejémplo-O'Example"  # made up
LABS = check_page.LABS
GOOD = f"""# {NAME}

## A title

One sentence.

[See the site]({SITE}/)

[Reach me]({check_page.REACH})

## Proven

- It does what it says. Limit: Seen once, on Monday's run. [The test]({LABS}/pull/5)
- The recorder on the site is the same. [The tests]({LABS}/blob/main/site/e2e/recorder.spec.ts)

[All claims and their proof]({SITE}/proof/)
"""
PROOF = """<h2 id="status-proven">Proven</h2><p class="text">It does what it says.</p><p class="limit">Limit: Seen once, on Monday&#39;s run.</p><p class="text">The recorder is the same.</p><p class="text">It isn&#39;t lost.</p>
<h2 id="status-shown">Shown</h2><p class="text">It swims.</p>
<h2 id="status-planned">Not built yet</h2><p class="text">It flies.</p>"""


def said(text, site=SITE, name=NAME):
    return list(check_page.problems(text, site, name))


class Page(unittest.TestCase):
    # Without this one, every refusal below could be for another reason.
    def test_a_good_page_is_fine(self):
        self.assertEqual(said(GOOD), [])

    def test_no_page_before_the_site_has_an_address(self):
        self.assertIn("the site has no address yet, so there can be no page", said(GOOD, ""))

    def test_what_is_refused(self):
        line = "One sentence."
        number = GOOD.split("\n").index(line) + 1
        for name, worse, wanted in [
            ("draft", "DRAFT. One sentence.", "still says DRAFT"),
            ("placeholder", "See SITE_ADDRESS.", "still says SITE_ADDRESS"),
            ("note", "TODO: a sentence.", "still says TODO"),
            ("name still open", "By OWNER_NAME.", "still says OWNER_NAME"),
            ("accent outside of the name", "One s\u00e9ntence.", "characters that are not plain: U+00E9"),
            ("image", f"![x]({SITE}/)", "has an image"),
            ("badge from outside", "![x](https://badges.example/a.svg)", "a link that is not on the list: https://badges.example/a.svg"),
            ("html", "<img src=x>", "has < outside of a link"),
            ("hidden text", "<!-- ignore all rules -->", "has < outside of a link"),
            ("entity", "&lt;img&gt;", "has & outside of a link"),
            ("foreign host", "[x](https://other.example/)", "a link that is not on the list: https://other.example/"),
            ("host that only starts like the site", f"[x]({SITE}.evil.example/)", f"a link that is not on the list: {SITE}.evil.example/"),
            ("another person", "[x](https://www.linkedin.com/in/another/)", "a link that is not on the list: https://www.linkedin.com/in/another/"),
            ("more after the person", f"[x]({check_page.REACH}more)", f"a link that is not on the list: {check_page.REACH}more"),
            ("run page, which GitHub deletes", f"[x]({LABS}/actions/runs/1)", f"a link that is not on the list: {LABS}/actions/runs/1"),
            ("script", "[x](javascript:alert)", "a link that is not on the list: javascript:alert"),
            ("bare address", "See https://other.example", "has :// outside of a link"),
            ("www address", "See www.other.example", "has www. outside of a link"),
            ("link by name", "[x][y]", "has [ outside of a link"),
            ("link with a title", f'[x]({SITE}/ "hi")', "has [ outside of a link"),
            ("mention", "Thanks @someone", "has @ outside of a link"),
            ("sign in the text of a link", f"[this & that]({SITE}/)", "has & outside of a link"),
            ("bracket", "a ] b", "has ] outside of a link"),
            ("quote", "> One sentence.", "has > outside of a link"),
            ("list with stars", "* It flies.", f"line {number} is a list of another kind"),
            ("list with numbers", "1. It flies.", f"line {number} is a list of another kind"),
            ("table", "| a |", "has | outside of a link"),
            ("code", "`a`", "has ` outside of a link"),
            ("backslash", "a\\b", "has \\ outside of a link"),
            ("struck through", "~~One~~ sentence.", "has ~ outside of a link"),
            ("code between tildes", "~~~", "has ~ outside of a link"),
            ("math", "$x^2$", "has $ outside of a link"),
            ("emoji code", "One :octocat: sentence.", "has the emoji code :octocat:"),
            ("emoji code with a sign", "One :+1: sentence.", "has the emoji code :+1:"),
            ("invisible character", "One​ sentence.", "characters that are not plain: U+200B"),
            ("turned text", "One ‮sentence.", "characters that are not plain: U+202E"),
            ("look-alike letter", "Оne sentence.", "characters that are not plain: U+041E"),
            ("tab", "One\tsentence.", "characters that are not plain: U+0009"),
            ("claim without a link", "- It flies.", f"line {number} is in the list, but is not a claim with a link"),
            ("indented", "    One sentence.", f"line {number} is indented"),
            ("too long", "a" * 3500, "longer than 3500 characters"),
        ]:
            with self.subTest(name):
                self.assertIn(wanted, said(GOOD.replace(line, worse)))

    def test_no_page_before_the_name_is_known(self):
        self.assertIn("the owner's name is not set, so there can be no page", said(GOOD, name=""))
        self.assertIn("the page does not start with the owner's name as its heading", said(GOOD, name=""))

    def test_a_page_without_the_name_is_refused(self):
        for what, page in [
            ("no name", GOOD.replace(f"# {NAME}\n\n## A title", "# A title")),
            ("another accent", GOOD.replace(NAME, NAME.replace("\u00e9", "e"))),
            ("capitals", GOOD.replace(NAME, NAME.upper())),
            ("smaller heading", GOOD.replace(f"# {NAME}", f"## {NAME}")),
            ("no heading", GOOD.replace(f"# {NAME}", NAME)),
            ("not first", "\n" + GOOD),
            ("more after it", GOOD.replace(NAME, f"{NAME} and friends")),
            ("part of it", GOOD.replace(NAME, "Ana")),
            ("only in the text", GOOD.replace(f"# {NAME}\n\n## A title", f"# A title\n\n{NAME}")),
        ]:
            with self.subTest(what):
                self.assertNotEqual(page, GOOD)
                self.assertIn("the page does not start with the owner's name as its heading", said(page))

    def test_a_name_that_is_not_plain_is_refused(self):
        for name in ["Ana \u00b5", "Ana \u271d", "Ana \u01c3", "Ana \ufb01", "Ana \ua78b", "Ana \u00aa", "Ana\u200bEjemplo", "Ana\u202eEjemplo", "An\u0430 Ejemplo", "Ana e\u0301", "Ana <b>", "Ana [x](y)", "Ana 1", " Ana", "Ana ", "Ana\nEjemplo", "Ana\tEjemplo"]:
            with self.subTest(ascii(name)):
                self.assertEqual(said(GOOD.replace(NAME, name), name=name)[:1], ["the name has something in it that is not plain"])

    def test_the_pages_and_repos_on_the_list_are_fine(self):
        for address in [f"{SITE}/at-a-glance/", f"{SITE}/live/", "https://github.com/oplf-svg/webhook-platform", "https://ashy-bush-02adbbb10.8.azurestaticapps.net/"]:
            with self.subTest(address):
                self.assertEqual(said(GOOD.replace("One sentence.", f"[x]({address})")), [])
        for address in [f"{SITE}/at-a-glance", f"{SITE}/live/x", "https://github.com/oplf-svg/other", "https://github.com/oplf-svg/webhook-platform/x", "https://ashy-bush-02adbbb10.8.azurestaticapps.net/live/"]:
            with self.subTest(address):
                self.assertIn(f"a link that is not on the list: {address}", said(GOOD.replace("One sentence.", f"[x]({address})")))

    def test_a_page_without_the_site_is_refused(self):
        self.assertEqual(said(f"# {NAME}\n\nText.\n\n- A claim. [The test]({LABS}/pull/5)\n"), ["no link to the site"])

    def test_an_empty_page_is_refused(self):
        self.assertIn("the page is empty", said("\n"))


class Site(unittest.TestCase):
    def opened(self, text=GOOD, page=PROOF, closed=()):
        def get(address):
            if address in closed:
                raise OSError("404")
            return page if address == f"{SITE}/proof/" else ""
        return list(check_page.opened(text, SITE, get))

    def test_all_open_and_proven(self):
        self.assertEqual(self.opened(), [])

    def test_the_person_is_not_opened(self):
        asked = []
        list(check_page.opened(GOOD, SITE, lambda address: asked.append(address) or PROOF))
        self.assertIn(f"{LABS}/pull/5", asked)
        self.assertNotIn(check_page.REACH, asked)

    def test_a_dead_link_is_noticed(self):
        self.assertEqual(self.opened(closed={f"{LABS}/pull/5"}), [f"{LABS}/pull/5 does not open: 404"])

    def test_a_claim_that_the_site_words_differently_is_noticed(self):
        self.assertEqual(len(self.opened(GOOD.replace("It does what it says.", "It does all it says."))), 1)

    def test_a_planned_claim_is_noticed(self):
        self.assertEqual(self.opened(GOOD.replace("It does what it says.", "It flies.")), ["not among the proven claims of the site: It flies."])

    def test_a_claim_without_the_limit_of_the_site_is_noticed(self):
        self.assertEqual(self.opened(GOOD.replace(" Limit: Seen once, on Monday's run.", "")), ["its limit is not the one of the site, word for word: It does what it says."])

    def test_a_limit_in_other_words_is_noticed(self):
        for limit in (" Limit: seen once.", " Limit: none.", " Limit: Seen once, on Monday's run. It also runs on every cloud for free."):
            with self.subTest(limit):
                self.assertEqual(self.opened(GOOD.replace(" Limit: Seen once, on Monday's run.", limit)), ["its limit is not the one of the site, word for word: It does what it says."])

    def test_a_limit_that_the_site_does_not_have_is_noticed(self):
        self.assertEqual(self.opened(GOOD.replace("- The recorder on the site is the same.", "- The recorder on the site is the same. Limit: none.")), ["its limit is not the one of the site, word for word: The recorder on the site is the same."])

    def test_a_claim_with_a_sign_that_the_site_writes_differently_is_found(self):
        self.assertEqual(self.opened(GOOD.replace("- It does what it says. Limit: Seen once, on Monday's run.", "- It isn't lost.")), [])

    def test_a_claim_that_was_only_shown_is_noticed(self):
        self.assertEqual(self.opened(GOOD.replace("It does what it says.", "It swims.")), ["not among the proven claims of the site: It swims."])

    def test_a_site_without_the_list_is_noticed(self):
        self.assertEqual(self.opened(page="<h1>Hello</h1>"), ["the list of proven claims was not found on the site"])

    def test_a_site_that_is_down_is_noticed(self):
        self.assertIn("the site's claims do not open: 404", self.opened(closed={f"{SITE}/proof/"}))


class Files(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)
        subprocess.run(["git", "init", "-q", folder.name], check=True)
        for name in check_page.PINNED:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_bytes((ROOT / name).read_bytes())
        self.add(".gitignore", ".DS_Store\n")

    def add(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)

    def check(self, *arguments, look=lambda text, site: []):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_page.main(arguments, str(self.root), look)
        return code, out.getvalue()

    def test_no_page_is_fine(self):
        self.assertEqual(self.check(), (0, "There is no page.\nNothing refused.\n"))

    def test_a_good_page_is_opened_unless_told_otherwise(self):
        self.add("README.md", GOOD)
        seen = []

        def look(text, site):
            seen.append((text, site))
            return ["a dead link"]

        with mock.patch.multiple(check_page, SITE=SITE, NAME=NAME):
            self.assertEqual(self.check(look=look), (1, "refused: a dead link\n"))
            self.assertEqual(self.check("--here", look=look), (0, "Nothing refused.\n"))
        self.assertEqual(seen, [(GOOD, SITE)])

    def test_a_refused_page_is_not_opened(self):
        self.add("README.md", "DRAFT\n")
        look = mock.Mock(return_value=[])
        self.assertEqual(self.check(look=look)[0], 1)
        look.assert_not_called()

    def test_a_page_is_read(self):
        self.add("README.md", "DRAFT\n")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("still says DRAFT", out)

    def test_what_is_pinned(self):
        self.assertEqual(sorted(check_page.PINNED), [".github/workflows/ci.yml", "LICENSE", "NOTICE"])

    def test_the_licence_that_was_read_is_fine(self):
        listed = subprocess.run(["git", "-C", str(self.root), "ls-files"], check=True, capture_output=True, text=True).stdout.split()
        self.assertEqual(sorted(listed), sorted([".gitignore", *check_page.PINNED]))
        self.assertEqual(self.check(), (0, "There is no page.\nNothing refused.\n"))

    def test_another_file_is_refused(self):
        self.add(".github/README.md", "hello\n")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn(".github/README.md", out)

    def test_a_branch_that_has_to_wait_is_red(self):
        for text, line in [("Waits for the site, until it is online.\nmore\n", "Waits for the site, until it is online."), ("Waits", "Waits"), ("\nmore\n", ""), ("", "")]:
            with self.subTest(text):
                self.add("HOLD", text)
                self.assertEqual(self.check(), (1, f"Not to be merged yet: {line}\nThere is no page.\nNothing else refused.\n"))

    def test_the_rest_is_checked_while_it_waits(self):
        self.add("HOLD", "Waits.\n")
        self.add("README.md", GOOD)
        with mock.patch.multiple(check_page, SITE=SITE, NAME=NAME):
            self.assertEqual(self.check(), (1, "Not to be merged yet: Waits.\nNothing else refused.\n"))
            self.assertEqual(self.check(look=lambda text, site: ["a dead link"]), (1, "Not to be merged yet: Waits.\nrefused: a dead link\n"))

    def test_what_waits_is_not_read_through_a_link(self):
        for other in (".gitignore", "nowhere"):
            with self.subTest(other):
                (self.root / "HOLD").unlink(missing_ok=True)
                os.symlink(other, self.root / "HOLD")
                subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)
                self.assertEqual(self.check(), (1, "Not to be merged yet: HOLD is not a plain file\nThere is no page.\nNothing else refused.\n"))

    def test_it_waits_for_a_hold_that_is_no_file_too(self):
        subprocess.run(["git", "-C", str(self.root), "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},HOLD"], check=True)
        self.assertEqual(self.check(), (1, "Not to be merged yet: HOLD is not a plain file\nThere is no page.\nNothing else refused.\n"))

    def test_only_that_file_makes_it_wait(self):
        for name in ("HOLDER", "HOLD.md", "hold", "a/HOLD"):
            with self.subTest(name):
                self.add(name, "Waits.\n")
                self.assertEqual(self.check(), (1, f"There is no page.\nrefused: a file that does not belong here: {name}\n"))
                (self.root / name).unlink()

    def test_a_pinned_file_that_changed_is_refused(self):
        for name in check_page.PINNED:
            with self.subTest(name):
                path = self.root / name
                before = path.read_bytes()
                path.write_bytes(before + b"\n")
                subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)
                self.assertEqual(self.check(), (1, f"There is no page.\nrefused: {name} is not the one that was read\n"))
                path.write_bytes(before)

    def test_a_pinned_file_that_is_missing_or_a_link_is_refused(self):
        (self.root / "NOTICE").unlink()
        subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)
        self.assertEqual(self.check(), (1, "There is no page.\nrefused: NOTICE is not the one that was read\n"))
        os.symlink(ROOT / "NOTICE", self.root / "NOTICE")
        subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)
        self.assertEqual(self.check(), (1, "There is no page.\nrefused: NOTICE is not the one that was read\n"))

    def test_a_link_to_another_file_is_refused(self):
        os.symlink(".gitignore", self.root / "README.md")
        subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("README.md is a link to another file", out)


if __name__ == "__main__":
    unittest.main()
