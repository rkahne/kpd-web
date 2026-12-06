#!/usr/bin/env bash
# Build the site locally and install a new release on the server. Run from Git Bash:
#   deploy/deploy.sh <user>@<server> [ssh options...]
#   e.g. deploy/deploy.sh root@example.org -i ~/.ssh/mykey
# Deploys the committed HEAD (api/ + deploy/) and a fresh frontend build.
# Leaves nginx alone; run switch_nginx.sh once to put the app on the main domain.
set -euo pipefail

TARGET="${1:?usage: deploy/deploy.sh <user>@<server> [ssh options...]}"
shift
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ -n "$(git status --porcelain -- api deploy frontend)" ]; then
	echo "Uncommitted changes in api/, deploy/ or frontend/ - commit them first so the release matches a commit." >&2
	exit 1
fi

REL="$(date +%Y%m%d-%H%M%S)-$(git rev-parse --short HEAD)"
echo "== building frontend"
(cd frontend && npm ci --silent && npm run build >/dev/null)

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
mkdir "$STAGE/$REL"
git archive HEAD api deploy | tar -x -C "$STAGE/$REL"
cp -r frontend/build "$STAGE/$REL/frontend"
tar -czf "$STAGE/release.tgz" -C "$STAGE" "$REL"
echo "== uploading $REL ($(du -h "$STAGE/release.tgz" | cut -f1))"

ssh "$@" "$TARGET" "mkdir -p /opt/kpd-web/releases && tar -xzf - -C /opt/kpd-web/releases && bash /opt/kpd-web/releases/$REL/deploy/install.sh" < "$STAGE/release.tgz"
