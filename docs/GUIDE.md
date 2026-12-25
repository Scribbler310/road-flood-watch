# Guide

How this was built, step by step, with the commands that failed as well.

**Shortest way to check the numbers**

| You have | You can do |
|---|---|
| Only this repository | read `results/`, run `pytest`, start the dashboard and API |
| The released weights as well (`models/water.pt`) | `scripts/tiny_eval.py models/water.pt`, on a CPU |
| TinyCamML pictures fetched with the Phase 1 commands | the labelled scores: `predict.py`, `evaluate.py`, `score_locked.py` rehearsal |
| The recordings | `score_recordings.py`, `before_after.py` |

- **To repeat the tables, use the released weights.** Training again gives close but not identical numbers. Put the file at `runs/masks_only/weights.pt`.
- **Caltrans numbers cannot be repeated exactly.** The pictures came from a live feed on 24 December 2026 and are not republished.
- **Linux:** packages come from `uv sync --group dev`, with CPU PyTorch. The Windows steps below are for an AMD card.

## Phase 0: discover

**What and why:** check that the data exists before building anything. Nothing was installed.

**Commands** (any folder):

```bash
curl -s https://api.atxfloods.com/api/cameras
curl -s https://api.atxfloods.com/api/closures
curl -s https://api.waterdata.usgs.gov/nims/v0/cameras
curl -s "https://api.waterdata.usgs.gov/nims/v0/listFiles?camId=TX_Blanco_River_at_Crabapple_Road_near_Blanco&after=2025-07-04T12:30:00Z&before=2025-07-04T23:59:00Z&limit=200"
curl -s https://api.waterdata.usgs.gov/rtfi-api/referencepoints/state/51   # 51 is Texas in this API
```

FAILED: `.../referencepoints/state/TX` returned 422. The API wants its own number for the state, listed at `/rtfi-api/states`.

FAILED: the DriveTexas services answer but hold no records. Their metadata shows a last edit in 2017.

**Verify:** the first command returns 27 cameras, each with recent `created_at` times.

Results are in inventory.md. Next step: literature review, then approval of DECISIONS.md.

## Literature review check (2026-12-24)

**What and why:** the review was written by Gemini, so its key sources were checked before changing the plan.

- Confirmed: BayFlood (arXiv 2503.14754) precision, 0.658 for a 13B model with no training against 0.464 for a trained one. Moy de Vitry 2019: six videos, correlation 0.75, then 0.85 after retraining on seven frames per video.
- Not checked: TinyCamML's 90% recall and 237 false positives. The paper's site returned an empty page. A second review reports both as confirmed in the preprint, plus 81% accuracy and 72% precision. Not read here.
- Wrong: the review said the Recife in-car set could not be found. It is Zenodo 24731889.
- Missed: most TinyCamML "flooded" pictures are computer-painted.

**Concept:** a zip file keeps its file list at the end, so HTTP range requests can list it and take out single files without downloading the rest.

FAILED: reading full-size samples one after another ran out of time. Fetching only each file's bytes, four at a time, worked.

## Phase 1: data and labels (2026-12-24)

**What and why:** training pictures with water masks, and a test set of real road cameras labelled by hand.

**Commands** (project folder):

```bash
py -3.12 -m venv .venv
.venv/Scripts/python -m pip install --no-deps -r requirements-windows.txt --extra-index-url https://stable.repo.amd.com/rocm/whl-next/
export PYTHONPATH=src
.venv/Scripts/python scripts/fetch_public.py      # 126 MB
.venv/Scripts/python scripts/prepare_masks.py     # one mask format, duplicates removed
.venv/Scripts/python scripts/fetch_pool.py --seconds 2700   # 720 pictures, 1.7 GB, safe to rerun
.venv/Scripts/python scripts/choose_queue.py      # 300 to label, plus 20 repeats
.venv/Scripts/python scripts/label.py             # open http://localhost:8765
```

