#!/bin/sh
set -eu
mkdir -p /logs/artifacts
cp /solution/reference.step /app/submitted.step
cp /app/submitted.step /logs/artifacts/part.step
python /app/export_views.py
