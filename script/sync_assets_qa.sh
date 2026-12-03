#!/usr/bin/env bash
# Owner 12-02: keep ai-01 (QA) assets identical to ai-02 (dev): pictures, 3D models, uploads. Run by a timer.
set -euo pipefail                                                    # stop on the first error
exec rsync -a --delete --partial \
  /media/cctsai/ai-data-02/cctsai/myrealm/assets/ \
  ai-01:/media/cctsai/ai-01-data/cctsai/myrealm/assets/             # same tree on ai-01
