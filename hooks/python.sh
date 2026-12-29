#!/bin/sh
# Run a hook script with Python 3.9 or later: python3 on Linux and macOS, python or the py launcher on Windows,
# where python3 is often only the Microsoft Store placeholder. Stdin goes to the hook script unchanged.
#
#   sh python.sh <script.py> [args]
for py in python3 python; do
  if "$py" -c 'import sys; sys.exit(sys.version_info < (3, 9))' </dev/null >/dev/null 2>&1; then
    exec "$py" "$@"
  fi
done
if py -3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' </dev/null >/dev/null 2>&1; then
  exec py -3 "$@"
fi
echo "agent-workflow: the hooks need Python 3.9 or later, and none was found (tried python3, python and py -3)." >&2
exit 1
