"""Check the delivered drawing against a clean render of the archived solid."""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops

out = Path('/logs/artifacts')
log = Path('/logs/verifier')
frozen = Path('/tmp/harbor-graded.step')
if not frozen.is_file():
    raise RuntimeError('Use the CAD multi-step verifier to replay the graded STEP.')
candidate = out/'drawing.png'
try:
    with Image.open(candidate) as im:
        if im.format != 'PNG' or im.size != (1700, 1080) or im.mode != 'RGB':
            raise ValueError('Expected the RGB PNG from render_view.py.')
        submitted = im.copy()
    subprocess.run([sys.executable, '/app/render_view.py', str(frozen), str(out/'view.json')],
                   check=True, timeout=120)
    with Image.open(candidate) as replay:
        if ImageChops.difference(submitted, replay.convert('RGB')).getbbox() is not None:
            raise ValueError('PNG differs from the render of the stage-one STEP.')
except (OSError, ValueError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
    (log/'sketch-check.txt').write_text(str(exc))
    valid = 0
else:
    submitted.save(log/'checked-drawing.png')
    valid = 1
(log/'reward.json').write_text(json.dumps({'matches_step':valid}))
