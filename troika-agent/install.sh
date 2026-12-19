#!/usr/bin/env bash
# ============================================================
#  ТРОЙКА · Установщик на сервер (Ubuntu 22.04 / 24.04, Debian 12)
#  Запуск на сервере:  sudo bash install.sh
#  Скрипт спросит токен бота и настроит автозапуск 24/7.
# ============================================================
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SVC_NAME="troika"

bold() { echo -e "\033[1;33m$*\033[0m"; }

[ "$(id -u)" -eq 0 ] || { bold "Запустите от root: sudo bash install.sh"; exit 1; }

echo "=============================================="
echo "  Установка агента «Тройка»  →  $APP_DIR"
echo "=============================================="

# ---------- 1. Спрашиваем ключи (если ключи уже вшиты в config.json — просто жмите Enter) ----------
read -r -p "1/3. Токен бота от @BotFather (Enter = оставить вшитый): " BOT_TOKEN || true
read -r -p "2/3. Ваш Telegram ID (число; Enter = оставить вшитый): " ADMIN_ID || true
read -r -p "3/3. Канал продаж, например @moi_gaidy (Enter = зададите позже командой /setchannel): " TG_CHANNEL || true

# ---------- 2. Системные пакеты ----------
bold "==> Ставлю системные пакеты (python, шрифты)..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -y -qq
apt-get install -y -qq python3 python3-venv python3-pip fonts-dejavu-core >/dev/null

# swap для слабых VPS (чтобы pip не упал по памяти)
if ! swapon --show | grep -q . && [ ! -f /swapfile ]; then
  bold "==> Добавляю swap 1G (для стабильности)..."
  fallocate -l 1G /swapfile || dd if=/dev/zero of=/swapfile bs=1M count=1024
  chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

RAM_MB=$(free -m | awk '/^Mem:/{print $2}')
DISK_GB=$(df -m / | awk 'NR==2{print int($2/1024)}')
bold "==> Проверка сервера: памяти ${RAM_MB} МБ, диска ${DISK_GB} ГБ."
if [ "$RAM_MB" -lt 700 ]; then
  bold "    Память небольшая — это нормально: агент уместится (swap подключён)."
fi
if [ "$DISK_GB" -lt 8 ]; then
  bold "    ВНИМАНИЕ: диска мало (<8 ГБ) — следите за логами: journalctl --vacuum-size=100M"
fi

# ---------- 3. Python-окружение ----------
bold "==> Создаю окружение и ставлю зависимости..."
cd "$APP_DIR"
python3 -m venv venv
./venv/bin/pip install --quiet --upgrade pip
./venv/bin/pip install --quiet -r requirements.txt

# шрифты: если не едут вместе с проектом — линкуем системные
if [ ! -f assets/fonts/DejaVuSans.ttf ]; then
  mkdir -p assets/fonts
  ln -sf /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf assets/fonts/
  ln -sf /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf assets/fonts/
fi

# ---------- 4. Настройки в базу ----------
bold "==> Сохраняю настройки..."
./venv/bin/python - <<PY
import sys
sys.path.insert(0, "app")
import db
db.init_db()
db.set_setting("mock_mode", "0")
$( [ -n "${BOT_TOKEN}" ] && echo 'db.set_setting("tg_bot_token", "'"$BOT_TOKEN"'")'  || true )
$( [ -n "${ADMIN_ID}" ] && echo 'db.set_setting("admin_chat_id", "'"$ADMIN_ID"'")'  || true )
$( [ -n "${TG_CHANNEL}" ] && echo 'db.set_setting("tg_channel", "'"$TG_CHANNEL"'")'  || true )
db.log("Система", "Установка на сервер завершена (systemd, автозапуск).")
print("   настройки записаны")
PY

# ---------- 4b. Панель на 0.0.0.0 (чтобы приходил webhook оплаты) + PIN панели ----------
bold "==> Открываю панель наружу (0.0.0.0) и ставлю PIN..."
./venv/bin/python - <<PY
import sys, json, secrets
sys.path.insert(0, "app")
import db
db.init_db()
cfg = json.load(open("config.json", encoding="utf-8"))
cfg["host"] = "0.0.0.0"
json.dump(cfg, open("config.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
if not db.get_setting("dashboard_password"):
    pin = str(secrets.randbelow(900000) + 100000)
    db.set_setting("dashboard_password", pin)
    open("PANEL-PIN.txt", "w").write(f"Адрес панели: http://IP-СЕРВЕРА:8080\nPIN: {pin}\n")
    print(f"   PIN панели: {pin} (сохранён в PANEL-PIN.txt)")
PY
PUBLIC_IP=$(curl -s --max-time 10 https://ifconfig.me 2>/dev/null || echo "IP-СЕРВЕРА")
bold "==> Webhook для платёжки Prodamus:  http://${PUBLIC_IP}:8080/api/pay/prodamus"
bold "    (впишите этот адрес в личном кабинете Prodamus → Настройки → URL для уведомлений)"

# ---------- 5. Служба systemd ----------
bold "==> Настраиваю службу troika (автозапуск + автоперезапуск)..."
cat > /etc/systemd/system/${SVC_NAME}.service <<UNIT
[Unit]
Description=TROIKA - autonomous digital sales agent
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=${APP_DIR}
ExecStart=${APP_DIR}/venv/bin/python run.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable ${SVC_NAME} >/dev/null 2>&1
systemctl restart ${SVC_NAME}
sleep 4

# ---------- 6. Итог ----------
STATE="$(systemctl is-active ${SVC_NAME} || true)"
echo ""
echo "=============================================="
[ "$STATE" = "active" ] && echo -e "  \033[1;32mАГЕНТ ЗАПУЩЕН И РАБОТАЕТ 24/7\033[0m" || { echo "  Статус службы: $STATE — смотрите: journalctl -u troika -n 30"; }
echo "=============================================="
echo "  Панель (в браузере): http://${PUBLIC_IP}:8080"
echo "  PIN панели: см. файл PANEL-PIN.txt рядом с проектом"
echo "  Управление: личные сообщения вашему боту в Telegram"
echo "  (первый /start боту назначает вас админом пульта)"
echo ""
echo "  Полезные команды:"
echo "    systemctl status troika     — работает ли"
echo "    systemctl restart troika    — перезапустить"
echo "    journalctl -u troika -f     — смотреть лог вживую"
echo "=============================================="
