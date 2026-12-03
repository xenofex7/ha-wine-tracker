#!/usr/bin/env bash
set -euo pipefail

# ─────────────────────────────────────────────────────────
# deploy.sh - Automated release pipeline for Wine Tracker
#
# Usage:
#   ./scripts/deploy.sh v1.8.0
#   ./scripts/deploy.sh v2.0.0
#
# Steps:
#   1. Validate version argument (must be semver: vX.Y.Z)
#   2. Check for clean working tree
#   3. Run all tests (pytest)
#   4. Update version in 8 files (incl. docs/llms.txt, docs/sitemap.xml)
#   5. Read CHANGELOG entry (must be written manually beforehand)
#   6. Commit version bump + changelog
#   7. Create git tag
#   8. Push commit + tag to origin
#   9. Create GitHub Release (triggers Docker/GHCR build)
# ─────────────────────────────────────────────────────────

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

info()  { echo -e "${CYAN}[INFO]${NC}  $*"; }
ok()    { echo -e "${GREEN}[OK]${NC}    $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*" >&2; exit 1; }

# Project root (one level up from scripts/)
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

# ── 1. Validate version argument ──────────────────────────
VERSION="${1:-}"
if [[ -z "$VERSION" ]]; then
  error "Usage: ./scripts/deploy.sh v1.8.0"
fi

# Strip leading 'v' for file updates, keep it for git tag
if [[ "$VERSION" =~ ^v?([0-9]+\.[0-9]+\.[0-9]+)$ ]]; then
  SEMVER="${BASH_REMATCH[1]}"
  TAG="v${SEMVER}"
else
  error "Invalid version format: $VERSION (expected vX.Y.Z)"
fi

CURRENT_VERSION=$(sed -n 's/^version: "\([0-9]*\.[0-9]*\.[0-9]*\)"/\1/p' wine-tracker/config.yaml)
info "Current version: ${CURRENT_VERSION}"
info "New version:     ${SEMVER} (tag: ${TAG})"
echo ""

# ── 2. Check working tree ─────────────────────────────────
if [[ -n "$(git status --porcelain)" ]]; then
  error "Working tree is not clean. Commit or stash your changes first."
fi

BRANCH=$(git branch --show-current)
if [[ "$BRANCH" != "main" ]]; then
  warn "You are on branch '${BRANCH}', not 'main'. Continue? (y/N)"
  read -r CONFIRM
  [[ "$CONFIRM" =~ ^[yY]$ ]] || exit 0
fi

ok "Working tree is clean (branch: ${BRANCH})"

if command -v gitleaks > /dev/null; then
  info "Scanning git history for secrets..."
  gitleaks git --redact --no-banner --verbose .
  ok "No secrets found"
else
  warn "gitleaks not installed (brew install gitleaks) - skipping secret scan"
fi

# ── 3. Run tests ──────────────────────────────────────────
info "Running tests..."
.venv/bin/python -m pytest wine-tracker/tests/ -v
ok "All tests passed"

# ── 4. Update version in 8 files ──────────────────────────
info "Updating version to ${SEMVER} in all files..."

# 4a. wine-tracker/config.yaml - version: "X.Y.Z"
sed -i '' "s/^version: \"${CURRENT_VERSION}\"/version: \"${SEMVER}\"/" wine-tracker/config.yaml
ok "wine-tracker/config.yaml updated"

# 4b. wine-tracker/app/app.py - APP_VERSION = "X.Y.Z"
sed -i '' "s/APP_VERSION = \"${CURRENT_VERSION}\"/APP_VERSION = \"${SEMVER}\"/" wine-tracker/app/app.py
ok "wine-tracker/app/app.py updated"

# 4c. wine-tracker/tests/test_routes.py - assert "vX.Y.Z"
sed -i '' "s/\"v${CURRENT_VERSION}\"/\"v${SEMVER}\"/" wine-tracker/tests/test_routes.py
ok "wine-tracker/tests/test_routes.py updated"

