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
