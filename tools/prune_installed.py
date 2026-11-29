"""Drop the installed skills and rules this repo no longer names.

`make install` only ever adds: a skill deleted from the repo leaves its
installed directory behind as a dangling symlink the harness still offers, and
a deleted rule leaves a dead link in the rules directory. This script makes the
installed tree equal the repo's, and deletes nothing this repo did not install:
an entry is the repo's when its symlink target is a file under
`<checkout>/<repo-name>/skills/` or `<checkout>/<repo-name>/rules/`, so a user's
own skill directory and a link into another project both survive.
"""

import argparse
import os
from collections.abc import Iterator
from pathlib import Path


def _drop(link: Path, dry_run: bool) -> None:
    """Unlink an entry this repo installed, unless the run is a dry one."""
    if not dry_run:
        link.unlink()


def _remove(entry: Path, dry_run: bool) -> bool:
    """Remove what `make install` wrote for one entry. False when a file that is
    not ours keeps a skill directory alive."""
    if entry.is_symlink():
        _drop(entry, dry_run)
        return True
    if not dry_run:
        for child in entry.iterdir():
            if child.is_symlink():
                child.unlink()
        try:
            entry.rmdir()
        except OSError:
            return False
    return True


def _wanted(repo: Path, family: str) -> set[str]:
    """The names the repo names today. A skill is a directory holding a
    `SKILL.md`; a rule is a markdown file."""
    root = repo / family
    if not root.is_dir():
        return set()
    if family == "skills":
        return {p.name for p in root.iterdir() if (p / "SKILL.md").is_file()}
    return {p.name for p in root.glob("*.md")}


class Family:
    """One kind of installed entry, keyed by the names its entries share.

    The names live in the repo under `<repo>/<name>/` and are installed under
    one destination directory. An installed entry is this repo's — and so the
    repo's to delete — when its symlink target lies under a checkout's
    `<repo-name>/<name>/`; a skill is installed as a real directory holding
    that symlink, a rule as the symlink itself.
    """

    def __init__(self, name: str, repo: Path, target: Path) -> None:
        self.name = name
        self.repo = repo
        self.target = target
        self._checkout_name = repo.name

    def _owns(self, entry: Path) -> bool:
        link = entry if entry.is_symlink() else entry / "SKILL.md"
        if not link.is_symlink():
            return False
        # Read the recorded target, not the file: a stale entry usually points
        # at a file that no longer exists.
        target = (link.parent / os.readlink(link)).resolve()
        return f"/{self._checkout_name}/{self.name}/" in str(target)

    def retired(self, dry_run: bool) -> Iterator[Path]:
        """Remove this repo's entries for names it no longer has, and yield what
        went; a second pass yields nothing."""
        wanted = _wanted(self.repo, self.name)
        for entry in sorted(self.target.iterdir()):
            if entry.name not in wanted and self._owns(entry):
                if _remove(entry, dry_run):
                    yield entry


def prune(
    repo: Path, skills_dir: Path, rules_dir: Path, dry_run: bool = False
) -> list[Path]:
    """Make the installed tree equal the repo's skills and rules."""
    families = (
        Family("skills", repo, skills_dir),
        Family("rules", repo, rules_dir),
    )
    return [
        entry for family in families for entry in family.retired(dry_run)
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", required=True, type=Path, help="the repo checkout")
    parser.add_argument("--skills-dir", required=True, type=Path)
    parser.add_argument("--rules-dir", required=True, type=Path)
    parser.add_argument("--dry-run", action="store_true", help="list, remove nothing")
    args = parser.parse_args()

    verb = "would prune" if args.dry_run else "pruned"
    for path in prune(args.repo, args.skills_dir, args.rules_dir, args.dry_run):
        print(f"{verb} {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
