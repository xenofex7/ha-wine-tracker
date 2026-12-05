#!/usr/bin/env bash
# Syncs wine-tracker/ into wine-tracker-dev/ and patches the add-on config
# so Home Assistant lists a parallel "Wine Tracker (Dev)" add-on built from
# the current main branch. Usage: scripts/sync-dev-addon.sh <version>
# Example: scripts/sync-dev-addon.sh 2.0.0-dev.1
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="${1:?usage: sync-dev-addon.sh <version>, e.g. 2.0.0-dev.1}"

rsync -a --delete \
  --exclude 'app/data/' \
  --exclude 'app/__pycache__/' \
  --exclude 'tests/__pycache__/' \
  --exclude '.pytest_cache/' \
  wine-tracker/ wine-tracker-dev/

python3 - "$VERSION" <<'EOF'
import re
import sys

version = sys.argv[1]
path = "wine-tracker-dev/config.yaml"
with open(path) as f:
    cfg = f.read()

cfg = re.sub(r'^name: .*$', 'name: "Wine Tracker (Dev)"', cfg, count=1, flags=re.M)
cfg = re.sub(r'^description: .*$',
             'description: "Development build of Wine Tracker - unstable, for testing"',
             cfg, count=1, flags=re.M)
cfg = re.sub(r'^version: .*$', f'version: "{version}"', cfg, count=1, flags=re.M)
cfg = re.sub(r'^slug: .*$', 'slug: "wine_tracker_dev"', cfg, count=1, flags=re.M)
cfg = cfg.replace("ports:\n  5050/tcp: 5050", "ports:\n  5050/tcp: 5051", 1)
cfg = re.sub(r'^panel_title: .*$', 'panel_title: "Wine Tracker Dev"', cfg, count=1, flags=re.M)
cfg = cfg.replace("boot: auto\n",
                  "boot: auto\nenvironment:\n  DATA_DIR: /share/wine-tracker-dev\n", 1)

with open(path, "w") as f:
    f.write(cfg)

print(f"wine-tracker-dev synced, version {version}")
EOF
