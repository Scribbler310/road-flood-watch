# Guide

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
