# Datasheet: eval_v1 (frozen 2026-12-24, replaced by eval_v2)

**File:** `labels/eval_v1.csv`, 207 pictures. SHA-256 `084df75045a3903af77e1e91bd4912b90e86d8b2e6efd248f97d4ec60cf483a8`. Each row also holds the hash of its picture. The file is never edited. Any change becomes `eval_v2`.

**Pictures:** TinyCamML (zenodo.org/records/16740295, CC BY 4.0), real pictures from fixed road cameras in coastal North Carolina. Not in git, because they can show people and number plates.

**Labels:** one person, one key press per picture, using the rules in LABELS.md. The dataset's own label was hidden.

| Set | Pictures | Road clear | Water on the road | Not sure |
| --- | --- | --- | --- | --- |
| locked (CAM_BF_01) | 105 | 87 | 18 | 0 |
| tuning (other cameras) | 102 | 73 | 23 | 6 |

| Set | dry | wet | puddle | part | covered | unsure |
| --- | --- | --- | --- | --- | --- | --- |
| locked | 27 | 31 | 29 | 6 | 12 | 0 |
| tuning | 33 | 5 | 35 | 20 | 3 | 6 |

**Consistency:** 20 pictures were labelled twice. The five-way label matched on 18, and the output (clear, water, not sure) matched on all 20 (95% interval 84% to 100%). Both mismatches were wet against puddle. The raindrop mark matched on 17 of 20, so treat it as rough. The first answer is the one used.

**Checks:** 11 pictures strongly disagree with the dataset's label. Claude looked at all 11 and none was a slip, so no label was changed. Three "flooded" pictures show a dry road. Eight "not flooded" pictures show the same corner with water on the side street.

## Limits

- **Few flooded pictures in the locked set.** There are 18, from 9 dates that group into about 4 wet periods (Oct 2021, Nov 2021, Jan 2022, May 2022). If a model found 16 of 18, the 95% interval would be about 67% to 97%. Pictures from the same day are alike, so the real uncertainty is larger. Intervals should resample by day, not by picture.
- **One locked camera.** It says nothing certain about other roads.
- **Mostly from one view for tuning water:** 19 of the 23 tuning pictures with water come from the timestamp files. Eight of those are water on the side street, so the road outline for that camera must include it.
- **The mix is not real life,** so precision here is not the precision to expect live.
- **One labeller.** The repeats measure steadiness, not whether another person would agree.
- Claude viewed two locked pictures during the check. They were not used to choose any setting.
