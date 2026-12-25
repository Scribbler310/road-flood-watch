# Data terms (read 2026-12-24)

- **TxDOT** (txdot.gov/discover/live-traffic-cameras.html): "TxDOT camera footage is not recorded. Traffic cameras are for real-time monitoring only." Process in memory only.
- **Caltrans** (dot.ca.gov/conditions-of-use): "In general, information presented on this website, unless otherwise indicated, is considered in the public domain." Camera pictures are not mentioned. Store locally, never publish.
- **USGS NIMS**: "for the most part, is in the public domain". Credit USGS.
- **ATXfloods**: the site has terms, found on 2026-12-25 (see "ATXfloods terms" below). They do not allow this use without permission. Do not fetch, store or publish. A few pictures were viewed once in Phase 0 and deleted.
- **FRED**: CC BY-NC-SA 4.0, access request needed.

## Added after the literature review (2026-12-24)

- **TinyCamML**, zenodo.org/records/16740295, CC BY 4.0, 13.28 GB, 17,448 files. Read without a full download: file list, plus about 30 sample pictures.
  - 8,724 files are in "flooded" folders. **5,340 of them are computer-painted floods** (`_flood_640.png`). The Zenodo page does not mention this.
  - Real flooded pictures from fixed cameras: 1,776 (CAM_BF_01 451 over 22 days, CAM_CB_01 107 over 5, CAM_CB_03 798 over 6, files named by timestamp 420 over 17). CAM_CB_01 and the timestamp files appear to show the same street.
  - By file name, about 1,590 source pictures appear in more than one of train, val and test. Do not use its split.
  - In the samples, "flooded" ranges from a covered road to a puddle beside a dry lane.
  - Only the pictures needed can be fetched from inside the zip, so the full download is not required.
- **Urban Flood Image Dataset** (Wang), HydroShare 24866122a6ee456c8f7c80aa87a9abcb, CC BY 4.0, 109 MB. 1,328 pictures with water masks: Deepflood 1,040, Sazara 253, WebCOOS 35. WebCOOS is one road camera on 30 Sep 2022. Many of the others look like news photos, so do not republish them.
- **Recife in-car floods**, Zenodo 24731889, CC BY 4.0, 2.7 GB, 2,543 frames. Masks were made by a model, not by hand. Not used: it is one 42-second video of one street.
- **Roadway Flooding**, Mendeley t395bwcvbw, CC BY 4.0, 441 pictures with masks.
- **floodX**, Zenodo 830501, CC BY 4.0, 1.97 GB. A flood training site, not public roads.

## Training masks after removing duplicates

| Source | Kept | Use |
| --- | --- | --- |
| Deepflood | 1,037 | train |
| Sazara | 253 | train |
| Roadway Flooding | 184 | train (254 of its 441 pictures are also in Sazara) |
| WebCOOS | 35 | test |

TinyCamML pictures can show people and number plates. They stay in data/, which git ignores, and are never published.

**ATXfloods terms (read 2026-12-25, https://www.atxfloods.com/terms, "Last Modified: 2/19/2023"):** the terms are those of Beholder Technology, LLC, and name its site beholderhq.com. The site itself is a partnership of the City of Austin, CAPCOG and nearby counties and cities. What matters here:

- Prohibited: "copying, distributing, or disclosing any part of the Service in any medium, including without limitation by any automated or non- automated “scraping”".
- Prohibited: "accessing any content on the Service through any technology or means other than those provided or authorized by the Service".
- Content may not be copied, publicly displayed or published except as the terms allow.
- `robots.txt` blocks nothing, but that is not permission.

Our reading, which is not legal advice: the monitor's automatic checks probably were not allowed, even slowly and with no picture saved. **The monitor was paused on 2026-12-25 and stays off until there is written permission.** Readings and times already taken are kept locally and not published.

Earlier notes said that no terms were found. That was wrong: the site's pages are empty until a browser runs their scripts, so plain requests showed no Terms link.

## Caltrans road pictures (from 2026-12-24)

60 cameras in six districts, one picture each every 40 minutes, up to 24 rounds. Stored in `data/caltrans/` only, never committed or published. Meant as dry and wet roads for training. No water masks. Each picture must be checked by eye before it counts as "no water". Checked up to 04:30 UTC on 2026-12-25 (DECISIONS 29).

## USGS river cameras (2026-12-25)

232 midday pictures from 10 cameras, September to December 2026, with gauge heights from the same service. Kept in `data/hivis/`, not in git. Five pictures are in `tests/frames/` and three of them, with water marked, in `docs/img/`. The river views used show no people. Credit: U.S. Geological Survey. Without a key, USGS allows 1,000 requests an hour per address.
