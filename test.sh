#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d "$PWD/.test.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT
export V6_ROOT="$tmp" DEMO_DIR="$tmp/demo"
export CONFIRM_CHANGE=false KEEP=3
job() { ACTION="$1" bash job.sh; }
job init
CLIENT_NAME=Анна job add
CLIENT_NAME=Борис job add
before=$(job show)
export VERSION_ID
VERSION_ID=$(job backup)
job list
job verify
if job clear; then exit 1; fi
CONFIRM_CHANGE=true job clear
[[ $(job show) == 'Строк: 0' ]]
CONFIRM_CHANGE=true job restore
[[ $(job show) == "$before" ]]
if VERSION_ID=backup_20000101T000000_000000Z CONFIRM_CHANGE=true job restore; then exit 1; fi
[[ $(job show) == "$before" ]]
if KEEP=0 job backup; then exit 1; fi
job demo
[[ $(job show) == "$before" ]]
echo 'Проверка операций job.sh пройдена'
