#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
runs=${DEMO_DIR:-"$PWD/demo-runs"}
mkdir -p "$runs"
export V6_ROOT
V6_ROOT=$(mktemp -d "$runs/run.XXXXXXXX")
export KEEP=3
db() { python3 db.py "$@"; }
echo "Тестовый каталог: $V6_ROOT"
echo "1. Добавляем клиентов и сохраняем первую версию"
db init
db add Анна
db add Борис
before=$(db show)
echo "$before"
first=$(db backup)
db verify "$first"
db add Вера
second=$(db backup)
db list
echo "2. Имитируем потерю всех строк"
db clear --confirm
db show
[[ $(db show) == 'Строк: 0' ]]
echo "3. Восстанавливаем именно первую версию"
db restore "$first"
db show
[[ $(db show) == "$before" ]]
echo "4. Повреждаем вторую копию, проверяем защиту рабочей базы"
printf 'damage' >> "$V6_ROOT/backups/$second/app.sqlite"
if db restore "$second"; then echo "Повреждение не обнаружено"; exit 1; fi
[[ $(db show) == "$before" ]]
echo "Отказ ожидаемый. Данные не изменились."
echo "5. Повторяем восстановление и проверяем ротацию"
db restore "$first"
[[ $(db show) == "$before" ]]
for i in 1 2 3; do db backup >/dev/null; done
db list
[[ $(db list | wc -l) -eq 3 ]]
[[ ! -e "$V6_ROOT/backups/$first" && ! -e "$V6_ROOT/backups/$second" ]]
for version in $(db list); do db verify "$version" >/dev/null; done
echo "Все проверки пройдены"
