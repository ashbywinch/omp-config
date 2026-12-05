#!/usr/bin/env python3
"""Print every section of a PR-Agent review body.

A review comment carries findings in three places: the security table, the
focus-area `<details>`, and the compliance lines below the table. Counting
`<details>` misses two of the three, so this prints each section whole.

Usage: python parse_review.py <body-file>
"""

from __future__ import annotations

import re
import sys


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[-1])
        return 2
    body = open(argv[1], encoding="utf-8").read()
    security = re.search(r"🔒.*?</td>", body, re.DOTALL)
    print("security:", security.group(0) if security is not None else "none")
    for index, title in enumerate(re.findall(r"<details><summary>(.*?)</summary>", body), start=1):
        print(f"finding {index}: {title}")
    for line in re.findall(r"Compliance:.*?<br>(.*?)(?=\n|$)", body):
        print("compliance:", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