# 4d. README.md - version badge
sed -i '' "s/version-v${CURRENT_VERSION}-blue/version-v${SEMVER}-blue/" README.md
ok "README.md updated"

# 4e. wine-tracker/README.md - version badge
sed -i '' "s/version-v${CURRENT_VERSION}-blue/version-v${SEMVER}-blue/" wine-tracker/README.md
ok "wine-tracker/README.md updated"

# 4f. wine-tracker/DOCS.md - version badge
sed -i '' "s/version-v${CURRENT_VERSION}-blue/version-v${SEMVER}-blue/" wine-tracker/DOCS.md
ok "wine-tracker/DOCS.md updated"

# 4g. docs/llms.txt - bump only the "Current version" pointer line. Do NOT
# blanket-replace the version string: the file's version-history section lists
# past releases (e.g. "v1.10.0"), and a global sed would mislabel those.
# Content regeneration is deferred (post-release) because the claude --print
# CLI call tends to hang or require auth prompts that break non-interactive deploys.
if [[ -f "docs/llms.txt" ]]; then
  sed -i '' "s/^Current version: \*\*v${CURRENT_VERSION}\*\*/Current version: **v${SEMVER}**/" docs/llms.txt
  ok "docs/llms.txt current-version pointer bumped to ${SEMVER} (content regen deferred to post-release)"
fi

# 4h. docs/sitemap.xml - stamp the release date as lastmod
if [[ -f "docs/sitemap.xml" ]]; then
  sed -i '' "s|<lastmod>[0-9-]*</lastmod>|<lastmod>$(date +%F)</lastmod>|" docs/sitemap.xml
  ok "docs/sitemap.xml lastmod stamped with today's date"
fi

# 4i. Pinned image tags in the docs and compose examples
for f in README.md docker/docker-compose.yml docs/index.html docs/llms.txt; do
  if [[ -f "$f" ]]; then
    sed -i '' "s|wine-tracker:${CURRENT_VERSION}|wine-tracker:${SEMVER}|g" "$f"
  fi
done
ok "pinned image tags bumped to ${SEMVER}"

# ── 5. Read CHANGELOG entry ───────────────────────────────
# We no longer auto-generate the changelog via claude --print (hangs in
# practice). Instead the caller must have written a `## X.Y.Z` section into
# CHANGELOG.md manually before running this script.
info "Reading changelog entry for ${SEMVER} from CHANGELOG.md..."

