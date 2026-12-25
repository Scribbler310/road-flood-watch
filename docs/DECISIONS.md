# Decisions

## Plan v2, 2026-12-24, after the literature review. Approved 2026-12-24 with the two changes below

**What it is:** software that watches road cameras a city already has and puts the few that show water on the road in front of an operator. A person decides on closures. It does not issue public warnings.

**Why a camera:** where one road is known to flood, a level sensor is cheaper and works better at night. This is for cameras that are already installed, where nobody can watch every feed.

1. **Go.** The Phase 0 blocker was missing test pictures of flooded roads. TinyCamML has 1,776 real ones from fixed road cameras (see DATA.md). Limit: they come from about three places in coastal North Carolina, so results will not prove it works everywhere.
2. **Test on cameras never used in training.** All TinyCamML road cameras are held out. Its computer-painted floods and its own train/test split are not used.
3. **Relabel the test pictures.** The published "flooded" label includes small puddles beside a dry lane. About 300 pictures get our own labels.
4. **Three outputs:** road clear, water on the road, not sure. "Impassable" is dropped, because it depends on depth and one picture does not give a reliable depth.
5. **Pipeline:** find water in the whole picture, measure it inside a road outline drawn once per camera, and compare with a dry picture from the same camera. Then a vision-language model that fits the 16 GB GPU checks only the flagged pictures, seeing the dry and current pictures side by side. An alert needs several pictures in a row.
6. **Gauge ranking loss moves to optional.** It could learn dark, stormy pictures instead of water. River cameras also look little like roads.
7. **Live source: ATXfloods, in memory only** until the City of Austin's picture terms are known. The review advised saving every picture from the first hour. That is not done without permission. Scores and times can be kept.
8. **Main live number:** false alarms per camera per week, split into dry, wet and night. There may be no real flood while it runs, so flood detection is measured on the recorded pictures.
9. **Closure record: ATXfloods status changes**, because the DriveTexas service is empty.

## Changes made on approval

10. **Dry picture for Austin cameras: in memory only.** The first picture after start-up is not trusted, because the road could already be under water. A picture becomes the reference only when ATXfloods lists the crossing as open, no recent rain is reported nearby, and the model sees a clear road in several pictures in a row. One is kept for day and one for night, and both are lost on restart. Until there is one, the log says "no reference" and the second-stage check runs on the current picture alone.
11. **Log for every Austin picture, no image:** time, camera, model version, road-water share, whether a reference existed, second-stage answer, final output, ATXfloods status, and gaps when a camera was down. False alarms per camera per week need the hours watched, so gaps are recorded too.
12. **CAM_BF_01 is the locked test camera.** It is in a different town from the others, with 22 days of published flood labels. It is not used for training, thresholds or prompt wording, and is scored once at the end. CAM_CB_01 and the timestamp files show the same street, so both stay on the tuning side.
13. **300 labels, not a random draw:** 140 locked and 160 for tuning, spread over camera, day and night, published label, water score and lens rain. SigLIP2 sorts the pictures so rare kinds are included. Because of this, the mix does not match real life, so precision on this set is not the precision to expect live.

## Phase 1 choices

14. **Own labelling page instead of Label Studio or CVAT.** One key press per picture is all that is needed, and it hides the dataset's label.
15. **WebCOOS (35 pictures, one fixed road camera, one day) is kept out of training** to test water outlines.
16. **River camera pairs are left out of Phase 1**, because the gauge loss is now optional.

## Open for Phase 2

- The training sets hold almost only flooded pictures (1 of 1,474 has under 1% water). Dry and wet roads must be added or the model will see floods everywhere. Candidates: Caltrans road cameras, stored locally, and the TinyCamML dry camera I2024.

## While labelling (2026-12-24)

