#!/usr/bin/env bash
# Startet die News-Produktion entkoppelt von der aufrufenden Shell (nohup) – für geplante Läufe, die länger als
# ein einzelner Befehl dauern dürfen (Bash-Zeitlimit 10 min). Kehrt sofort zurück.
#
#   tools/produktion.sh [--trocken] [--max N] [--format pc_check|creator_news]
#
# Log: output/logs/produktion.log (wird bei jedem Start geleert). Letzte Zeile am Ende immer: "EXIT <code>".
# Warten (im Vordergrund, so oft wiederholen, bis EXIT im Log steht):
#   timeout 590 bash -c 'until grep -q "^EXIT" output/logs/produktion.log; do sleep 20; done'; tail -25 output/logs/produktion.log
set -u
cd "$(dirname "$0")/.."
LOG="output/logs/produktion.log"
PIDF="output/logs/produktion.pid"
mkdir -p output/logs
if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; then
  echo "Produktion läuft bereits (PID $(cat "$PIDF")) – kein zweiter Start. Log: $LOG"
  exit 0
fi
: > "$LOG"
nohup bash -c '
  bin/clip-arena-news produktion "$@"
  echo "EXIT $?"
' produktion "$@" >> "$LOG" 2>&1 < /dev/null &
echo $! > "$PIDF"
echo "Produktion gestartet (PID $!). Log: $LOG"
