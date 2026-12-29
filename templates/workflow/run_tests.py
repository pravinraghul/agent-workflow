"""The one test command for this project. The Claude Code and Codex Stop hooks and the git pre-commit hook run it.

Set TEST_COMMAND to your command, for example "make test", "python -m pytest" or "robot tests/".
It runs in the project folder. Until you set it, this script fails on purpose, so the agent asks you for it.
"""
import subprocess
import sys
from pathlib import Path

TEST_COMMAND = ""

if not TEST_COMMAND:
    sys.exit("No test command yet: set TEST_COMMAND in .workflow/run_tests.py")
sys.exit(subprocess.call(TEST_COMMAND, shell=True, cwd=Path(__file__).resolve().parent.parent))
