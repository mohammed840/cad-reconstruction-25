#!/bin/sh
set -eu
mkdir -p /logs/artifacts
cp /solution/view.json /logs/artifacts/view.json
python /app/render_view.py /app/submitted.step /logs/artifacts/view.json
