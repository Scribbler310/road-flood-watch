# Sorting the cameras when it rains

Austin publishes pictures from 27 cameras at creek crossings, and 20 of them show the road well enough to use. The pictures already exist. What is missing is someone looking at all of them at once, at 3 in the morning, in the rain.

Road flood watch looks at the cameras every three minutes and brings up the few that seem to have water on the road. It does not close roads or warn the public. An operator looks and decides.

## The hard part was not finding water

Models find water well. On public flood photos the one used here agrees with hand-drawn outlines at an IoU of 0.91. The hard part is the rest of the year: wet asphalt that shines, a lamp mirrored in the camera window, fog on the lens, a puddle beside a dry lane.

Two things helped more than a bigger model.

**Comparing a camera with itself.** Subtracting what the same camera shows on a clear day cut false alarms on an unseen camera from 36 to 26 of 125 pictures, and found the same 37 of 38 floods.

**Not trusting one picture.** Live, an alert needs three high pictures in a row above a line that the camera learned for itself. Of 41 false alarms studied in recordings, 4 still raise an alert under those rules.

## What did not work

- **A vision-language model as a second check.** It removed 20 of the 26 false alarms, and 16 of the 37 floods with them.
- **Teaching the model what dry roads look like.** Four versions were trained this way. On the tuning cameras they found 18 to 20 of 23 floods, against 22 without the dry roads. The floods lost were mostly shallow.
- **Trusting the dataset's labels.** Its "flooded" pictures include puddles a car can pass, and thousands are computer-painted. 267 pictures were labelled again by hand, under one rule: would a car keeping its lane drive through standing water?

## What is known, and what is not

A camera in another town was locked away until everything was decided, then scored once: 37 of 38 floods, 26 of 125 false alarms. One alternative turned out to have fewer false alarms there. It was not swapped in, because choosing on the test would have turned it into practice.

What is still unknown is how it does in a real Austin flood. The live log ran for part of 25 December 2026 with nothing flooded in view, and is paused until ATXfloods gives permission, because its terms do not allow automatic checks without it. If it resumes, the city's own closures are logged too, so there will be something to compare with when it rains hard.

## Two-minute demo

| Time | Show | Say |
|---|---|---|
| 0:00 | Dashboard, map of 20 crossings | These cameras exist already. Nobody can watch them all. |
| 0:20 | One camera's state, score line and rain | Each camera learns what clear looks like for itself, and only while gauges and the city say it is clear. |
| 0:40 | Recorded floods, beach street, 21 August 2024, press play | This is a recording. Watch the score rise with the water, then the alert after three pictures. |
| 1:10 | Waterfront street, 17 May 2022, the minutes before the alert | "Some water" came first here. It is the quiet level, so that shallow water is not hidden. |
| 1:25 | README results table | One camera locked away, scored once. 37 of 38 floods, 26 of 125 false alarms. |
| 1:45 | Error analysis | The weak spot is a wet lens. The fix that worked cost floods, so it was left out. |

Do not record the "Austin, live" page with pictures showing: the terms for those pictures do not allow it without permission.