FAILED: `uv sync` stopped with "Invalid entry point name amdclang++" in rocm-sdk-core. uv refuses that name and pip accepts it. Fix: lock with uv, export the list, install with pip.

FAILED: Sazara first gave 253 pictures without masks. Its masks are named label_N, not image_N. Found from the printed counts.

**Verify:** `.venv/Scripts/python -m pytest` passes, and `prepare_masks.py` prints 253, 1,037, 184 and 35 kept.

**Concepts**
- *Locked test camera:* if settings are tuned while looking at a camera, its score flatters the model. One camera is left untouched until the end.
- *Stratified sample:* taking some of every kind, so rare ones such as night floods are present.
- *Repeat labels:* labelling a few pictures twice shows how often one person agrees with themselves. No model can be judged more finely than that.

**Result:** 720 pictures downloaded, 6 failed the first time and worked on a rerun. Queue: 300 pictures (140 locked, 160 tuning; 186 day, 94 night, 20 with an unreliable clock) plus 20 repeats. The published label is flooded for 172 and not flooded for 128.

**Extra pictures and freezing** (same day):

```bash
.venv/Scripts/python scripts/collect_caltrans.py --rounds 24 --minutes 40   # about 16 hours
.venv/Scripts/python scripts/freeze_eval.py            # prints counts, repeats and disagreements
.venv/Scripts/python scripts/freeze_eval.py --freeze   # writes labels/eval_v1.csv, once only
```

FAILED: the first Caltrans trial saved 16 "Temporarily Unavailable" cards as if they were road pictures. Found by looking at the pictures. Fix: `usable()` rejects the cards, and only working cameras are picked.

**Verify:** `sha256sum labels/eval_v1.csv` matches the value in EVAL_V1.md.

**Result:** labelling stopped at 207 of 300. Output matched on 20 of 20 repeats. Water on the road: 18 locked and 23 tuning pictures. By the stricter rule, many pictures the dataset calls flooded count as road clear, because a car can pass.

FAILED: the 20 repeats suggested steady labels, but 14 of 87 pairs taken within 30 minutes on the locked camera had different outputs. Found by comparing neighbours in time before freezing eval_v2. Fix: DECISIONS 21.

**eval_v2** (same day):

```bash
.venv/Scripts/python scripts/choose_extra.py     # 60 more locked pictures
.venv/Scripts/python scripts/label.py labels/labels_v2.csv 8765 labels/queue_v2.json
.venv/Scripts/python scripts/choose_review.py    # clashing labels, in time order
.venv/Scripts/python scripts/label.py labels/labels_review.csv 8765 labels/queue_review.json
.venv/Scripts/python scripts/build_eval_v2.py    # once only
```

**Concept:** repeats test memory as well as judgement. Comparing pictures taken minutes apart is a harder test of whether a rule is clear.

**Verify:** `sha256sum labels/eval_v2.csv` matches the value in EVAL_V2.md.

## Phase 2: models and scoring (from 2026-12-24)

**What and why:** find water in a picture, measure it on the road, compare with a clear picture of the same place, and score every model the same way. Only the tuning cameras are used until the end.

**Commands** (project folder, `export PYTHONPATH=src`):

```bash
.venv/Scripts/python -m pip install scipy==1.18.1          # needed by the EoMT model
.venv/Scripts/python scripts/predict.py clipseg tune val webcoos    # also: scene, grounded
export HF_HUB_OFFLINE=1                                     # model files are cached by now
.venv/Scripts/python scripts/train.py masks_only --roads 0          # about 4 minutes
.venv/Scripts/python scripts/train.py with_roads --roads 0.33
.venv/Scripts/python scripts/predict.py runs/masks_only/weights.pt tune val webcoos --name masks_only
.venv/Scripts/python scripts/evaluate.py clipseg scene grounded masks_only with_roads
.venv/Scripts/python scripts/ask_all.py qwen3.5:9b tune --pair      # Ollama must be running, about 3 s a picture
.venv/Scripts/python scripts/evaluate_ask.py masks_only
```

