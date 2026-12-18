#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
action=${ACTION:-demo}
version=${VERSION_ID:-}
keep=${KEEP:-5}
[[ $keep =~ ^[1-9][0-9]{0,2}$ ]] || { echo 'KEEP должен быть от 1 до 999'; exit 2; }
export KEEP="$keep"
db() { python3 db.py "$@"; }
case "$action" in
  demo) exec bash demo.sh ;;
  init) db init ;;
  add) [[ -n ${CLIENT_NAME:-} ]] || exit 2
       db add -- "$CLIENT_NAME" ;;
  backup) db backup ;;
  list) db list ;;
  show) db show ;;
  verify) db verify -- "$version" ;;
  clear|restore)
    [[ ${CONFIRM_CHANGE:-false} == true ]] || { echo 'Требуется CONFIRM_CHANGE'; exit 2; }
    if [[ $action == restore ]]; then
      db restore -- "$version"
    else
      db clear --confirm
    fi ;;
  *) echo 'Неизвестная операция'; exit 2 ;;
esac