17. **Caltrans pictures for dry and wet roads:** 60 cameras in six districts, one picture each every 40 minutes for about 16 hours, to cover day and night. Local only. They have no water masks and will be checked by eye before any is used as "no water".
18. **Labelling stopped at 207 of 300 pictures,** because the pictures felt repetitive: they come from a handful of fixed views. The order was shuffled before labelling, so the 207 are a random part of the 300 and not an easier part. They cover 105 locked and 102 tuning pictures. The other 93 are marked `skip` in `labels/queue.json` and are not used. Cost: confidence intervals about 20% wider. The 20 repeats are still labelled, because they measure how steady the labels are. The stop was decided without looking at any answers.
19. **eval_v1 frozen with 207 pictures.** No label was changed after the check. Details and limits are in EVAL_V1.md. The weak point is 18 flooded pictures in the locked set. More can be labelled from the same camera as eval_v2, before any model is scored on it.
20. **60 more locked pictures for eval_v2,** chosen before any model is scored on that camera. Only pictures the dataset calls flooded, one per day in turn (`scripts/choose_extra.py`). The labeller knows this, which could nudge answers towards water. The rules in LABELS.md are unchanged.
21. **eval_v2 not frozen yet: labels clash on near-identical pictures.** Of 87 pairs of locked pictures taken within 30 minutes, 14 had different outputs. Some show real change, but others look the same. The 20 repeats had missed this (20 of 20 matched). Cause: the rules did not say whether water in the parking bays counts as water in the lane. Fix: a clearer rule, then a second look at those pictures and every locked "part" picture, in time order (`scripts/choose_review.py`). No model has been scored on this camera, so this cannot favour one.
22. **eval_v2 frozen with 267 pictures** after the second look: 38 with water in the locked set, up from 18. Clashing pairs fell from 14 to 6 of 87. See EVAL_V2.md.

## Phase 2 (started 2026-12-24)

23. **Backbone: DINOv2 base with registers** (Apache 2.0, no sign-up). DINOv3, SAM 3 and SAM 3.1 are gated on Hugging Face (checked 2026-12-24) and would need an access request by the user. The V-FloodNet weights are skipped: academic use only and an older design. The off-the-shelf comparisons are CLIPSeg, Grounding DINO with SAM 2.1, and EoMT trained on ADE20K.
24. **Road outlines are drawn by hand, one per camera view** (`config/views.json`). The cameras were moved: the locked one has two views and the timestamp camera three. On the locked camera the outline is the driving lane without the parking bays, to match the label rule.
25. **One clear picture per view, by day and by night where there is one.** Chosen by eye from pictures outside the test set, as an operator would when installing a camera. TIMESTAMP/B has none, because water stayed on its side street.
26. **Water score:** mean chance of water over a road outline, minus what the clear picture already showed at the same place. With two roads in view, the wetter one counts. (First version averaged both roads, which hid a flooded side street. Changed after looking at tuning pictures only.)
27. **Thresholds come from the tuning cameras only:** recall minus false alarm rate, lower threshold on a tie. "Not sure" labels are left out and counted. Intervals redraw whole camera-days.
28. **The locked camera is scored once, at the end of Phase 2,** with every table row fixed first. Until then `predict.py` and `ask_all.py` are run on `tune` only.
29. **7 of 60 Caltrans views are left out** of the "no water" training pictures: water in sight, no road, or no video. Checked by eye on four daytime pictures per camera, then on four night pictures per camera, plus ten through the day for the 12 wet or snowy ones. Four more cameras are left out after sunset, because the road cannot be seen. Pictures after 04:30 UTC on 2026-12-25 were not checked and are not used.
30. **Second check uses vision models already in Ollama.** An answer that cannot be read counts as "not sure", never as clear.
31. **The vision-language second check looks not worth keeping** (tuning cameras, 23 floods, six setups). As a second check none caught more floods than the water finder alone (22 of 23, 8% false alarms), and each takes about 3 s a picture. Scores are in `results/ask_*.json`. It stays in the table as something tried. Differences of one or two pictures could be chance.
32. **Caltrans roads are left out of training.** Two tries on the tuning cameras (23 floods, 73 clear). One third of each batch, daytime: 18 floods found, 3 false alarms. 15% with night and rain: 18 found, 1 false alarm. Without them: 22 found, 6 false alarms. The floods lost are mostly shallow water over part of a lane, which looks much like a wet road. A miss costs more than a false alarm here, so more misses are not worth it.
33. **Final setup, fixed before the locked camera is scored:** `masks_only`, compared with the clear picture, cut 0.0739, no second check. This has the best recall minus false alarm rate, the rule set at the start. Every other row in the table is there for comparison and cannot replace it afterwards. Of the six vision-language setups only gemma4:12b shown the picture alone is scored on the locked camera: it found the most floods on tuning, with the fewest false alarms among those.
34. **Locked camera scored once, 2026-12-24:** 37 of 38 floods, 26 of 125 false alarms (RESULTS.md). The setup is not changed because of it. CAM_BF_01 is now used up as a blind test: any later change needs new pictures for a fair score.

