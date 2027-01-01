#!/usr/bin/env bash
# Commit the built site to the gh-pages branch. Run after `catalog.py build`.
# Needs GH_TOKEN (Contents write), PAGES_REPO and SOURCE_VERSION.
set -euo pipefail
case "${GH_TOKEN:-}" in
  ''|'$('*) echo "GH_TOKEN is not set" >&2; exit 1 ;;
esac
# The token goes in through the environment, so it is not in a URL, argument or git config file.
export GIT_CONFIG_COUNT=1
export GIT_CONFIG_KEY_0=http.https://github.com/.extraheader
GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$GH_TOKEN" | base64 -w0)"
export GIT_CONFIG_VALUE_0
site="$(mktemp -d)"
git init -q "$site"
git -C "$site" remote add origin "$PAGES_REPO"
found="$(git -C "$site" ls-remote --heads origin gh-pages)"
if [ -n "$found" ]; then
  git -C "$site" fetch -q --depth 1 origin gh-pages
  git -C "$site" checkout -q -b gh-pages FETCH_HEAD
else
  git -C "$site" checkout -q --orphan gh-pages
fi
cp dist/index.html dist/catalog.json "$site/"
touch "$site/.nojekyll"
git -C "$site" add -A
git -C "$site" -c user.name="catalog-pipeline" -c user.email="catalog-pipeline@users.noreply.github.com" \
  commit -q --allow-empty -m "Publish site from $SOURCE_VERSION"
git -C "$site" push -q origin gh-pages
