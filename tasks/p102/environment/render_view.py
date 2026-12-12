"""Render the specified engineering view from the supplied STEP."""
import json
import sys
from pathlib import Path

import cadquery as cq
from draw import draw

geometry = cq.importers.importStep(sys.argv[1]).val()
view = json.loads(Path(sys.argv[2]).read_text())
draw(geometry, view['camera'], view['right'], view['title'],
     view.get('features', []), view.get('section_at'))
