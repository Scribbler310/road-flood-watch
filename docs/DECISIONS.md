# Decisions

## Plan v2, 2026-12-24, after the literature review. Waiting for approval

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

Phase 1 has not started.
