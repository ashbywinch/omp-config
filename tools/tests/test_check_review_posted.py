"""Tests for tools/check_review_posted.py (stdlib unittest — no deps in this
repo).

The coverage contract is the load-bearing part of the gate: a comment covers
the head commit when it is a posted review guide (regular or incremental,
referencing the SHA or created after the head commit), a human /skip opt-out,
or the bot's OWN incremental-skip verdict — an incremental review with no
files changed since the previous review posts "Incremental Review Skipped"
instead of a guide, and that skip IS the review (the diff was examined and
found empty). The last case is the regression this suite pins: a merge of
the base branch into the PR (which changes nothing in the PR's diff) used to
fail the gate because the skip comment was not counted as coverage.
"""

import contextlib
import io
import os
import unittest
import urllib.error
from unittest import mock

from tools import check_review_posted


def _covers(comments, sha, head_at):
    return check_review_posted._review_covers(comments, sha, head_at)


SHA = "44d47e01e09a7e4992d2760b0e86d87fc7d48d7c"
HEAD_AT = "2026-08-22T12:41:46Z"
BEFORE_HEAD = "2026-08-22T12:00:00Z"
AFTER_HEAD = "2026-08-22T12:42:27Z"


def comment(
    body: str,
    created_at: str = AFTER_HEAD,
    updated_at: str = "",
    user_type: str = "Bot",
):
    """One issue comment, as the gate models it."""
    return check_review_posted._Comment(body, created_at, updated_at, user_type)


class ApiFailureTest(unittest.TestCase):
    """A failed fetch fails the gate with a message. Only HTTPError was caught
    once, so a proxy's error page reached the user as a traceback; the job-log
    fetch was swallowed, so the user was told the log was mid-run when the
    fetch had simply been refused."""

    def test_a_body_that_is_not_json_is_reported_not_raised(self):
        with mock.patch.object(
            check_review_posted, "_get", return_value=b"<html>Bad gateway</html>"
        ):
            with mock.patch.dict(
                os.environ,
                {
                    "SHA": SHA,
                    "PR_NUMBER": "1",
                    "GITHUB_REPOSITORY": "o/r",
                    "GITHUB_TOKEN": "t",
                },
            ):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(check_review_posted.main(), 1)
        self.assertIn("::error::", out.getvalue())
        self.assertIn("is not fetchable", out.getvalue())
        self.assertIn("not JSON", out.getvalue())

    def test_a_transport_failure_is_reported_not_raised(self):
        with mock.patch.object(
            check_review_posted,
            "_get",
            side_effect=urllib.error.URLError("connection refused"),
        ):
            with mock.patch.dict(
                os.environ,
                {
                    "SHA": SHA,
                    "PR_NUMBER": "1",
                    "GITHUB_REPOSITORY": "o/r",
                    "GITHUB_TOKEN": "t",
                },
            ):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(check_review_posted.main(), 1)
        self.assertIn("is not fetchable", out.getvalue())
        self.assertIn("connection refused", out.getvalue())

    def test_an_unreadable_job_log_names_the_failure_it_was(self):
        def refuse_the_log(url, token, accept="application/vnd.github+json"):
            if "/actions/runs/" in url and url.endswith("/jobs"):
                refused = urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
                refused.close()  # an unclosed fake leaks a file handle at GC
                raise refused
            if "/commits/" in url:
                return b"{}"
            if "/actions/runs/" in url:
                return b'{"run_started_at": "' + HEAD_AT.encode() + b'"}'
            return b"[]"  # no comments, so coverage is unproven

        with mock.patch.object(check_review_posted, "_get", side_effect=refuse_the_log):
            with mock.patch.dict(
                os.environ,
                {
                    "SHA": SHA,
                    "PR_NUMBER": "1",
                    "GITHUB_REPOSITORY": "o/r",
                    "GITHUB_TOKEN": "t",
                    "GITHUB_RUN_ID": "7",
                },
            ):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(check_review_posted.main(), 1)
        self.assertIn("could not be read", out.getvalue())
        self.assertIn("HTTP 403", out.getvalue())
        self.assertNotIn("not served while the job is still running", out.getvalue())


