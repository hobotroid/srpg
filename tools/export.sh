#!/bin/sh
# Exports a debug build of the game for the user to play (the "Windows" preset in export_presets.cfg), then runs
# it headless for 600 frames to check that it starts.
#
# usage: sh tools/export.sh [EXE]        (default: build/windows/Saganrpg.exe in this checkout)
#
# From a worktree, pass the main checkout's build/windows/Saganrpg.exe: that is where the user looks for it.
# It is a debug build so the debug keys (D and the rest) work. GODOT as in tools/check.sh. It needs Godot's
# 4.8 .NET export templates, and no Saganrpg.exe running from that folder (Windows keeps its files open).
set -u
EXE=
if [ $# -ge 1 ]; then
  EXE=$1
  case $EXE in /* | [A-Za-z]:*) ;; *) EXE="$PWD/$EXE" ;; esac
fi
cd "$(dirname "$0")/.." || exit 2
[ -n "$EXE" ] || EXE="$PWD/build/windows/Saganrpg.exe"

if [ -z "${GODOT:-}" ]; then
  for g in /d/dev/Godot_v4.8-stable_mono_win64/Godot_v4.8-stable_mono_win64_console.exe "$(command -v godot 2>/dev/null)"; do
    if [ -n "$g" ] && [ -x "$g" ]; then GODOT=$g; break; fi
  done
fi
[ -n "${GODOT:-}" ] || { echo "Set GODOT to the console build of Godot 4.8 .NET."; exit 2; }

DIR=$(dirname "$EXE"); STEM=$(basename "$EXE" .exe)
LOG=${TMPDIR:-/tmp}/saganrpg-export
mkdir -p "$DIR" "$LOG" || exit 2
# Only the files an export writes, so a wrong EXE can't take anything else with it.
rm -rf "$DIR/$STEM.exe" "$DIR/$STEM.pck" "$DIR/$STEM.console.exe" "$DIR/data_${STEM}_windows_x86_64"

"$GODOT" --headless --path . --import > "$LOG/import.log" 2>&1
"$GODOT" --headless --path . --export-debug "Windows" "$EXE" > "$LOG/export.log" 2>&1; e=$?
if [ $e -ne 0 ] || [ ! -f "$EXE" ]; then echo "export failed (exit $e): see $LOG/export.log"; exit 1; fi
echo "exported: $EXE"

"$EXE" --headless --quit-after 600 > "$LOG/smoke.log" 2>&1; e=$?
echo "smoke run: exit $e, $(grep -c 'ERROR' "$LOG/smoke.log") ERROR lines (one 'resources still in use at exit' is a known, older warning)"
grep 'ERROR' "$LOG/smoke.log" | grep -v 'resources still in use at exit' | head -5
exit $e