**Files**
- `config/views.json`: road outlines and clear pictures for each camera view.
- `src/flood/segment.py`: the water models. `ask.py`: the vision-language question. `metrics.py`: the scores. `data.py`: which picture is used for what.
- `runs/`: weights, water maps and answers (not in git). `results/`: the scores (in git).

FAILED: `ImportError: EomtLoss requires the scipy library`. Fix: installed and locked scipy.

FAILED: training stopped at step 10 with "429 Too Many Requests" and "Set trust_remote_code=True". Cause: in this transformers version, `net.train()` makes a web request each time, and Hugging Face limited it. Trusting remote code was not needed. Fix: no train/eval switching, since this model has no dropout or batch norm, and `HF_HUB_OFFLINE=1`.

FAILED: one metrics test had a wrong expected value. The code was right. Fixed the test.

**Verify:** `.venv/Scripts/python -m pytest` passes, and `evaluate.py masks_only` prints val IoU near 0.91.

**Concepts**
- *IoU:* water pixels both agree on, divided by pixels either one calls water. 1 is a perfect outline.
- *F1:* the same idea, but agreed pixels count double, so it is always a bit higher than IoU.
- *AUROC:* the chance that a random flooded picture scores above a random clear one. 0.5 is a coin flip. It needs no threshold.
- *Domain shift:* the training photos are sharp and full of water. Road cameras are small, dark and mostly show no water. So training blurs, shrinks and darkens the photos.
- *Zero-shot:* using a ready-made model with only words as instructions, without training it.
- *Bootstrap by day:* redraw whole camera-days many times and see how much the score moves. Pictures from one day look alike, so counting them one by one would make the result look more certain than it is.

**Note on val:** the val pictures are drawn from the same public sets as the training ones, so val IoU flatters the model. WebCOOS (35 pictures, one fixed road camera, one day) is harder: its outlines leave out shiny wet asphalt.

### Night roads, final setup and the locked camera (2026-12-24)

```bash
.venv/Scripts/python scripts/train.py night_roads --steps 1200 --roads 0.15
.venv/Scripts/python scripts/predict.py runs/night_roads/weights.pt tune val webcoos --name night_roads
.venv/Scripts/python scripts/evaluate.py masks_only with_roads night_roads
.venv/Scripts/python scripts/evaluate_ask.py masks_only
# Rehearsal: must print "rehearsal matches the tuning results"
.venv/Scripts/python scripts/score_locked.py masks_only --runs clipseg scene grounded with_roads night_roads --asks gemma4-12b_alone
# Then once only, after committing the decision: predict.py <model> locked for each, ask_all.py gemma4:12b locked,
# and the rehearsal command with --final
.venv/Scripts/python scripts/summary.py          # table and results/summary.csv
```

Results and limits: RESULTS.md. Choices: DECISIONS 29 to 34.

**Verify:** running with `--final` again refuses, because `results/locked.json` exists.

**Concept, locked test:** the setup is written down and committed first, then scored once. If another row looks better afterwards, switching to it would turn the test into more tuning.

**Concept, threshold shift:** a model can rank pictures well on a new camera (high AUROC) while a fixed cut gives too many alarms, because each camera has its own usual score.

## Phase 3: live service (from 2026-12-24)

**What and why:** look at Austin's crossing cameras every 3 minutes, keep a steady state per camera, and show the few that need a look. The model and monitor run on Windows for the graphics card. Database, API and dashboard run in Docker. Austin pictures are only ever in memory.

**Commands** (project folder, Docker Desktop running):

```bash
bash scripts/make-env.sh                     # random database password in .env, not in git
docker compose up -d --build                 # dashboard on http://localhost:8094
export PYTHONPATH=src HF_HUB_OFFLINE=1
.venv/Scripts/python scripts/outline.py      # draw the roads on http://localhost:8766, then Ctrl+C
.venv/Scripts/python scripts/monitor.py      # paused since 2026-12-25: needs written permission from ATXfloods
```

