"""The context names a base branch requires before it merges."""

from __future__ import annotations

import json
import re
import subprocess

from tools.desk.errors import SourceUnknown
from tools.desk.github import Github

def _refused(result: subprocess.CompletedProcess[str]) -> bool:
    """True when GitHub refused because this repository cannot have protection.

    Both protection endpoints answer a private repo on the free plan with HTTP
    403 and "Upgrade to GitHub Pro". The status is the signal: it is GitHub's
    contract, while the sentence beside it may be reworded or localised. A 403
    for any other reason still means the required list cannot be read, and the
    caller treats an unreadable list as unknown.
    """
    said = (result.stderr or result.stdout).strip().splitlines()
    status = re.search(r"\(HTTP (\d+)\)\s*$", said[-1]) if said else None
    return result.returncode != 0 and status is not None and status.group(1) == "403"


class Contexts(Github):
    """Reads the required checks of one base branch."""

    _QUERY = (
        "query($o:String!,$n:String!,$b:String!){repository(owner:$o,name:$n){"
        "ref(qualifiedName:$b){branchProtectionRule{requiredStatusCheckContexts}}}}"
    )

    def required(self, base: str) -> list[str]:
        """Every required context name, sorted; ``SourceUnknown`` when either
        source cannot be read.

        Both sources are read: a partial list would drop a required check, so
        one unreadable source makes the whole answer unknown.
        """
        owner, _, name = self.repo.partition("/")
        reason = f"required contexts unreadable for origin/{base}"
        classic_result = self.gh_result(
            [
                "api", "graphql",
                "-f", f"query={self._QUERY}",
                "-f", f"o={owner}", "-f", f"n={name}", "-f", f"b=refs/heads/{base}",
            ]
        )
        rules_result = self.gh_result(
            ["api", f"repos/{self.repo}/rules/branches/{base}"]
        )
        classic_refused = _refused(classic_result)
        rules_refused = _refused(rules_result)
        if classic_refused and rules_refused:
            # This repository cannot have branch protection, so nothing is
            # required. Reading it as unknown would block every PR here forever.
            return []
        # One refused source contributes nothing; the other still answers.
        classic_text = "" if classic_refused else self._text(classic_result, reason)
        rules_text = "" if rules_refused else self._text(rules_result, reason)
        # A 404 here is not "no rules": the endpoint answers an empty array when
        # nothing applies, so any failure is an unreadable source. One unreadable
        # source makes the answer unknown, because a partial required list would
        # let a required check be missed.
        contexts: set[str] = set()
        try:
            protection = _json_body(classic_text, reason) if classic_text else {}
            if not isinstance(protection, dict):
                raise SourceUnknown(f"{reason}: not a JSON object")
            rule = (
                (protection.get("data") or {}).get("repository") or {}
            ).get("ref") or {}
            contexts.update(
                (rule.get("branchProtectionRule") or {}).get(
                    "requiredStatusCheckContexts"
                ) or []
            )
            rules = _json_body(rules_text, reason) if rules_text else []
            if not isinstance(rules, list):
                raise SourceUnknown(f"{reason}: not a JSON array")
            for entry in rules:
                if entry.get("type") != "required_status_checks":
                    continue
                for check in (entry.get("parameters") or {}).get(
                    "required_status_checks", []
                ):
                    contexts.add(check.get("context", ""))
        except (AttributeError, TypeError) as exc:
            raise SourceUnknown(reason) from exc
        return sorted(context for context in contexts if context)

    @staticmethod
    def _text(result: subprocess.CompletedProcess[str], reason: str) -> str:
        """A readable body, or ``SourceUnknown`` naming what GitHub said."""
        if result.returncode != 0:
            # The last line carries gh's status; the ones before it are context,
            # so this names the line that says why the read failed.
            said = (result.stderr or result.stdout).strip().splitlines()
            raise SourceUnknown(f"{reason}: {said[-1]}" if said else reason)
        return result.stdout


def _json_body(text: str, reason: str) -> object:
    """One response body, parsed.

    A blank body is not "nothing applies": `gh` exits zero with output when it
    has an answer, so a body we cannot parse in either direction is a source we
    could not read, and that makes the whole required list unknown.
    """
    if not text.strip():
        raise SourceUnknown(reason)
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise SourceUnknown(reason) from exc



