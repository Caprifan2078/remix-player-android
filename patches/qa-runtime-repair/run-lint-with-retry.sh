#!/usr/bin/env bash
exec bash "$(dirname "$0")/run-gradle-with-retry.sh" :app:lintDebug
