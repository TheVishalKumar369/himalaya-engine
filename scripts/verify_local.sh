#!/bin/bash
# Delegates to the canonical verification script.
# Both scripts/test.sh and scripts/verify_local.sh run the same suite.
exec "$(dirname "$0")/test.sh" "$@"