FAILED: the ATXfloods terms were missed until 2026-12-25, after the monitor had started. Found when looking for a contact address with a real browser: the site has a Terms page, and it forbids automatic copying and access. Plain requests had returned an almost empty page, which was wrongly noted as "no terms found". Fixed by stopping the monitor and correcting the notes. Lesson: open a source's site in a browser and read its footer links before the first automatic request.

Recordings, for testing the alert rules and for the replay page (about 3.6 GB read, several hours, safe to rerun):

```bash
.venv/Scripts/python scripts/fetch_stream.py TIMESTAMP 2024-08
.venv/Scripts/python scripts/fetch_stream.py CAM_CB_03 2022-06
.venv/Scripts/python scripts/fetch_stream.py CAM_BF_01 2022-05 --every 2
```

**Files**
- `src/flood/live/austin.py`: cameras, crossings and rain. `look.py`: can the road be seen. `state.py`: alarm line and alerts. `watch.py`: one camera, start to finish. `store.py`: database.
- `scripts/monitor.py`: the loop. `scripts/outline.py` and `.html`: the outline page. `scripts/play.py`: the same rules over a recording.
- `src/flood/api/main.py`, `web/`, `deploy/`, `compose.yaml`: API, dashboard and containers.

FAILED: `pip check` said psycopg needs tzdata, because the packages were installed without their dependencies. Fix: installed tzdata, which is in the lock file.

FAILED: `/live/24.jpg` gave 502 in the first seconds. Not a fault: the picture server starts after the camera list is loaded.

**Verify:** `curl localhost:8094/api/healthz` says ok, `curl localhost:8094/api/cameras` shows a recent `seen` time per camera, and `pytest` passes.

**Concepts**
- *Hysteresis:* one line to start an alert and a lower one to end it, so a score near the line does not make it flicker.
- *A camera's own normal:* a steady reflection or a bit of creek raises every score. Comparing with that camera's usual clear scores removes it.

### Alert rules on recordings

```bash
export PYTHONPATH="src;scripts"
.venv/Scripts/python scripts/play.py CAM_CB_03 --learn       # events against the dataset's label
.venv/Scripts/python scripts/score_recordings.py             # against our labels, writes results/recordings.json
.venv/Scripts/python scripts/build_replay.py TIMESTAMP 2024-08-21 2024-08-23 "Beach street, North Carolina, August 2024"
```

FAILED: the first alert rule gave 32 alerts a week outside labelled floods. Found by playing a 23-day recording, which single pictures could not show. In the ones looked at, most were real puddles. Fix: two levels (DECISIONS 47).

FAILED: a "narrowest dry gap" score, meant to tell puddles from water across the road, did worse than the plain average (DECISIONS 46).

FAILED: only 1 of 6 events found on CAM_CB_03. Cause, found by comparing with our own labels: the dataset calls puddles there "flooded" (DECISIONS 48).

**Concept, event scoring:** a flood seen in 40 pictures is one event, not 40 successes. For a person at a screen, what counts is events found and alerts per week.

### Starting the real log (2026-12-25)

Outlines saved in `config/austin.json`. The trial monitor was stopped, its readings copied to `runs/trial_readings.csv` (not in git) and cleared from the database, then the monitor started without `--config`.

**Verify:** `runs/logs/monitor.log` says "watching 20 cameras", and the dashboard shows 20.

The monitor runs on Windows, not in Docker, so it stops when the PC sleeps or restarts. Start it again with the command above; each camera then needs 5 clear pictures, about 15 minutes, to relearn its clear view.

FAILED: every restart logged the crossings that were already closed a second time. Found by reading `/api/closures` after a restart. Fix: the monitor now reads the last logged status from the database first. The repeated rows were deleted, keeping the earliest of each.

