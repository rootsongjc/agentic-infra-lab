#!/usr/bin/env bash
# Publish the PUBLIC build of the documentation site to Cloudflare Pages, by hand, with
# the wrangler login of this machine. `make docs-publish` runs it. website/README.md.
#
# What is published is a commit of main (origin/main unless DOCS_PUBLISH_REF names an
# earlier one), never the working tree: it is checked out into .out/publish-src and
# built there. The built site is searched (website/check_site.py) before anything is
# uploaded, and the live site is searched again afterwards. There is no way to publish
# the internal build with this script. DOCS_PUBLISH_DRY_RUN=yes stops before the upload.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

PROJECT="${DOCS_PAGES_PROJECT:-agentic-infra-lab}"
SITE_URL="${DOCS_SITE_URL:-https://agentic-infra-lab.jimmysong.io/}"
PAGES_URL="${DOCS_PAGES_URL:-https://agentic-infra-lab.pages.dev/}"
REF="${DOCS_PUBLISH_REF:-origin/main}"

git fetch --quiet origin main
sha="$(git rev-parse --verify --quiet "$REF^{commit}")" || { echo "error: no commit $REF" >&2; exit 2; }
if ! git merge-base --is-ancestor "$sha" origin/main; then
  echo "error: $REF ($sha) is not on main; only commits of main are published" >&2; exit 2
fi

src=.out/publish-src
if [ -e "$src/.git" ]; then
  # Whatever was left there, tracked or not, is thrown away (the git-ignored .out stays).
  git -C "$src" checkout --quiet --force --detach "$sha"
  git -C "$src" clean --quiet -fd
else
  mkdir -p .out
  git worktree add --quiet --detach "$src" "$sha"
fi
if [ "$(git -C "$src" rev-parse HEAD)" != "$sha" ] || [ -n "$(git -C "$src" status --porcelain)" ]; then
  echo "error: $src is not a clean checkout of $sha" >&2; exit 1
fi

echo "== building the public site from main at ${sha:0:7}"
rm -rf "$src/.out/site"
DOCS_SITE_URL="$SITE_URL" make -C "$src" --no-print-directory docs DOCS_AUDIENCE=public

echo "== searching the built site before the upload"
check=("$src/.out/docs-venv/bin/python" website/check_site.py "$src/.out/site" --rules "$src/website/public.yml")
"${check[@]}"

if [ "${DOCS_PUBLISH_DRY_RUN:-no}" = "yes" ]; then
  echo "dry run: nothing uploaded; main at $sha would be published"; exit 0
fi

echo "== uploading to the Pages project $PROJECT"
if command -v wrangler >/dev/null 2>&1; then wrangler=(wrangler); else wrangler=(npx --yes wrangler@4.169.1); fi
"${wrangler[@]}" pages deploy "$src/.out/site" --project-name="$PROJECT" --branch=main \
  --commit-hash="$sha" --commit-message="docs: main at ${sha:0:7}" --commit-dirty=true

# The production addresses take some seconds to serve the new deployment, the custom
# domain longer than the pages.dev one. Each try is bounded (check_site.py) and shown.
echo "== searching the live site"
live=(--live "$PAGES_URL")
[ "${DOCS_CHECK_SITE_URL:-yes}" = "yes" ] && live+=(--live "$SITE_URL")
tries=5
for attempt in $(seq 1 $tries); do
  sleep 15
  echo "-- try $attempt of $tries"
  if "${check[@]}" "${live[@]}" --time-limit 120; then
    echo "published: main at $sha"; exit 0
  fi
done
echo "error: after $tries tries the live site is not what was built: see the pages and the" >&2
echo "       differences above. An old deployment still being served shows as a page of another" >&2
echo "       size; something added on the way shows in the first differing bytes." >&2
exit 1
