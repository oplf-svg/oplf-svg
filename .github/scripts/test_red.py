"""What decides whether the required check is red (the lead's call 41). The steps of ci.yml run as GitHub starts them, with
bash -e, on stand-ins: a test that fails, a page that is refused, and the results of the jobs."""

import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest

import check_page

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORKFLOW = (HERE.parent / "workflows" / "ci.yml").read_text(encoding="utf-8")
# What the job page runs, exactly. Anything behind a command, such as "|| true", is a difference.
PAGE = ["python3 -m unittest discover --start-directory .github/scripts\n", "python3 .github/scripts/check_page.py\n"]


def jobs_of(workflow):
    """The lines of each job, without the remarks."""
    found = {}
    for line in workflow.split("\njobs:\n")[1].splitlines():
        if name := re.fullmatch(r"  ([A-Za-z0-9_-]+):", line):
            found[name[1]] = []
        elif line.strip() and not line.strip().startswith("#"):
            found[list(found)[-1]].append(line)
    return found


def runs_of(lines):
    """What the steps of a job run, each as the one text that GitHub hands to bash."""
    found, block = [], None
    for line in lines:
        if block is not None and len(line) - len(line.lstrip()) > block:
            found[-1] += line + "\n"
            continue
        block = None
        if run := re.fullmatch(r" *(?:- )?run: (.*)", line):
            if run[1] == "|":
                block = len(line) - len(line.lstrip(" -"))
                found.append("")
            else:
                found.append(run[1] + "\n")
    return [textwrap.dedent(one) for one in found]


def step(script, cwd, **env):
    """How a step ends, started as GitHub starts it when no shell is named."""
    return subprocess.run(["bash", "-e", "-c", script], cwd=cwd, env={**os.environ, **env}, capture_output=True, text=True, timeout=120).returncode


JOBS = jobs_of(WORKFLOW)


class Workflow(unittest.TestCase):
    # A test cannot guard the step that runs it: "|| true" behind this step would hide its own failure. So the step of
    # check_page.py compares the same fingerprint, and each of the two steps guards the other one.
    def test_the_workflow_is_the_one_that_was_read(self):
        self.assertEqual(hashlib.sha256((HERE.parent / "workflows" / "ci.yml").read_bytes()).hexdigest(), check_page.PINNED[".github/workflows/ci.yml"])

    def test_the_job_page_runs_exactly_the_tests_and_the_check(self):
        self.assertEqual(runs_of(JOBS["page"]), PAGE)

    def test_the_required_check_waits_for_every_other_job_and_always_runs(self):
        needs = next(re.fullmatch(r"    needs: \[(.+)\]", line)[1] for line in JOBS["ci"] if line.startswith("    needs:"))
        self.assertEqual(sorted(needs.split(", ")), sorted(set(JOBS) - {"ci"}))
        self.assertEqual(re.findall(r"^[ -]*if:.*$", WORKFLOW, re.M), ["    if: ${{ always() }}"])

    def test_nothing_may_fail_quietly(self):
        for word in ("continue-on-error", "shell:", "defaults:"):
            with self.subTest(word):
                self.assertNotIn(word, WORKFLOW)


class Red(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)
        (self.root / ".github" / "scripts").mkdir(parents=True)

    def test_a_test_that_fails_makes_the_job_red(self):
        for words, ends in (("pass", 0), ("self.fail('a stand-in')", 1)):
            with self.subTest(words):
                (self.root / ".github" / "scripts" / "test_stand_in.py").write_text(f"import unittest\n\nclass T(unittest.TestCase):\n    def test(self):\n        {words}\n")
                self.assertEqual(step(runs_of(JOBS["page"])[0], self.root) != 0, bool(ends))

    def test_a_refusal_makes_the_job_red(self):
        shutil.copy(HERE / "check_page.py", self.root / ".github" / "scripts" / "check_page.py")
        for name in check_page.PINNED:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, self.root / name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        for name, ends in ((".gitignore", 0), ("HOLD", 1), ("other.txt", 1)):
            with self.subTest(name):
                (self.root / name).write_text("x\n")
                subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)
                self.assertEqual(step(runs_of(JOBS["page"])[1], self.root) != 0, bool(ends))
                if ends:
                    (self.root / name).unlink()

    def test_the_required_check_is_red_unless_every_job_succeeded(self):
        decide = runs_of(JOBS["ci"])
        self.assertEqual(len(decide), 1)
        good = {"blocked-terms": {"result": "success", "outputs": {"attempt": "1"}}, "page": {"result": "success", "outputs": {}}}
        self.assertEqual(step(decide[0], self.root, RESULTS=json.dumps(good), ATTEMPT="1"), 0)
        for what, results, attempt in [
            ("the page failed", {**good, "page": {"result": "failure", "outputs": {}}}, "1"),
            ("the page was skipped", {**good, "page": {"result": "skipped", "outputs": {}}}, "1"),
            ("the page was cancelled", {**good, "page": {"result": "cancelled", "outputs": {}}}, "1"),
            ("the terms failed", {**good, "blocked-terms": {"result": "failure", "outputs": {"attempt": "1"}}}, "1"),
            ("the terms are from an earlier attempt", good, "2"),
            ("a job is missing", {"blocked-terms": good["blocked-terms"]}, "1"),
            ("a job more", {**good, "other": {"result": "success", "outputs": {}}}, "1"),
            ("no job", {}, "1"),
        ]:
            with self.subTest(what):
                self.assertNotEqual(step(decide[0], self.root, RESULTS=json.dumps(results), ATTEMPT=attempt), 0)


if __name__ == "__main__":
    unittest.main()