class ReviewSkippedTest(unittest.TestCase):
    """The bot reviews nothing when it has nothing it can analyse — a lone CSV
    diff. It says so in its log and posts no comment; that is a verdict.

    The markers are class data, so a repo whose bot words them differently can
    subclass `_BotLog` and change them — the test pins that they are read from
    the class rather than hard-coded in the property.
    """

    def test_clean_skip_passes(self):
        log = (
            '{"text":"PR has no analyzable files: o/r/12, skipping describe"}\n'
            '{"text":"PR has no analyzable files: o/r/12, skipping review"}\n'
        )
        self.assertTrue(check_review_posted._BotLog(log).skipped)

    def test_skip_with_traceback_fails(self):
        log = (
            '{"text":"PR has no analyzable files: o/r/12, skipping review"}\n'
            '{"text":"Failed to process the command."}\n'
        )
        self.assertFalse(check_review_posted._BotLog(log).skipped)

    def test_skip_with_token_cap_fails(self):
        log = (
            '{"text":"PR has no analyzable files: o/r/12, skipping review"}\n'
            '{"text":"Tokens: 91000, total tokens over limit: 80000"}\n'
        )
        self.assertFalse(check_review_posted._BotLog(log).skipped)

    def test_no_log_does_not_pass(self):
        # no log means no evidence of a skip: the gate stays closed
        self.assertFalse(check_review_posted._BotLog("").skipped)

    def test_ordinary_log_does_not_pass(self):
        log = '{"text":"Reviewing PR: https://api.github.com/repos/o/r/pulls/12 ..."}\n'
        self.assertFalse(check_review_posted._BotLog(log).skipped)

    def test_a_subclass_states_its_own_markers(self):
        class OwnWords(check_review_posted._BotLog):
            SKIP_MARKERS = ("nothing here it can read",)

        self.assertTrue(OwnWords("nothing here it can read").skipped)
        self.assertFalse(
            check_review_posted._BotLog("nothing here it can read").skipped
        )


class BotCommitSkipTest(unittest.TestCase):
    """A synchronize pushed by an App is skipped by PR-Agent's default, and the
    round was never examined — so it must fail with the config key that turns
    the skip off, not read as a verdict or as an empty log."""

    LOG = (
        '{"text":"2026-12-05 21:27:30 | INFO | Skipping synchronize: bot commit detected"}\n'
    )

    def test_a_bot_commit_skip_is_not_a_verdict(self):
        self.assertFalse(check_review_posted._BotLog(self.LOG).skipped)

    def test_the_reason_names_the_config_key(self):
        reason = check_review_posted._BotLog(self.LOG).reason
        self.assertIn("push_trigger_ignore_bot_commits = false", reason)


class ReviewCoversTest(unittest.TestCase):
    def test_regular_guide_after_head_covers(self):
        c = comment("## PR Reviewer Guide 🔍\nHere are some observations")
        self.assertTrue(_covers([c], SHA, HEAD_AT))

    def test_persistent_guide_edited_after_head_covers(self):
        """The guide is edited in place on every run: `created_at` stays at its
        first date, and pr-agent's persistent-state read can fail so the edit
        carries no SHA footer. An edit after the head arrived is coverage."""
        c = comment(
            "## PR Reviewer Guide 🔍\nNo major issues detected",
            created_at=BEFORE_HEAD,
            updated_at=AFTER_HEAD,
        )
        self.assertTrue(_covers([c], SHA, HEAD_AT))

    def test_persistent_guide_untouched_since_before_head_does_not_cover(self):
        c = comment(
            "## PR Reviewer Guide 🔍\nSome older review",
            created_at=BEFORE_HEAD,
            updated_at=BEFORE_HEAD,
        )
        self.assertFalse(_covers([c], SHA, HEAD_AT))

    def test_incremental_guide_with_sha_covers(self):
        c = comment(
            f"## Incremental PR Reviewer Guide 🔍\nStarting from commit https://github.com/o/r/commit/{SHA}"
        )
        self.assertTrue(_covers([c], SHA, HEAD_AT))

    def test_incremental_guide_before_head_does_not_cover(self):
        # a review for an OLDER commit must not cover the new head
        c = comment(
            "## Incremental PR Reviewer Guide 🔍\nold review", created_at=BEFORE_HEAD
        )
        self.assertFalse(_covers([c], SHA, HEAD_AT))

    def test_bot_skip_after_head_covers(self):
        # the regression: an incremental review with no files changed posts a
        # skip instead of a guide — that skip is the reviewed verdict
        c = comment(
            "Incremental Review Skipped\nNo files were changed since the previous PR Review"
        )
        self.assertTrue(_covers([c], SHA, HEAD_AT))

    def test_bot_skip_before_head_does_not_cover(self):
        # a stale skip for an older commit must not cover a newer head
        c = comment("Incremental Review Skipped", created_at=BEFORE_HEAD)
        self.assertFalse(_covers([c], SHA, HEAD_AT))

    def test_non_bot_skip_does_not_cover(self):
        # only the bot's own skip verdict counts — a human comment with the
        # same prefix must not satisfy the gate
        c = comment("Incremental Review Skipped", user_type="User")
        self.assertFalse(_covers([c], SHA, HEAD_AT))

    def test_human_skip_covers(self):
        self.assertTrue(_covers([comment("/skip", user_type="User")], SHA, HEAD_AT))

    def test_an_unreadable_stamp_does_not_cover(self):
        """A stamp that is not a moment cannot be shown to be this run's."""
        c = comment("## PR Reviewer Guide 🔍\nhere", created_at="not-a-time", updated_at="")
        self.assertFalse(_covers([c], SHA, HEAD_AT))

    def test_an_offset_stamp_orders_by_moment_not_by_text(self):
        """14:30+02:00 is 12:30Z — BEFORE the head at 12:41Z, though as text it
        sorts after. Compared as a moment it does not cover; as strings it
        would have."""
        c = comment("## PR Reviewer Guide 🔍\nhere", created_at="2026-08-22T14:30:00+02:00",
                    updated_at="2026-08-22T14:30:00+02:00")
        self.assertFalse(_covers([c], SHA, HEAD_AT))

    def test_no_comments_does_not_cover(self):
        self.assertFalse(_covers([], SHA, HEAD_AT))

    def test_unrelated_comment_does_not_cover(self):
        c = comment("![Code Coverage](https://img.shields.io/badge/78%25-success)")
        self.assertFalse(_covers([c], SHA, HEAD_AT))


