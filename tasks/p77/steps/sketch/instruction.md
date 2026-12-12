Draw one dimensioned view of your graded solid at /app/submitted.step. Axial face view looking into the large bore, projecting rectangular neck upward, lugs along the horizontal axis. Preserve the actual submitted extent of the part. Measure the solid and label its defining features in mm.

Save your projection to /logs/artifacts/view.json with camera (XYZ toward the viewer), right (XYZ toward sheet right), title, and features (pairs of a world XYZ point and a measured label). For a section, include section_at, a point on the cutting plane.

Run `python /app/render_view.py /app/submitted.step /logs/artifacts/view.json` to produce /logs/artifacts/drawing.png. The verifier reproduces the PNG from the archived STEP before Astra compares it with the book drawing.
