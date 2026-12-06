#!/bin/bash
# Oracle: apply the reference patch at the click root.
set -euo pipefail
cd /app
git apply --whitespace=nowarn /solution/solution.patch
