"""Checks that a branch follows docs/PLAN.md. Standard library only.

It detects a broken rule, it can't prevent one: a branch could also edit this
file, which is why the reviewer checks the protected paths before a merge.
"""

import argparse
import re
import subprocess
import sys

PROTECTED = (
    ".github/", ".codex/", "scripts/ci/", "tests/acceptance/",
    "eval/questions.json", "docs/PLAN.md", "AGENTS.md",
)
STAGES_FILE = "docs/stages-done.txt"
STAGE_OF_BRANCH = {
    "repair": "1", "scrapping": "2", "eval": "3", "retriev": "4", "generation": "5",
    "guardrail": "6", "documents": "7", "api": "8", "report": "9",
}
REVIEWER_BRANCHES = ("setup", "main")
SECRETS = {
    "Google API key": r"AIza[0-9A-Za-z_\-]{35}",
    "OpenAI, Anthropic or DeepSeek key": r"\bsk-[A-Za-z0-9_\-]{20,}",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})",
    "Cloudflare token": r"\bcf[a-z]{2}_[A-Za-z0-9_\-]{30,}",
    "Private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "Filled-in key setting": r"(?im)^\s*[A-Z_]*(?:API_KEY|SECRET|TOKEN)\s*=\s*[\"']?[A-Za-z0-9_\-]{20,}",
}


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], capture_output=True, check=True)
    return done.stdout.decode("utf-8", errors="replace")


def changed(base: str, kinds: str) -> list[str]:
    out = git("diff", "--name-only", "--no-renames", "-z", f"--diff-filter={kinds}", f"{base}...HEAD")
    return [name for name in out.split("\0") if name]


def problems(base: str, branch: str) -> list[str]:
    found = []
    stage = STAGE_OF_BRANCH.get(branch)

    if branch not in REVIEWER_BRANCHES:
        if stage is None:
            found.append(f"{branch}: not a branch name from docs/PLAN.md")
        for path in changed(base, "ACMDT"):
            if path.startswith(PROTECTED):
                found.append(f"{path}: protected file changed")
        done = git("show", f"HEAD:{STAGES_FILE}").split()
        if stage and stage not in done:
            found.append(f"{STAGES_FILE}: stage {stage} is not listed, so its tests did not run")

    for path in changed(base, "ACMT"):
        name = path.rsplit("/", 1)[-1]
        if path.startswith("data/"):
            found.append(f"{path}: data files stay out of Git")
        if name.startswith(".env") and name != ".env.example":
            found.append(f"{path}: environment files stay out of Git")
        text = git("show", f"HEAD:{path}")
        for label, pattern in SECRETS.items():
            if re.search(pattern, text):
                found.append(f"{path}: looks like it contains a secret ({label})")
    return found


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--branch", required=True)
    args = parser.parse_args()
    found = problems(args.base, args.branch)
    for line in found:
        print(f"FAIL {line}")
    print("guard: failed" if found else "guard: ok")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
