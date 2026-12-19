#!/bin/sh
# Runs every check the project has and prints one line per check:
#   the C# build, the xUnit tests, Godot's import, VerifyData and every tools/*Smoke.tscn (each must exit 0 and
#   print VERIFY OK), then ShutdownSmoke three times, plain and with -- --late (it can only fail by the process dying).
#
# usage: sh tools/check.sh [LOGDIR]      (from any folder: it checks the checkout it lives in)
#
# GODOT is the console build of Godot 4.8 .NET. If it is unset, the script tries the original dev machine's copy,
# then `godot` on PATH. Full logs go to LOGDIR (default: saganrpg-checks in the temp folder).
# Exit status: 0 if every check passed, 1 if any failed, 2 if it could not start.
#
# On Windows, run it in a worktree, not the main checkout: Godot's import makes git see hundreds of .import files
# as modified there (see "Gotchas" in CLAUDE.md).
set -u
cd "$(dirname "$0")/.." || exit 2

if [ -z "${GODOT:-}" ]; then
  for g in /d/dev/Godot_v4.8-stable_mono_win64/Godot_v4.8-stable_mono_win64_console.exe "$(command -v godot 2>/dev/null)"; do
    if [ -n "$g" ] && [ -x "$g" ]; then GODOT=$g; break; fi
  done
fi
[ -n "${GODOT:-}" ] || { echo "Set GODOT to the console build of Godot 4.8 .NET."; exit 2; }
LOG=${1:-${TMPDIR:-/tmp}/saganrpg-checks}
mkdir -p "$LOG" || exit 2

# run NAME SECONDS COMMAND...: COMMAND's output goes to LOG/NAME.log; returns its exit status
run() {
  name=$1; secs=$2; shift 2
  if command -v timeout >/dev/null 2>&1; then timeout "$secs" "$@" > "$LOG/$name.log" 2>&1
  else "$@" > "$LOG/$name.log" 2>&1; fi
}

fail=0
run build 900 dotnet build Saganrpg.csproj; e=$?
echo "build: exit $e"
[ $e -eq 0 ] || fail=1

run tests 900 dotnet test tests; e=$?
echo "unit tests: exit $e | $(grep -E 'Passed!|Failed!' "$LOG/tests.log" | tail -1 | sed 's/^ *//')"
[ $e -eq 0 ] || fail=1

run import 1800 "$GODOT" --headless --path . --import; e=$?
echo "import: exit $e"
[ $e -eq 0 ] || fail=1

for scene in tools/VerifyData.tscn tools/*Smoke.tscn; do
  s=$(basename "$scene" .tscn)
  [ "$s" = ShutdownSmoke ] && continue
  run "$s" 900 "$GODOT" --headless --path . "res://tools/$s.tscn"; e=$?
  ok=$(grep -c 'VERIFY OK' "$LOG/$s.log")
  echo "$s: exit $e, VERIFY OK x$ok"
  if [ $e -ne 0 ] || [ "$ok" -lt 1 ]; then fail=1; fi
done

for i in 1 2 3; do
  run "ShutdownSmoke$i" 120 "$GODOT" --headless --path . res://tools/ShutdownSmoke.tscn; a=$?
  run "ShutdownSmokeLate$i" 120 "$GODOT" --headless --path . res://tools/ShutdownSmoke.tscn -- --late; b=$?
  echo "ShutdownSmoke run $i: exit $a, with --late: exit $b"
  if [ $a -ne 0 ] || [ $b -ne 0 ]; then fail=1; fi
done

echo "logs: $LOG"
if git status --porcelain 2>/dev/null | grep -q '\.import$'; then
  echo "note: git now sees .import files as modified (see \"Gotchas\" in CLAUDE.md)"
fi
if [ $fail -eq 0 ]; then echo "ALL CHECKS PASSED"; else echo "SOME CHECKS FAILED"; fi
exit $fail
