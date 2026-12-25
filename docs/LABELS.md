# Label definitions

**Road** means the paved surface cars drive or park on. Grass, sandy lots and sidewalks do not count.

| Key | Label | Meaning | Output it counts as |
| --- | --- | --- | --- |
| 1 | dry | No water on the road | road clear |
| 2 | wet | Dark or shiny from rain, but no standing water | road clear |
| 3 | puddle | Standing water only at the edge or in small patches. A car can pass without driving through it | road clear |
| 4 | part | A car using the road would have to drive through standing water, but some road is still visible | water on the road |
| 5 | covered | All or nearly all of the visible road is under water | water on the road |
| 0 | unsure | Too dark, blurred, blocked or bright to tell | not sure |

**R** marks raindrops or water on the lens. It can go with any label.

Edge cases:
- Shine is not water. Standing water usually hides the lane paint or shows a sharp mirror image with a clear edge.
- Paint that is visible under clear water still counts as water.
- At night, judge only what the lights show. If the road cannot be seen, press 0.
- Between 2 and 3, press 3 if you can point to a patch of water with a clear edge, otherwise 2. Both count as road clear. (Added after the first 20 labels.)
- Between 3 and 4, ask whether a car keeping its lane would touch the water. Go by where the water is, not how deep it looks: in the lane is 4 even if it may be shallow, avoidable at the edge is 3 even if it may be deep. (Depth note added during labelling.)

The page hides the dataset's own label and any model score, so they cannot sway the answer. Twenty pictures come up twice to measure how consistent the labels are.

## Second look at the locked camera (2026-12-24, proposed)

The locked camera shows parking bays beside a driving lane. The rules did not say which one decides between 3 and 4.
- Water only in the parking bays, driving lane clear: 3.
- Water reaching into the driving lane so that a car must drive through it: 4.
- Night shine or raindrops with no water edge you can point to: 2. If the road is blocked or cannot be judged: 0.
