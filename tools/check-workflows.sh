#!/bin/sh
# Fail when .github/ is in a state GitHub will reject or silently ignore.
#
# Two failures this catches before a pull request is ever opened:
#
#   1. A non-workflow file inside .github/workflows/. GitHub parses EVERY file
#      there as a workflow, so `.github/workflows/dependabot.yml` (a dependabot
#      config, which has no `on:`/`jobs:`) makes every push create a run that
#      dies with "workflow file issue". dependabot configs belong in .github/.
#
#   2. A scaffold placeholder left in a live workflow or .pr_agent.toml. An
#      expression like `${{ secrets.<PROJECT>_API_KEY }}` is a PARSE error, not
#      an empty-secret error: GitHub creates no check run at all, so the pull
#      request still looks green while the review bot silently never runs, and
#      the missing secret is never reported. Filling in the key is a checklist
#      step; this gate makes forgetting it impossible to miss.
#
# Usage: check-workflows.sh [root]   (default: this repository's root)
#        check-workflows.sh --warn  (report, exit 0 — for `make setup`)
set -eu
warn=0
if [ "${1:-}" = "--warn" ]; then
    warn=1
    shift
fi
root=${1:-$(git rev-parse --show-toplevel)}
cd "$root"

fail() {
    if [ "$warn" -eq 1 ]; then
        echo "warning: $*" >&2
        return 0
    fi
    echo "ERROR: $*" >&2
    return 0
}

status=0

# 1. Every file in .github/workflows/ must be a workflow.
for file in .github/workflows/*; do
    [ -f "$file" ] || continue
    case "$file" in
        *.yml | *.yaml) ;;
        *)
            fail "$file: not a workflow file — only .yml files belong in .github/workflows/"
            status=1
            continue
            ;;
    esac
    if ! grep -qE '^on:' "$file" || ! grep -qE '^jobs:' "$file"; then
        fail "$file: no top-level 'on:' and 'jobs:' — GitHub parses this file as a workflow and every push fails with 'workflow file issue'. A dependabot config belongs in .github/dependabot.yml."
        status=1
    fi
done

# 2. No scaffold placeholders left in the files GitHub reads.
#    <PROJECT> and <project-name> name the repo/secret; {ACCOUNT_ID} and
#    {GATEWAY} the Cloudflare AI Gateway; <owner>/<name>/<app-id> the
#    auto-merge app in pr-automerge.yml.
placeholders='<PROJECT>|<project-name>|\{ACCOUNT_ID\}|\{GATEWAY\}|<owner>|<name>|<app-id>'
# A comment may NAME a placeholder (the scaffold's own "CHANGE: ..." guidance
# does); only a value that GitHub reads can break, so comments are skipped.
matches=$(grep -rInE "$placeholders" .github/workflows .github/dependabot.yml .pr_agent.toml 2>/dev/null \
    | awk '{ line = $0; sub(/^[^:]+:[0-9]+:/, "", line); if (line !~ /^[[:space:]]*#/) print }' || true)
if [ -n "$matches" ]; then
    printf '%s\n' "$matches" | sed 's#^#  #' >&2
    fail "the scaffold placeholders above are still unfilled. Replace <PROJECT>/<project-name> with the repo name, {ACCOUNT_ID}/{GATEWAY} with the Cloudflare AI Gateway coordinates, and <owner>/<name>/<app-id> with the auto-merge app — then set the gateway secret: gh secret set CLOUDFLARE_AIGATEWAY_TOKEN"
    status=1
fi

[ "$warn" -eq 1 ] && exit 0
exit "$status"