## Phase 4: mistakes, checks and write-up (2026-12-25)

**What and why:** find out what goes wrong and why, fix what can be fixed, and make every push check itself.

```bash
export PYTHONPATH="src;scripts" HF_HUB_OFFLINE=1
.venv/Scripts/python scripts/caltrans_check.py       # false alarms on roads with no water, results/caltrans.json
.venv/Scripts/python scripts/find_failures.py        # picture sheets in runs/failures/, then tag by eye
.venv/Scripts/python scripts/train.py lens_roads2 --roads 0.1667 --lens 0.4     # about 4 minutes
.venv/Scripts/python scripts/predict.py runs/lens_roads2/weights.pt tune val webcoos --name lens_roads2
.venv/Scripts/python scripts/evaluate.py lens_roads2
.venv/Scripts/python scripts/score_recordings.py     # live rules over the recordings
.venv/Scripts/python scripts/before_after.py         # which tagged mistakes still raise an alert
curl -s https://api.waterdata.usgs.gov/nims/v0/cameras -o data/hivis/cameras.json   # make data/hivis first
.venv/Scripts/python scripts/fetch_hivis.py          # 10 rivers, about 5 minutes. See the FAILED note first
.venv/Scripts/python scripts/gauge_check.py          # results/gauge.json
.venv/Scripts/python scripts/figures.py              # docs/img/
.venv/Scripts/python scripts/export_weights.py runs/masks_only/weights.pt models/water.pt    # 177 MB for the release
.venv/Scripts/python scripts/tiny_eval.py models/water.pt
```

**Verify:** `tiny_eval.py` prints IoU 0.947 and exits with 0. `before_after.py` shows dry ground 20, then 2.

Results: README.md and results/error_analysis.md. Choices: DECISIONS 53 to 61.

FAILED: a usual picture learned from many clear ones, used for both levels, lost floods on the beach street. Used by time of day and for the alert level only, it loses none (DECISIONS 57).

FAILED: three training runs with invented lens dirt. None met the rule written down before scoring (DECISIONS 56).

FAILED: `tiny_eval.py` reported failure when all was well. The value given to `sys.exit` was a NumPy true/false, not a Python one. Python does not see it as a number, so it prints it and exits with 1. Found by checking the exit code in a clean Linux container. Fix: exit with 0 or a message, and tested both ways.

FAILED: the tests did not start in a clean Linux container: `libGL.so.1: cannot open shared object file`. OpenCV needs it. Fix: CI installs `libgl1` and `libglib2.0-0`.

FAILED: the live rain data stopped with error 429. The river download had used up the 1,000 requests an hour USGS allows without a key, and the live service shares that allowance. The service kept watching and stopped learning, as designed. Fix: none needed, it returns within the hour. Do not run `fetch_hivis.py` while the live log matters.

FAILED: a check script waited ten minutes for keyboard input because of a stray `python -`. Fix: removed the line, and gave Docker commands no input (`</dev/null`).

**Concepts**
- *Quality gate:* a test that fails when the model's answers get worse, not only when code breaks.
- *Error analysis:* look at the mistakes one by one and count causes before deciding what to fix.
- *Spearman correlation:* do two things rise together, whatever their units? 1 is always, 0 is no relation.

## Demo video and website clip (2026-12-25)

```bash
node scripts/demo/capture.cjs <playwright-core folder> runs/demo/app   # dashboard screens, Austin pictures blocked
node scripts/demo/render.cjs <playwright-core folder>                  # draws every screen once
python scripts/demo/encode.py                                          # MP4 files and subtitles, needs PyAV
```

Before these, copy the two Overpass fonts from `web/node_modules/@fontsource/overpass/files/` to `runs/demo/f400.woff2` and `f700.woff2`. The recording is the beach street on 21 August 2024 from 8:54 to 11:00 AM, a stretch checked by eye to show no people, cars or plates.

