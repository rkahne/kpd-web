#!/usr/bin/env bash
# Runs ON THE SERVER as root: put the new app on the main domain (replaces the Shiny proxy).
#   ssh <user>@<server> 'bash /opt/kpd-web/current/deploy/switch_nginx.sh'
# Backs up the current site config first and restores it if nginx rejects the new one.
set -euo pipefail

SITE=/etc/nginx/sites-available/kypoliticaldata.com
NEW=/opt/kpd-web/current/deploy/nginx-kypoliticaldata.com.conf
BAK=/root/nginx-kypoliticaldata.com.$(date +%Y%m%d-%H%M%S).bak

curl -fsS -o /dev/null http://127.0.0.1:8000/api/elections/years || { echo "API isn't running; deploy first." >&2; exit 1; }

cp -a "$SITE" "$BAK"
cp "$NEW" "$SITE"
if nginx -t 2>&1; then
	systemctl reload nginx
	echo "Switched: the new app is live at https://kypoliticaldata.com "
	echo "Old Shiny paths (/redistricting, /kyprimary22) now redirect to the home page."
	echo "Undo:  cp $BAK $SITE && systemctl reload nginx"
else
	cp "$BAK" "$SITE"
	echo "nginx rejected the new config; restored the old one (nothing changed)." >&2
	exit 1
fi
