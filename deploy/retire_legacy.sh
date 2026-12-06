#!/usr/bin/env bash
# Runs ON THE SERVER as root, after switch_nginx.sh. Retires what the new app replaced:
# Shiny Server + every Shiny app, RStudio Server, and the unreachable precinct-finder
# Flask app. R itself stays (for running scripts over SSH). Database roles are untouched.
#
#   retire_legacy.sh archive   # tar everything up in /root (copy it to your PC)
#   retire_legacy.sh remove    # then remove; refuses without the archive
set -euo pipefail

ARCHIVE=/root/legacy-apps-archive.tgz
SITE=/etc/nginx/sites-available/kypoliticaldata.com

case "${1:-}" in
archive)
	paths=()
	for p in /srv/shiny-server /etc/shiny-server /var/log/shiny-server /home/shiny \
		/opt/precinct-finder /etc/systemd/system/precinct-finder.service \
		/etc/nginx/sites-available/precinct-finder /etc/rstudio; do
		[ -e "$p" ] && paths+=("$p")
	done
	tar -czf "$ARCHIVE" --exclude='*/venv' --exclude='__pycache__' --exclude='home/shiny/R' "${paths[@]}"
	echo "Archived ${#paths[@]} locations to $ARCHIVE ($(du -h "$ARCHIVE" | cut -f1)):"
	tar -tzf "$ARCHIVE" | cut -d/ -f1-3 | sort -u | sed 's/^/  /'
	echo "Copy it to your PC, then run: retire_legacy.sh remove"
	;;
remove)
	[ -s "$ARCHIVE" ] || { echo "No archive at $ARCHIVE; run 'retire_legacy.sh archive' first." >&2; exit 1; }
	if grep -q 3838 "$SITE"; then
		echo "nginx still sends traffic to Shiny; run switch_nginx.sh first." >&2; exit 1
	fi
	systemctl is-active -q kpd-web || { echo "kpd-web isn't running; deploy first." >&2; exit 1; }

	echo "== memory before"; free -m | sed -n 1,3p

	echo "== stopping services"
	for s in shiny-server rstudio-server precinct-finder; do
		systemctl disable --now "$s" 2>/dev/null && echo "  stopped $s" || true
	done

	echo "== removing packages (R stays)"
	for pkg in shiny-server rstudio-server; do
		if dpkg -s "$pkg" &>/dev/null; then
			apt-get purge -y -qq "$pkg" >/dev/null
			echo "  purged $pkg"
		fi
	done

	echo "== removing files"
	rm -f /etc/systemd/system/precinct-finder.service
	systemctl daemon-reload
	rm -rf /srv/shiny-server /etc/shiny-server /var/log/shiny-server /opt/shiny-server \
		/opt/precinct-finder /etc/rstudio /var/lib/rstudio-server
	rm -f /etc/nginx/sites-enabled/precinct-finder /etc/nginx/sites-available/precinct-finder
	if nginx -t 2>/dev/null; then systemctl reload nginx; else echo "!! nginx -t failed; check: nginx -t" >&2; fi

	if id shiny &>/dev/null; then
		pkill -u shiny 2>/dev/null || true
		userdel -r shiny 2>/dev/null && echo "  removed OS user shiny" || true
	fi

	echo "== firewall: closing 3838 (Shiny) and 8787 (RStudio)"
	ufw --force delete allow 3838/tcp >/dev/null 2>&1 || true
	ufw --force delete allow 8787/tcp >/dev/null 2>&1 || true

	# Database logins are left alone on purpose: role changes replicate to the home
	# server, whose kypoldat.com may still use the "shiny" / "shiny_app" logins.

	echo "== left over (not removed automatically):"
	apt-get -s autoremove 2>/dev/null | grep '^Remv' | sed 's/^/  /' || true
	echo "== memory after"; free -m | sed -n 1,3p
	ufw status | sed 's/^/  /'
	echo "Done. The archive stays at $ARCHIVE until you delete it."
	;;
*)
	echo "usage: $0 archive|remove" >&2; exit 2 ;;
esac
