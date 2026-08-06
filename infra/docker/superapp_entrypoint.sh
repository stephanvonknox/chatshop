#!/bin/sh
# Phase C: superapp container entrypoint. Forwards the CMD to python.
set -e
exec "$@"