FAILED: the first version left out the flooded picture in the opening, because the list of pictures started one too early. Found on a contact sheet of every screen. Fix: start one picture later.

## Troubleshooting

| What you see | Cause | What to do |
|---|---|---|
| `Invalid entry point name amdclang++` from `uv sync` on Windows | uv refuses a name in AMD's package | install `requirements-windows.txt` with pip, as in Phase 1 |
| `ModuleNotFoundError: evaluate` or `flood` | wrong separator in PYTHONPATH | Windows needs `src;scripts`, Linux `src:scripts` |
| `429 Too Many Requests` from Hugging Face | a web request at every step | `export HF_HUB_OFFLINE=1` once the models are downloaded |
| `EomtLoss requires the scipy library` | scipy missing | install from the lock file |
| `MIOpen: Warning ... File is unreadable` | a cache file AMD does not ship for this card | ignore, results are not affected |
| `run scripts/make-env.sh first` from Docker | no database password yet | `bash scripts/make-env.sh` |
| `/live/24.jpg` gives 502 or 404 | the monitor is starting | wait for the first round, about 3 minutes |
| Every camera reads "starting" or its time is old | the monitor is not running | start `scripts/monitor.py`. It stops when the PC sleeps |
| `no rain data` in the log | USGS is down, or its hourly limit is used up | wait. Cameras stop learning until it returns, but still watch |
| `database away, N rows waiting` | the database container is down | `docker compose up -d`. The rows are written when it returns |
| A camera says "camera moved" | its view changed | draw it again with `scripts/outline.py`, then restart the monitor |
| `results/locked.json exists` | the locked camera was already scored | intended. Use new pictures for a new blind test |
| `libGL.so.1` missing on Linux | OpenCV needs it | `apt-get install libgl1 libglib2.0-0` |

## Try-the-model page (2026-12-25)

**What and why:** a page where anyone can add a road picture and see the water marked, without a camera or a graphics card. Public since 2026-12-25: https://huggingface.co/spaces/Scribbler310/road-flood-watch

```bash
.venv/Scripts/python -m venv space/.venv
space/.venv/Scripts/python -m pip install torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu
space/.venv/Scripts/python -m pip install -r space/requirements.txt gradio==6.34.0 spaces
.venv/Scripts/python scripts/make_space.py            # collects the files in runs/space, publishes nothing
cd runs/space && ../../space/.venv/Scripts/python app.py   # http://127.0.0.1:7860
```

**Verify:** the 10:18 street sample shows 83% water and the 10:00 one less than 1%. With the time limit cut to 6 seconds in a copy, an uploaded picture and its result were gone 12 seconds later and the samples still worked.

FAILED: the first processor timing ran past its 100 second limit. The model used 16-bit numbers there, which this processor handles slowly. Fixed by using 16 bits on a graphics card only.

FAILED: the first build on Hugging Face stopped with "Cannot install spaces==0.52.1 and spaces==0.53.0". Found in the build log. The platform installs its own version of `spaces`, so it was taken out of `requirements.txt`.

**On ZeroGPU:** uploaded as private first. The four samples gave the same answers as locally (less than 1%, 33%, 83% and 16%), 3.1 s for the first and 1.0 to 1.2 s for the others. Then it was made public.

FAILED: after the page was public, samples showed "You have exceeded your ZeroGPU runs limit". Found when testing it from the website. A visitor without an account gets only a few runs on the free card: it stopped after about four, although the documentation speaks of 2 minutes a day. Fixed by running the model on the page's own processor when the card refuses. The first version of the fix caught the wrong error type (`gr.Error`, while the library raises its own `ZeroGPUException`), which showed when reading the library's code, before upload.

**Checked with the limit used up:** 8 of 8 answers came from the processor, by the server log. The six timed ones took 1.2 to 2.4 s. The 10:08 sample reads 31% there and 33% on the card, because 6% of that picture is close to the cut.
