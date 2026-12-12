# Single-view CAD reconstruction

25 multi-step Harbor tasks. Each task gives the agent one unscaled image. The agent builds a solid, exports a STEP file and drawing views, then makes a dimensioned sketch from the graded STEP.

## Results

[Per-design scores and judge comments](results/scores.csv) cover one original image per design. Surface accuracy is the percentage of sampled points within the distance tolerance after alignment. The sketch judge compares the drawing with the book view and awards up to 100 points.

| Model | Surface accuracy, 25 designs | Sketch, all available | Sketch, 23 shared designs |
| --- | ---: | ---: | ---: |
| GPT-6.3 Astra High | 50.07% | 85.28 (25) | 84.70 |
| GPT-6.2 Sol xhigh | 36.66% | 79.28 (25) | 79.09 |
| GPT-6 Luna xhigh | 13.94% | 50.17 (23) | 50.17 |

The shared comparison excludes the hollow vase (p79) and helical auger (p88). Luna’s vase sketch differed from the verified STEP rendering. Its image-only assessment appears separately in the CSV. The auger trial was cancelled before a sketch was saved. Blank fields indicate unavailable scores.

The results come from saved runs. Sol drew sketches in a follow-up task using its saved STEP. Luna and Astra used multi-step Harbor. GPT-6.2 Astra xhigh regraded the saved images with the [weighted rubric](grading/rubric.json). Dimensions earn 40 points, features 25, proportions 20 and drawing conventions 15. Uniform scaling is allowed. Sketch scores are visual assessments and can vary across judge runs.

## Run one task

Use Docker, Harbor 0.28.0, a signed-in Codex CLI on the host for the judge, and actor credentials for the sandbox. Run from the repository root. This invokes a paid model and judge.

```sh
PYTHONPATH="$PWD" uvx --python 3.13 --from harbor==0.28.0 harbor run \
  -p tasks/p56 -a codex -m openai/gpt-6.3-astra \
  --agent-kwarg reasoning_effort=high --verifier cad_verifier:CADVerifier -k 1 -n 1
```

Use `-p tasks` for all 25. The custom verifier supplies the archived STEP for the sketch consistency check. The first stage reports surface accuracy as a fraction. The final reward is the weighted sketch score divided by 100, with zero for a failed consistency check.

## Source material

Input crops and reference sheets come from [100 Exercícios AutoCAD](https://www.muriloleal.com.br/visao/repositorio/centec/cad//100%20Exercícios%20AutoCAD.pdf). Folder numbers identify PDF pages. Reference solids are reconstructions. The CADBench geometry scorer includes its license in each reconstruction test folder. Keep grading references, tests and solutions outside the agent workspace.