## Phase 3 choices (from 2026-12-24)

35. **The threshold problem was mostly one camera.** On 53 Caltrans cameras the model never trained on, with road outlines found by a scene model, the Phase 2 cut gave 1% false alarms by day (477 pictures) and 7% from dusk on (245). Caltrans pictures have no water on the road, so this says nothing about finding floods.
36. **Each camera learns its own alarm line:** 0.03 above the 95th percentile of its clear scores, never under the Phase 2 cut (0.074) and never over 0.30. It learns only while the crossing is not listed as closed and nearby gauges show under 1 mm of rain in 6 hours, so a slow flood cannot become normal. If rain data is missing, nothing is learned.
37. **Alerts need three high pictures in a row** (about 9 minutes) and end after five low ones, under half the line. The numbers are a starting point, to be checked on recordings.
38. **"Not sure" rules:** more than 40% of the road nearly black, under half the camera's usual sharpness, or the view shifted by more than 4% of its width three times in a row.
39. **Road outlines in Austin are drawn by the user** on a local page, from a scene model's suggestion. Phase 0 counted 17 road views but did not note which, and Austin pictures may not be saved to look again.
40. **The clear picture rule from decision 10 is slightly looser:** a picture may show up to the 0.30 ceiling, because some views always contain a bit of creek. A flooded road at start-up scores higher and is refused (tested).
41. **Closures:** ATXfloods only. USGS RTFI is left out, since only 2 of these cameras are within 1 km of one of its road points. TxDOT and live Caltrans polling are left out to keep to one city with a closure record.
42. **Operator verdict:** each alert can be marked "there is water" or "false alarm". Without saved pictures this is the only later record of which it was.
43. **Copied from highway-monitor** (own MIT code): `deploy/Dockerfile.web`, `web/tsconfig.json`, web package versions, `useJson` in `web/src/api.ts`, parts of `Map.tsx`, and the waiting-rows idea in `store.py`.
44. **CAM_BF_01 is now a development camera** (decision 34), so recordings from it may be used to set the alert rules.
45. **Replay uses TinyCamML recordings, not USGS river cameras.** They show real road floods every 6 minutes for days, under CC BY 4.0.
46. **Tried and dropped: narrowest dry gap.** Slicing the road and finding the widest dry strip in each slice was meant to tell a puddle at the side from water across the road. On the labelled tuning pictures AUROC was 0.81, against 0.96 for the plain average, so the average stays.
47. **Two levels.** On the TIMESTAMP recording (23 days, one street that floods with the tide, 21 published flood events) the single line at 0.074 found all 21 events but gave 51 alerts outside them, 32 a week. In the ones looked at, most showed real puddles left at a corner. Now 0.074 only shows "some water", and an alert needs 0.20: 17 of 21 found, 15 alerts outside them, 9 a week. Set on this recording alone, and committed before CAM_CB_03 and CAM_BF_01 were played.
48. **The other two recordings, rules unchanged:** against the dataset's labels, CAM_CB_03 found 1 of 6 flood events with no false alert in 163 hours, and CAM_BF_01 found 2 of 4 with 3 false alerts in 113 hours. The dataset's label is a poor yardstick for this: of 13 CAM_CB_03 pictures it calls flooded that we labelled, 11 are puddle, wet or dry by our rule. On TIMESTAMP, 8 pictures it calls not flooded have water in the way by ours.
49. **Against our own labels** (results/recordings.json): on the two check cameras alerts were on for 2 of 4 pictures with water in the way and 5 of 54 without. Four is too few to give a rate for finding floods.
50. **"Some water" no longer learns.** Its line had risen with the alert line and hid water in the way. This was changed after seeing the results above, so the scores that follow it are not a blind test. The Austin log is.
51. **Outlines drawn by hand, 2026-12-25.** All 27 Austin views were reviewed: 20 are watched and 7 show no usable road. Outlines cover the driving lanes, not the shoulder, because water collects on the shoulder first. As a check, a separate scene model found road under at least 89% of the outline on 17 of the 20 cameras. The lowest were 71% on one of the two roads at Marble Creek, 75% at Little Walnut Creek and 82% at Bull Creek LWC #1. Pictures were read in memory only.
52. **The real log starts on 2026-12-25 with these outlines.** The overnight trial used suggested outlines on 14 cameras: 2,857 readings in 10.7 hours, no alerts, and 10 "some water" readings, all at Marble Creek around dawn. Those readings were removed from the database so they do not mix with the real log. The city's closure records were kept.

