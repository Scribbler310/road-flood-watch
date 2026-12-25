# Phase 0: what exists (checked 2026-12-24)

Machine: Core Ultra 7 270K Plus, 31.4 GB RAM, RX 9070 XT 15.9 GB seen by PyTorch 2.15.0+rocm10.2.0 on Windows (highway-monitor's environment), 581 GB free, Python 3.12.10, Docker 29.9.3, Node 24.20.0.

| Source | Result |
|---|---|
| ATXfloods API (`api.atxfloods.com/api/cameras`, `/crossings`, `/closures`) | Works, no key. 27 cameras, all with fresh pictures, 2048 pixels wide, about every 3 minutes, last few listed. 17 show the road surface (judged by eye). 2,466 crossings, 7 closed now, several of those not updated since July 2025. 16 cameras have a crossing within 150 m |
| USGS NIMS (HIVIS) | Works, no key. 1,470 cameras, 69 in Texas, 53 active there. Archives go back to at least 2024 on the one tested, with gaps on others |
| USGS gauge heights, OGC API | Works, about 0.3 s per request. Some sites have no gauge height |
| USGS RTFI | Works. 1,181 Texas points, 359 for roads. Only 2 ATXfloods and 4 Texas HIVIS cameras are within 1 km of a road point |
| DriveTexas ArcGIS services | **Not usable.** Points and lines are empty; points were last edited in February 2017 |
| Travis County crossings layer | Works, has CLOSED. How often it is updated is unknown |
| TxDOT cameras | Camera lists load for DAL, FTW, HOU, AUS. Snapshot endpoint found, not called |
| Caltrans closures | Works. Reasons include storm, washout and weather. No plain "flooded" reason seen |
| Fort Worth warning page | Refused the request (403). Left alone |
| Houston TranStar | Page loads, no data endpoint looked for |

ATXfloods terms: read on 2026-12-25, they do not allow automatic use without permission (DATA.md).

Not done yet: NIMS request limits, a check of which models run on ROCm.

## Pictures of flooded roads, the main gap

- Crabapple Road (Blanco River), the one Texas HIVIS camera aimed at a crossing: 17 pictures over 6 days around high water, none with water on the road. Only 3 per day were viewed, daylight only.
- FRED: 43 GB, CC BY-NC-SA 4.0, access request needed, filmed from a car.
- AlleyFloodNet (Kaggle): linked from its paper, not opened.
- `nyc_floods_street_level` and `pittsburgh_floods_street_level` are tables, not pictures.
