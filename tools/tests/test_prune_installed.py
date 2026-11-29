# lucidlint: ignore-file fakefs these build an installed tree under a temp dir;
# the subject IS the tree's shape, so faking the filesystem would test the fake.
"""`make install` leaves the installed tree equal to the repo's skills and rules.

An entry the repo no longer has must go: a retired skill otherwise stays in
`~/.omp/agent/skills` as a dangling symlink the harness still offers. The prune
removes only what this repo installed — a user's own skill directory, or a
symlink into another project, is not the repo's to delete.
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.prune_installed import prune

REPO = Path(__file__).resolve().parents[2]


class Tree:
    """A repo named `omp-config` and the home it installs into."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.repo = root / "omp-config"
        self.home = root / "home"
        self.skills = self.home / "skills"
        self.rules = self.home / "rules"
        for path in (self.skills, self.rules):
            path.mkdir(parents=True)

    def add_repo_entry(self, family: str, name: str) -> Path:
        d = self.repo / family / name
        d.parent.mkdir(parents=True, exist_ok=True)
        if family == "skills":
            d.mkdir()
            (d / "SKILL.md").write_text("# skill\n", encoding="utf-8")
            return d / "SKILL.md"
        d.write_text("# rule\n", encoding="utf-8")
        return d

    def install_skill(self, name: str, source: Path) -> Path:
        """What `make install` writes: a dir holding a SKILL.md symlink."""
        d = self.skills / name
        d.mkdir()
        (d / "SKILL.md").symlink_to(source)
        return d / "SKILL.md"

    def install_rule(self, name: str, source: Path) -> Path:
        link = self.rules / name
        link.symlink_to(source)
        return link


class PruneTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tree = Tree(Path(self.tmp.name))

    def prune(self) -> list[Path]:
        return prune(self.tree.repo, self.tree.skills, self.tree.rules)

    def test_a_retired_skill_leaves_the_installed_tree(self):
        """The skill was installed, then deleted from the repo."""
        installed = self.tree.install_skill("retired", self.tree.repo / "omp-config" / "skills" / "retired" / "SKILL.md")
        removed = self.prune()
        self.assertEqual(removed, [installed.parent])
        self.assertFalse(installed.parent.exists())

    def test_a_retired_rule_leaves_the_installed_tree(self):
        link = self.tree.install_rule("retired.md", self.tree.repo / "rules" / "retired.md")
        removed = self.prune()
        self.assertEqual(removed, [link])
        self.assertFalse(link.is_symlink())

    def test_a_skill_still_in_the_repo_is_untouched(self):
        source = self.tree.add_repo_entry("skills", "kept")
        installed = self.tree.install_skill("kept", source)
        self.assertEqual(self.prune(), [])
        self.assertEqual(installed.read_text(encoding="utf-8"), "# skill\n")

    def test_a_retired_entry_goes_even_when_it_still_resolves(self):
        """A second checkout of the repo still holds the file; the entry is
        stale because this repo no longer names it."""
        other = self.tree.root / "other-clone" / "omp-config"
        source = other / "skills" / "ghost" / "SKILL.md"
        source.parent.mkdir(parents=True)
        source.write_text("# ghost\n", encoding="utf-8")
        installed = self.tree.install_skill("ghost", source)
        (other / "rules").mkdir()
        rule_source = other / "rules" / "ghost.md"
        rule_source.write_text("# ghost\n", encoding="utf-8")
        link = self.tree.install_rule("ghost.md", rule_source)

        self.assertEqual({str(p) for p in self.prune()}, {str(installed.parent), str(link)})

    def test_a_users_own_skill_directory_is_never_removed(self):
        own = self.tree.skills / "mine"
        own.mkdir()
        (own / "SKILL.md").write_text("# mine\n", encoding="utf-8")
        self.assertEqual(self.prune(), [])
        self.assertTrue((own / "SKILL.md").is_file())

    def test_a_symlink_into_another_project_is_never_removed(self):
        elsewhere = self.tree.root / "elsewhere" / "SKILL.md"
        elsewhere.parent.mkdir()
        elsewhere.write_text("# other\n", encoding="utf-8")
        installed = self.tree.install_skill("borrowed", elsewhere)
        link = self.tree.install_rule("borrowed.md", elsewhere)
        self.assertEqual(self.prune(), [])
        self.assertTrue(installed.is_symlink() and link.is_symlink())

    def test_a_second_run_is_a_no_op(self):
        self.tree.install_skill(
            "retired",
            self.tree.repo / "omp-config" / "skills" / "retired" / "SKILL.md",
        )
        self.assertEqual(len(self.prune()), 1)
        self.assertEqual(self.prune(), [])

    def test_a_dry_run_reports_exactly_what_a_real_run_does(self):
        """A skill directory a file of the user's keeps alive is not removable,
        so the dry run must not offer it either — nor may the real run strip
        the symlink out of a directory it is going to keep."""
        installed = self.tree.install_skill(
            "retired", self.tree.repo / "omp-config" / "skills" / "retired" / "SKILL.md"
        )
        kept = installed.parent / "notes.md"
        kept.write_text("# mine\n", encoding="utf-8")

        self.assertEqual(prune(self.tree.repo, self.tree.skills, self.tree.rules, dry_run=True), [])
        self.assertEqual(self.prune(), [])
        self.assertTrue(installed.is_symlink())
        self.assertTrue(kept.is_file())

    def test_a_directory_that_merely_ends_in_the_repo_name_is_not_ours(self):
        """`prefix-omp-config/skills/...` contains `omp-config/skills/` as a
        substring; it is not this repo's checkout, so its entry stays."""
        borrowed = self.tree.root / "prefix-omp-config" / "skills" / "ghost" / "SKILL.md"
        installed = self.tree.install_skill("ghost", borrowed)
        self.assertEqual(self.prune(), [])
        self.assertTrue(installed.parent.is_dir())

    def test_a_skill_installed_under_another_name_is_not_ours(self):
        """An alias pointing at one of the repo's skills is not what `make
        install` writes — it names the entry after the source directory."""
        source = self.tree.repo / "omp-config" / "skills" / "kept" / "SKILL.md"
        installed = self.tree.install_skill("alias", source)
        (self.tree.repo / "omp-config" / "skills" / "kept").mkdir(parents=True)
        source.write_text("# kept\n", encoding="utf-8")

        self.assertEqual(self.prune(), [])
        self.assertTrue(installed.is_symlink())

    def test_the_install_target_runs_the_prune(self):
        """The prune is worthless if `make install` does not call it."""
        makefile = (REPO / "Makefile").read_text(encoding="utf-8")
        install = makefile.split("\ninstall:\n", 1)[1].split("\nuninstall:", 1)[0]
        self.assertIn("tools/prune_installed.py", install)


class CommandLineTest(unittest.TestCase):
    """`make install` passes the destinations it just wrote to."""

    def test_it_reports_what_it_removed_and_where_a_dry_run_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = Tree(Path(tmp))
            stale = tree.install_rule("retired.md", tree.repo / "rules" / "retired.md")
            command = [
                sys.executable,
                str(REPO / "tools" / "prune_installed.py"),
                "--repo", str(tree.repo),
                "--skills-dir", str(tree.skills),
                "--rules-dir", str(tree.rules),
                "--dry-run",
            ]
            dry = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertIn(str(stale), dry.stdout)
            self.assertTrue(stale.is_symlink())

            wet = subprocess.run(command[:-1], capture_output=True, text=True)
            self.assertEqual(wet.returncode, 0, wet.stderr)
            self.assertIn(str(stale), wet.stdout)
            self.assertFalse(stale.is_symlink())


if __name__ == "__main__":
    unittest.main()
