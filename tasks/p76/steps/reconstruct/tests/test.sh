#!/bin/sh
set -eu
if [ -f /app/submitted.step ]; then
    cp /app/submitted.step /logs/artifacts/part.step
else
    echo '{"reward":0,"valid_step":0}' > /logs/verifier/reward.json
    exit 0
fi
python /tests/grade.py
python - <<'PYTHON'
import json
from pathlib import Path
logs = Path('/logs/verifier')
report = json.loads((logs/'inspection.json').read_text())
metrics = report['metrics']
valid = int(report['checks'].get('one_valid_solid', False))
if valid and not {'surface_iou','volume_iou'} <= metrics.keys():
    raise RuntimeError('Geometry measurement failed: '+str(report['errors']))
(logs/'reward.json').write_text(json.dumps({'reward':metrics.get('surface_iou',0),'valid_step':valid,
    'surface_iou':metrics.get('surface_iou',0),'volume_iou':metrics.get('volume_iou',0)}))
PYTHON