class IncrementalSignalsTest(unittest.TestCase):
    """What an incremental review publishes: findings as inline comments and no
    guide, and a log line when it examined the increment and found nothing to
    publish. Both are coverage; a merge of the base is neither, because it
    changes no file — the review before it still speaks for that head."""

    def test_an_inline_finding_from_a_machine_covers(self):
        inline = [comment("**Possible Issue** something in the diff")]
        self.assertTrue(check_review_posted._a_finding_posted(inline, HEAD_AT))

    def test_an_inline_comment_from_a_person_does_not_cover(self):
        inline = [comment("I think this is wrong", user_type="User")]
        self.assertFalse(check_review_posted._a_finding_posted(inline, HEAD_AT))

    def test_found_nothing_to_publish_is_a_verdict(self):
        log = '{"text":"Review output is not published: no major issues detected."}'
        self.assertTrue(check_review_posted._BotLog(log).nothing_to_publish)

    def test_a_changed_head_is_not_covered_by_an_earlier_review(self):
        calls = []

        def api(path):
            calls.append(path)
            return {"files": [{"filename": "x.py"}]}

        self.assertIsNone(
            check_review_posted._reviewed_since_unchanged(api, ["a" * 40], "b" * 40)
        )

    def test_an_unchanged_head_is_covered_by_an_earlier_review(self):
        self.assertEqual(
            check_review_posted._reviewed_since_unchanged(
                lambda path: {"files": []}, ["a" * 40], "b" * 40
            ),
            "a" * 40,
        )

    def test_a_compare_without_a_files_key_does_not_cover(self):
        """No `files` key says nothing about the two trees — only an explicit
        empty list does."""
        self.assertIsNone(
            check_review_posted._reviewed_since_unchanged(
                lambda path: {}, ["a" * 40], "b" * 40
            )
        )

    def test_a_compare_that_is_not_an_object_does_not_cover(self):
        """`null` is a legal JSON body and says nothing about the two trees."""
        self.assertIsNone(check_review_posted._reviewed_since_unchanged(lambda path: None, ["a" * 40], "b" * 40))

    def test_a_commit_is_never_its_own_ancestor(self):
        calls = []

        def api(path):
            calls.append(path)
            return {"files": []}

        self.assertIsNone(
            check_review_posted._reviewed_since_unchanged(api, ["a" * 40], "a" * 40)
        )
        self.assertEqual(calls, [])


class JobNameMatchesTest(unittest.TestCase):
    """A reusable workflow prefixes its job names with the workflow: the job
    called pr-review is listed as "review / pr-review". The log fetcher has to
    find it, or every failure falls back to a generic message."""

    def test_bare_name_matches(self):
        self.assertTrue(check_review_posted._job_name_matches("pr-review", "pr-review"))

    def test_prefixed_name_matches(self):
        self.assertTrue(
            check_review_posted._job_name_matches("review / pr-review", "pr-review")
        )

    def test_other_job_does_not_match(self):
        self.assertFalse(
            check_review_posted._job_name_matches("review / verify", "pr-review")
        )

    def test_prefix_is_not_a_wildcard(self):
        self.assertFalse(
            check_review_posted._job_name_matches("pr-review / extra", "pr-review")
        )


if __name__ == "__main__":
    unittest.main()