## Phase 4 choices (from 2026-12-25)

53. **Error analysis uses 112 failures** of the chosen setup at the Phase 2 cut: every mistake on our labels (34), every false alarm on the checked Caltrans roads (29), and up to two per camera-day from the recordings (49 left after looking). In 32 more the dataset's label was wrong and the model was not, by our rules; 2 were unclear. Causes were tagged by eye by Claude, not by the person who labelled the test set (`labels/failures.csv`).
54. **Tried first, not kept:** a usual picture learned from many clear ones instead of one (fewer false alarms, but fewer floods found on the TIMESTAMP recording), sharpness of the road alone (rejects real floods too), and averaging two models (no better than one). Ignoring pictures with a wet lens is ruled out: 13 of 38 locked floods have drops on the lens.
55. **Fix to test:** training with invented fog, drops, lamp reflections and sun glare (`--lens`), with and without a small share of Caltrans roads. **Rule, written before scoring:** a new model replaces the current one only if, on the tuning cameras, it finds at least 22 of 23 floods with fewer than 6 false alarms of 73. The locked camera is used up, so its scores are shown as before and after, not as a blind test.
56. **Lens and dry road training: not adopted.** On the tuning cameras (23 floods, 73 clear), lens effects alone found 22 with 8 false alarms, with 8% dry roads 20 with 6, with 17% dry roads 20 with 4. None meets the rule in 55. On the used-up locked camera the last one cut false alarms from 26 to 7 of 125, but found 31 of 38 floods instead of 37. The same trade as in 32: what makes the model doubt fogged lenses and dry ground also makes it doubt shallow water.
57. **Usual water for the time of day: adopted, for the alert level only.** Each camera keeps small water maps from trusted clear pictures (about 5 days, one every 15 minutes, in memory). What the model usually sees within an hour of the same time (90th percentile) is taken off before the alert line is applied. This is aimed at sun glare and pale ground, which return every day. "Some water" does not use it, so nothing is hidden from the safety net. Rule: keep it only if no recording loses a found flood and false alerts fall.
58. **Result of 57 in the live code:** 5 alerts instead of 6 on CAM_BF_01, with 2 false instead of 3. No change on the other two recordings. No flood event or labelled picture lost. Small, but it meets the rule. The live log runs with it from 16:06 UTC on 2026-12-25.
59. **CI gate on five USGS river pictures** with outlines drawn by Claude, on a CPU. It fails if IoU drops more than 0.03 below 0.947. The weights are not in git: CI downloads `water.pt` (16-bit, 177 MB) from a release named `weights-v1`, so that release must exist before the check can pass.
60. **Gauge check instead of a gauge loss.** The ranking loss stayed optional (decision 6) and was not built. The gauges are used only as a test: mean Spearman 0.52 [0.26 to 0.75] over 10 cameras picked by how much their gauge moved.
61. **No thumbnails in the error analysis.** The brief allows Caltrans ones in one place and forbids publishing them in another. The stricter rule is followed.
