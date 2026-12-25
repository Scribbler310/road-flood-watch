# Phase 2 results

Test set eval_v2. **Locked camera:** CAM_BF_01, in a different town from the tuning cameras, 163 pictures over 29 camera-days (38 with water on the road, 125 clear). No model, threshold or prompt had seen it, and it was scored once, on 2026-12-24. **Tuning cameras:** 96 pictures (23 with water, 73 clear), used to pick thresholds and the setup, so those numbers flatter. Pictures labelled "not sure" are left out: 2 locked, 6 tuning. Brackets are 95% intervals from redrawing whole camera-days.

| Setup | Locked: floods found | Locked: false alarms | on wet roads | Tuning: floods | Tuning: false alarms |
|---|---|---|---|---|---|
| **Water finder trained on public outlines, chosen setup** | 37/38, 97% [90% to 100%] | 26/125, 21% [9% to 35%] | 22% | 96% | 8% |
| Same, without the clear picture | 37/38, 97% [90% to 100%] | 36/125, 29% [16% to 43%] | 30% | 96% | 12% |
| Same, plus daytime Caltrans roads (33%) | 36/38, 95% [84% to 100%] | 9/125, 7% [0% to 19%] | 11% | 78% | 4% |
| Same, plus day and night Caltrans roads (15%) | 35/38, 92% [75% to 100%] | 11/125, 9% [1% to 21%] | 14% | 78% | 1% |
| Chosen setup, then gemma4:12b checks the flags | 21/38, 55% [35% to 74%] | 6/125, 5% [0% to 15%] | 11% | 96% | 8% |
| gemma4:12b on its own | 23/38, 61% [39% to 79%] | 13/125, 10% [3% to 22%] | 24% | 100% | 32% |
| CLIPSeg, not trained by us | 4/38, 11% [3% to 22%] | 31/125, 25% [12% to 39%] | 19% | 83% | 7% |
| EoMT ADE20K, not trained by us | 20/38, 53% [23% to 77%] | 7/125, 6% [0% to 11%] | 0% | 35% | 3% |
| Grounding DINO + SAM 2.1, not trained by us | 0/38, 0% [0% to 0%] | 0/125, 0% [0% to 0%] | 0% | 39% | 3% |

All thresholds come from the tuning cameras. "Compared" setups subtract what the model already sees in a clear picture of the same place.

## What it says

- **It carried over to a new camera for finding water:** 37 of 38 floods, including all 15 at night.
- **False alarms rose from 8% to 21%** (26 of 125). The threshold chosen on the tuning cameras was too low for this one. AUROC is 0.98, so the scores still separate the two groups well. The cut is what did not carry over.
- **Where the 26 false alarms come from,** by eye: 11 on the evenings of 15 to 18 May 2022 (lamp reflected in the camera, water in the parking bays), 8 on one morning, 8 December 2021 (fogged or wet lens, white glare), 3 on one night, 12 November 2021 (heavy rain on the lens), 4 others. The camera's view is often poor in these.
- **The one miss** is shallow water over part of the lane, scored just under the cut (0.070 against 0.074).
- **The choice between our models was not confirmed.** The version trained with daytime roads had fewer false alarms here (9 instead of 26) and found one flood fewer (36 instead of 37). On the tuning cameras it had missed four more. It cannot be swapped in now on the strength of this camera, because then the locked score would no longer be an honest one. It needs new pictures to settle.
- **The vision-language check did not help.** It removed 20 false alarms but also 16 real floods. This is gemma4:12b with one prompt and the current picture alone, not vision-language models in general.
- **Models not trained by us did not work** with thresholds carried over from other cameras.

## Limits

- One locked camera in one town. The interval covers different days on this camera, not different cameras.
- The pictures were picked to include rare cases, so these rates are not what a live camera would give.
- One person did the labelling.
- Water outlines on a fixed road camera are only measured on WebCOOS (35 pictures, one camera, one day): IoU 0.30 for the chosen model, against 0.91 on held-out public photos like the training ones. WebCOOS leaves shiny wet asphalt out of its outlines.
- Not done from the original brief: gauge ranking loss and its scores (made optional in the approved plan), V-FloodNet (academic use only), road outlines from vehicle tracks (outlines are drawn by hand).

Speed: about 21 ms a picture for our model, about 3 s for the vision-language model.

Phase 4 adds the causes of mistakes (results/error_analysis.md), roads without water (results/caltrans.json), recordings (results/recordings.json) and river gauges (results/gauge.json). README.md has the overview.
