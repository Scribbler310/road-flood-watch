# Error analysis (2026-12-25)

112 mistakes of the chosen water finder, judged one picture at a time at the Phase 2 cut (0.074), looked at and tagged by cause. The list is `labels/failures.csv`.

**Where they come from**

| Source | Mistakes | How they were picked |
|---|---|---|
| Our labelled test pictures | 34 | all of them (27 locked camera, 7 tuning cameras) |
| Caltrans roads, checked by eye to have no standing water | 29 | all of them, with an automatic road outline and no clear picture |
| Recordings of three streets | 49 | up to two per camera-day and kind |

The recordings carry only the dataset's own label. 32 more candidates were left out because, by our labelling rules, the dataset's label was wrong and the model was right. 2 were unclear. Claude did the tagging, not the person who labelled the test set. Because of how they were picked, the counts show what kinds of mistakes exist, not how often each happens on a live camera.

**Causes**

| Cause | Mistakes | What is seen |
|---|---|---|
| Dry, pale ground | 24 | smooth concrete or sand read as water. 19 are one street in the recordings |
| Puddle a car can pass | 23 | real water, correctly outlined, but not in the way |
| Fogged, wet or blurred lens | 22 | 15 are the locked camera, 8 of them on one morning |
| Lamp or sun glare in the camera window | 12 | bright spot with a halo, often at the same hour each day |
| Shallow water missed | 10 | thin, clear water or a narrow stream across the road. The only missed floods |
| Ground beside the road | 8 | the automatic outline took in more than the road. Does not apply to hand-drawn outlines |
| Shine on a wet road | 6 | mostly one crossing at night |
| Too dark to see | 4 | |
| Shadow | 2 | |
| Snow | 1 | |

## Fixing the top causes

Puddles are not a perception mistake: the water is there. They are handled by the alert level, below. That leaves dry ground and the lens as the top two to fix.

**Tried in training, not adopted.** Invented fog, drops, lamp reflections and sun glare were added to the training photos, with and without Caltrans roads that have no water. The rule was written down first: find at least 22 of the 23 tuning floods with fewer than 6 false alarms.

| Model | Tuning floods | Tuning false alarms | Locked camera floods | Locked camera false alarms | Lens mistakes left (of 16) |
|---|---|---|---|---|---|
| Current | 22/23 | 6/73 | 37/38 | 26/125 | 16 |
| Lens effects | 22/23 | 8/73 | 38/38 | 25/125 | 16 |
| Lens effects, 8% dry roads | 20/23 | 6/73 | not scored | not scored | not scored |
| Lens effects, 17% dry roads | 20/23 | 4/73 | 31/38 | 7/125 | 6 |

The locked camera had already been used once, so its columns are a before and after, not a blind test. The last model does fix most lens mistakes, but it loses floods with shallow water. Missing a flood is worse than a false alarm that a person can dismiss, so none replaced the current model.

**Tested after an outside review, not adopted: "not sure" when the picture outside the road is blurred.** The idea was that a flood changes only the road, while a bad lens blurs everything. Sharpness outside the road was compared with the clear picture (`results/lens_gate.json`).

| Not sure below this share of usual sharpness | Locked floods still flagged | Locked false alarms | From the lens | Tuning floods still flagged |
|---|---|---|---|---|
| no gate | 37 | 26 | 15 | 17 |
| 0.5 | 37 | 23 | 12 | 17 |
| 0.6 | 36 | 22 | 11 | 17 |
| 0.7 | 32 | 21 | 10 | 15 |
| 0.8 | 28 | 20 | 9 | 13 |

Floods and bad lenses come with the same rain: flooded pictures are about as blurred as the false alarms (AUROC 0.55 on the locked camera, 0.43 on the tuning ones). The live service already says "not sure" below half the usual sharpness of the whole picture, so there is little left to gain. The tuning rows leave out seven pictures with no clear picture to compare with.

**Fixed in the live rules.** A live camera sees many pictures, so it does not have to trust one. An alert needs three high pictures in a row above a higher line that each camera learns. What the camera usually sees at that time of day while clear is taken off first.

Tagged mistakes from the recordings that are still wrong:

| Cause | One picture at a time | Live alert rules |
|---|---|---|
| Dry, pale ground | 20 of 20 | 2 of 20 |
| Puddle a car can pass | 12 of 12 | 2 of 12 |
| Glare | 8 of 8 | 0 of 8 |
| Lens | 1 of 1 | 0 of 1 |
| Shallow water missed | 8 of 8 | 2 of 8 |

- 37 of 41 false alarms no longer raise an alert.
- Lens problems are barely tested here, with a single picture. They remain the main open weakness.
- The alert line was chosen on one of these recordings, the one with most of the dry ground and puddle mistakes, so this flatters.
- Most of the gain comes from the higher line and the three in a row. The time-of-day part, added in this phase, removed one more false alert on one camera (3 to 2 in 113 hours) and lost no flood event.
- The price of the higher line: over the recordings it shows 17 of 21, 1 of 6 and 2 of 4 of the dataset's flood events. The quieter "some water" level stays sensitive for that reason.

No pictures are shown. Caltrans pictures are not republished in this project, and the recordings can show people and number plates.

Reproduce: `scripts/find_failures.py`, `scripts/before_after.py`.
