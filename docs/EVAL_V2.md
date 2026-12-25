# Datasheet: eval_v2 (frozen 2026-12-24, replaces eval_v1)

**File:** `labels/eval_v2.csv`, 267 pictures. SHA-256 `3debc6e58ab395a4d71ef258054f573b1a4ce2caa8290a46f49b187770587dca`. Never edited; any change becomes `eval_v3`. Source, licence and storage are the same as in EVAL_V1.md.

**What changed from eval_v1**
1. 60 more pictures from the locked camera, all ones the dataset calls flooded, spread over 22 dates.
2. A clearer rule: water only in the parking bays is a puddle. Water in the driving lane counts as water on the road.
3. A second look at 34 locked pictures under that rule. 10 labels changed, and 8 of those changed the output. `origin` in the file shows which round each label came from.

| Set | Pictures | Road clear | Water on the road | Not sure |
| --- | --- | --- | --- | --- |
| locked (CAM_BF_01) | 165 | 125 | 38 | 2 |
| tuning (other cameras) | 102 | 73 | 23 | 6 |

| Set | dry | wet | puddle | part | covered | unsure |
| --- | --- | --- | --- | --- | --- | --- |
| locked | 30 | 37 | 58 | 13 | 25 | 2 |
| tuning | 33 | 5 | 35 | 20 | 3 | 6 |

**Consistency:** the 20 repeats matched on output every time, but that was too rosy. Of 87 locked pairs taken within 30 minutes, 14 first had different outputs. After the second look, 6 do. Those 6 were kept. Some show water rising or falling, and others are close calls.

## Limits

- **38 flooded pictures, about 5 wet periods** (Aug, Oct and Nov 2021, Jan and May 2022), on 11 dates. If a model found 34 of 38, the 95% interval would be about 76% to 96%, and wider when resampled by day, which is how it must be reported.
- **One locked camera,** so results may not carry over to other roads.
- **The second look was not blind.** Similar pictures sat together, and the pictures were chosen because their labels clashed or were "part". Pairs that agreed but were both wrong would not be found.
- **The new rule was applied only to the locked camera.** The tuning cameras show no marked bays in the pictures checked.
- **The 60 extra pictures were known to be ones the dataset calls flooded,** which may have nudged labels.
- **One labeller,** and the mix is not real life, so precision here is not the precision to expect live.
- Claude viewed about 35 locked pictures while checking labels. No model has been scored on them.
