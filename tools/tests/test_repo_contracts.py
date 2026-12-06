# lucidlint: ignore-file fakefs these read this repo's real files; faking the
# tree would test the fake, not the repo.
"""The contracts omp-config asserts about itself, as tests.

`tools/check_docs_links.py` holds the walking logic and returns findings; each
test below fails on a non-empty list. This is the gate — `make test` runs the
unittest suite, so a contract that stops being true stops the build.
"""

import re
import subprocess
import tomllib
import unittest
from pathlib import Path

from tools.check_docs_links import (
    _check_discoverability,
    _check_links,
    _check_skills,
    _check_sizes,
)

REPO = Path(__file__).resolve().parents[2]


class RepoContractsTest(unittest.TestCase):
    def test_every_relative_link_resolves(self):
        self.assertEqual(_check_links(REPO), [])

    def test_every_skill_is_well_formed(self):
        self.assertEqual(_check_skills(REPO), [])

    def test_every_doc_is_discoverable_from_agents_md(self):
        self.assertEqual(_check_discoverability(REPO), [])

    def test_always_loaded_files_are_within_the_ceiling(self):
        self.assertEqual(_check_sizes(REPO).hard, [])

    def test_no_tracked_file_carries_merge_markers(self):
        """A marker that reached a commit is a merge stopped halfway: the file
        is wrong, and nothing else reads it."""
        result = subprocess.run([str(REPO / "tools" / "check-merge-markers.sh")],
                                capture_output=True, text=True, cwd=REPO)
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_the_scaffold_examples_match_their_tools(self):
        """tools/ is canonical; the scaffold copies are generated from it."""
        for name in (
            "check_review_posted.py",
            "check-merge-markers.sh",
            "check-workflows.sh",
            "action_pins.py",
        ):
            canonical = REPO / "tools" / name
            example = REPO / "skills/new-repo-scaffold/examples/tools" / name
            self.assertEqual(
                canonical.read_text(encoding="utf-8"),
                example.read_text(encoding="utf-8"),
                f"{name} twins diverged — run 'make sync-examples' (tools/ is canonical)",
            )

    def test_the_pr_tools_install_as_console_scripts(self):
        """`make install` relies on these names resolving to these entry points."""
        project = tomllib.loads(
            (REPO / "pyproject.toml").read_text(encoding="utf-8")
        )["project"]
        self.assertEqual(
            project["scripts"],
            {
                "pr-threads": "tools.pr_threads:main",
                "pr-ready": "tools.pr_ready:main",
                "pr-desk-watch": "tools.pr_desk_watch:main",
            },
        )


class ActionPinShapeTest(unittest.TestCase):
    """Every action in the scaffold templates is a commit with a version comment.

    Offline by design: resolving a comment against the action's real tags is
    `tools/action_pins.py`'s job, and it runs in the generated repo's CI. This
    pins the shape, so a template cannot ship a mutable tag again.
    """

    USES = re.compile(r"uses:\s*(?P<repo>[\w.-]+/[\w.-]+)@(?P<ref>[^\s#]+)(?:\s*#\s*(?P<comment>.*))?")

    def test_every_template_action_is_pinned_with_a_version_comment(self) -> None:
        workflows = sorted(
            (REPO / "skills/new-repo-scaffold/examples/.github/workflows").glob("*.yml")
        )
        self.assertTrue(workflows)
        problems = [
            f"{path.name}:{number}: {line.strip()}"
            for path in workflows
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
            if (match := self.USES.search(line))
            and (
                not re.fullmatch(r"[0-9a-f]{40}", match.group("ref"))
                or not re.search(r"\bv\d+(?:\.\d+){0,2}\b", match.group("comment") or "")
            )
        ]
        self.assertEqual(problems, [], "unpinned action(s) in the scaffold templates")


if __name__ == "__main__":
    unittest.main()
