# lucidlint: ignore-file fakefs the guard is a shell script invoked as a subprocess over a temp tree — the real filesystem is the subject, not an incidental dependency.
"""The workflow-hygiene guard's contract: what it must reject, and what it must not.

The guard exists because both failures are silent in the pull-request UI: a
non-workflow file in .github/workflows/ and an unfilled scaffold placeholder
are parse errors, so GitHub creates no check run at all and the review bot
simply never reviews.
"""

import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GUARD = REPO / "tools" / "check-workflows.sh"

WORKFLOW_HEADER = "name: CI\non:\n  pull_request:\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - run: true\n"


class CheckWorkflowsTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / ".github" / "workflows").mkdir(parents=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_guard(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(GUARD), *args, str(self.root)], capture_output=True, text=True
        )

    def test_a_clean_workflow_set_passes(self) -> None:
        (self.root / ".github" / "workflows" / "ci.yml").write_text(WORKFLOW_HEADER, encoding="utf-8")
        result = self.run_guard()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_non_workflow_file_in_the_workflows_dir_fails(self) -> None:
        """A dependabot config there makes every push fail with 'workflow file issue'."""
        (self.root / ".github" / "workflows" / "dependabot.yml").write_text("version: 2\n", encoding="utf-8")
        result = self.run_guard()
        self.assertEqual(result.returncode, 1)
        self.assertIn(".github/dependabot.yml", result.stderr)

    def test_a_yaml_file_without_triggers_fails(self) -> None:
        (self.root / ".github" / "workflows" / "stray.yml").write_text("version: 2\n", encoding="utf-8")
        result = self.run_guard()
        self.assertEqual(result.returncode, 1)
        self.assertIn("no top-level 'on:' and 'jobs:'", result.stderr)

    def test_an_unfilled_placeholder_in_a_value_fails(self) -> None:
        """A placeholder in an expression is a parse error, not an empty secret."""
        (self.root / ".github" / "workflows" / "pr-agent.yml").write_text(
            WORKFLOW_HEADER + "      - run: cat ${{ secrets.<PROJECT>_API_KEY }}\n", encoding="utf-8"
        )
        result = self.run_guard()
        self.assertEqual(result.returncode, 1)
        self.assertIn("<PROJECT>", result.stderr)
        self.assertIn("gh secret set CLOUDFLARE_AIGATEWAY_TOKEN", result.stderr)

    def test_a_placeholder_named_only_in_a_comment_passes(self) -> None:
        """The scaffold's own 'CHANGE: <PROJECT> ...' guidance must not block a new repo."""
        (self.root / ".github" / "workflows" / "pr-agent.yml").write_text(
            "# CHANGE: <PROJECT>_API_KEY -> your repo secret name\n" + WORKFLOW_HEADER,
            encoding="utf-8",
        )
        result = self.run_guard()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_warn_mode_reports_and_still_exits_zero(self) -> None:
        """`make setup` must say what is unfilled without blocking the setup."""
        (self.root / ".github" / "workflows" / "dependabot.yml").write_text("version: 2\n", encoding="utf-8")
        result = self.run_guard("--warn")
        self.assertEqual(result.returncode, 0)
        self.assertIn("warning:", result.stderr)


if __name__ == "__main__":
    unittest.main()
