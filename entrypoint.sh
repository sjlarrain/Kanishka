#!/bin/sh
# Ensure /data is writable by appuser so the DB persists when using a volume mount
if [ -d /data ]; then
  chown -R appuser:appuser /data 2>/dev/null || true
fi
exec gosu appuser "$@"
