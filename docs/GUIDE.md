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
- Not checked: TinyCamML's 90% recall and 237 false positives. The paper's site returned an empty page.
- Wrong: the review said the Recife in-car set could not be found. It is Zenodo 24731889.
- Missed: most TinyCamML "flooded" pictures are computer-painted.

**Concept:** a zip file keeps its file list at the end, so HTTP range requests can list it and take out single files without downloading the rest.

FAILED: reading full-size samples one after another ran out of time. Fetching only each file's bytes, four at a time, worked.
