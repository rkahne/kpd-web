#!/usr/bin/env bash
# Runs ON THE SERVER as root, from an unpacked release (deploy.sh calls it):
#   /opt/kpd-web/releases/<release>/deploy/install.sh
# Idempotent: the first run also does the one-time setup. Does NOT touch nginx
# (see switch_nginx.sh), so the public site is unaffected until you switch it.
set -euo pipefail

BASE=/opt/kpd-web
REL="$(cd "$(dirname "$0")/.." && pwd)"
echo "== installing release $(basename "$REL")"

# ---- one-time setup ---------------------------------------------------------------
id kpdweb &>/dev/null || useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin kpdweb
python3 -c "import ensurepip" 2>/dev/null || { apt-get update -qq && apt-get install -y -qq python3-venv; }

if [ ! -f /etc/kpd-web.env ]; then
	echo "== writing /etc/kpd-web.env (new session secret, stays on this server)"
	umask 027
	cat > /etc/kpd-web.env <<EOF
KPD_DATABASE_URL=postgresql:///kypolitics?host=/var/run/postgresql&user=kpdweb
KPD_SESSION_SECRET=$(openssl rand -hex 32)
KPD_COOKIE_SECURE=true
EOF
	chown root:kpdweb /etc/kpd-web.env
	chmod 640 /etc/kpd-web.env
	umask 022
fi

echo "== database role kpdweb"
sudo -u postgres psql -q -v ON_ERROR_STOP=1 < "$REL/deploy/db_role.sql"

# ---- this release ---------------------------------------------------------------
chown -R root:root "$REL"
chmod -R u=rwX,go=rX "$REL"

[ -x "$BASE/venv/bin/python" ] || python3 -m venv "$BASE/venv"
"$BASE/venv/bin/pip" install -q --disable-pip-version-check -r "$REL/api/requirements.txt"

install -m 644 "$REL/deploy/kpd-web.service" /etc/systemd/system/kpd-web.service
systemctl daemon-reload

PREV="$(readlink -f "$BASE/current" 2>/dev/null || true)"
ln -sfn "$REL" "$BASE/current.new" && mv -T "$BASE/current.new" "$BASE/current"
systemctl enable -q kpd-web
systemctl restart kpd-web

echo "== health check"
for _ in $(seq 1 30); do
	if curl -fsS -o /dev/null http://127.0.0.1:8000/api/elections/years; then
		echo "OK: API is up ($(basename "$REL"))"
		# keep the 3 newest releases
		ls -1dt "$BASE"/releases/*/ | tail -n +4 | xargs -r rm -rf
		exit 0
	fi
	sleep 1
done

echo "!! API did not come up; last log lines:"
journalctl -u kpd-web -n 40 --no-pager || true
if [ -n "$PREV" ] && [ -d "$PREV" ] && [ "$PREV" != "$REL" ]; then
	echo "!! rolling back to $(basename "$PREV")"
	ln -sfn "$PREV" "$BASE/current.new" && mv -T "$BASE/current.new" "$BASE/current"
	systemctl restart kpd-web
fi
exit 1