CHANGELOG_ENTRY=$(awk -v ver="## ${SEMVER}" '
  $0 == ver { found=1; print; next }
  found && /^## [0-9]/ { exit }
  found { print }
' CHANGELOG.md)

if [[ -z "$CHANGELOG_ENTRY" ]]; then
  error "No '## ${SEMVER}' section found in CHANGELOG.md. Add it manually before running deploy."
fi

# ── 5a. Completeness sanity check ────────────────────────
# Count commits since the previous tag and compare to the number of bullet
# points in the changelog section. This catches the common failure mode where
# the changelog only lists commits from the current terminal session but
# ignores earlier commits that already landed on main. If the two numbers are
# wildly different we refuse to deploy with a loud, specific error.
PREV_TAG=$(git describe --tags --abbrev=0 2>/dev/null || echo "")
if [[ -n "$PREV_TAG" ]]; then
  COMMIT_COUNT=$(git log "${PREV_TAG}..HEAD" --oneline --no-merges \
    --invert-grep --grep='^Release v' --grep='^Prepare v.* release' \
    2>/dev/null | wc -l | tr -d ' ')
  BULLET_COUNT=$(echo "$CHANGELOG_ENTRY" | grep -c '^- ' || true)

  echo ""
  echo -e "${CYAN}── Completeness check ───────────────────${NC}"
  info "Commits since ${PREV_TAG} (excluding release commits): ${COMMIT_COUNT}"
  info "Bullet points in CHANGELOG ## ${SEMVER}:              ${BULLET_COUNT}"
  echo ""

  if [[ "$COMMIT_COUNT" -gt 0 ]]; then
    info "Commits that will ship in ${TAG}:"
    git log "${PREV_TAG}..HEAD" --oneline --no-merges \
      --invert-grep --grep='^Release v' --grep='^Prepare v.* release' \
      2>/dev/null | sed 's/^/    /'
    echo ""

    # Guard: a bullet-to-commit ratio below 0.4 is very likely an incomplete
    # changelog - the author wrote it from session memory instead of from the
    # git log. Refuse to deploy.
    # Use bash arithmetic: need BULLET*10 >= COMMIT*4 to pass.
    if (( BULLET_COUNT * 10 < COMMIT_COUNT * 4 )); then
      echo -e "${RED}[ERROR]${NC} CHANGELOG looks incomplete:"
      echo -e "${RED}[ERROR]${NC}   ${BULLET_COUNT} bullet(s) for ${COMMIT_COUNT} commit(s) since ${PREV_TAG}."
      echo -e "${RED}[ERROR]${NC}   Go through the commit list above and make sure every"
      echo -e "${RED}[ERROR]${NC}   user-visible change is represented in the CHANGELOG."
      echo -e "${RED}[ERROR]${NC}   DO NOT write the changelog from memory - use 'git log ${PREV_TAG}..HEAD'."
      exit 1
    fi
  fi
  ok "Completeness check passed"
  echo -e "${CYAN}─────────────────────────────────────────${NC}"
  echo ""
fi

# Mirror the root CHANGELOG.md into wine-tracker/CHANGELOG.md so both stay in sync
if [[ -f "wine-tracker/CHANGELOG.md" ]]; then
  cp CHANGELOG.md wine-tracker/CHANGELOG.md
  ok "wine-tracker/CHANGELOG.md synced from root CHANGELOG.md"
fi

# Show the entry
echo ""
echo -e "${CYAN}── Changelog Entry ──────────────────────${NC}"
echo "$CHANGELOG_ENTRY"
echo -e "${CYAN}─────────────────────────────────────────${NC}"
echo ""

# ── 6. Commit ─────────────────────────────────────────────
info "Committing version bump..."
git add \
  wine-tracker/config.yaml \
  wine-tracker/app/app.py \
  wine-tracker/tests/test_routes.py \
  README.md \
  wine-tracker/README.md \
  wine-tracker/DOCS.md \
  CHANGELOG.md \
  wine-tracker/CHANGELOG.md \
  docs/llms.txt \
  docs/sitemap.xml \
  docs/index.html \
  docker/docker-compose.yml
git commit -m "$(cat <<EOF
Release ${TAG}

- Bump version to ${SEMVER} in all 7 files
- Update both CHANGELOGs with release notes
- Update docs/llms.txt version
EOF
)"
ok "Committed"

# ── 7. Create git tag ─────────────────────────────────────
info "Creating tag ${TAG}..."
git tag -a "$TAG" -m "Release ${TAG}"
ok "Tag ${TAG} created"

# ── 8. Push ──────────────────────────────────────────────
info "Pushing to origin..."
git push origin "$BRANCH"
git push origin "$TAG"
ok "Pushed commit and tag"

# ── 9. Create GitHub Release ─────────────────────────────
if command -v gh &> /dev/null; then
  info "Creating GitHub Release..."

  gh release create "$TAG" \
    --title "Release ${TAG}" \
    --notes "$CHANGELOG_ENTRY" \
    --latest

  ok "GitHub Release created"
else
  warn "gh CLI not installed - create the release manually on GitHub"
  warn "Go to: https://github.com/xenofex7/ha-wine-tracker/releases/new?tag=${TAG}"
fi

echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}  Release ${TAG} complete!${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo "  Docker/GHCR image will be built by GitHub Actions."
echo "  Monitor the build: https://github.com/xenofex7/ha-wine-tracker/actions"
echo ""
