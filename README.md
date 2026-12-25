# Road flood watch

[![CI](https://github.com/Scribbler310/road-flood-watch/actions/workflows/ci.yml/badge.svg)](https://github.com/Scribbler310/road-flood-watch/actions/workflows/ci.yml)

> Prototype for sorting cameras for an operator. Not for public flood warnings or automatic road closures.

Watches road cameras a city already has and puts the few that show water on the road in front of an operator. It runs on one consumer graphics card. It was tried live on 20 road cameras at creek crossings in Austin, Texas, every three minutes, and is paused while permission is asked for.

**[Try the water finder on a picture](https://huggingface.co/spaces/Scribbler310/road-flood-watch)**, on Hugging Face. No sign-in needed.

![Water found by the model on three river pictures](docs/img/water_found.jpg)
*Water found by the model, in blue. Pictures: U.S. Geological Survey, public domain.*

**Why a camera?** For one road known to flood, a water level sensor is cheaper and works better at night. But many cities already have cameras up, and nobody can watch them all. This sorts them. A person still decides on closures.

**Why roads and not rivers?** River gauges already measure rivers well. Whether a particular road is under water is often known only when someone drives there.

## How it works

```mermaid
flowchart LR
  subgraph pc["Windows, graphics card"]
    P[Picture, in memory only] --> C{Can the road be seen?}
    C -- no --> N[Not sure]
    C -- yes --> W[Water map<br/>DINOv2 and a small head]
    W --> S[Water on the outlined road,<br/>minus what is usual there]
    S --> R[Three high in a row?]
  end
  G[USGS rain gauges] --> R
  X[City crossing status] --> R
  R --> D[(PostgreSQL)]
  subgraph docker["Docker Compose"]
    D --> A[FastAPI] --> B[React dashboard]
  end
  B -- "water or false alarm" --> A
```

1. A water finder marks water in the whole picture, about 21 ms each. It was trained on public flood photos with outlines.
2. The score is the mean chance of water inside a road outline drawn once per camera, minus what that camera shows when its road is clear.
3. Each camera learns its own alert line, but only while rain gauges and the city's crossing list say the road is clear, which lowers the risk of a slow flood being learned as normal. It can still happen if the gauges miss local rain and the city has not listed the crossing yet.
4. Two levels: "some water" is shown quietly, and an alert asks for a look. A dark, blurred or moved camera says "not sure", not "clear".

## Results

**One picture at a time.** The locked camera is in a different town, was never used for training or settings, and was scored once: 163 pictures over 29 days, 38 with water in the way. Brackets are 95% intervals from redrawing whole camera-days.

| Model | Floods found | False alarms | On wet roads | Water outline IoU, road camera | ms per picture |
|---|---|---|---|---|---|
| **Trained on public outlines (chosen)** | 37/38, 97% [90 to 100] | 26/125, 21% [9 to 35] | 22% | 0.30 | 21 |
| Same, without comparing to a clear picture | 37/38, 97% [90 to 100] | 36/125, 29% [16 to 43] | 30% | 0.30 | 21 |
| Same, plus dry roads in training, by day | 36/38, 95% [84 to 100] | 9/125, 7% [0 to 19] | 11% | 0.24 | 21 |
| Same, plus dry roads, day and night | 35/38, 92% [75 to 100] | 11/125, 9% [1 to 21] | 14% | 0.33 | 21 |
| Chosen, then gemma4:12b checks the flags | 21/38, 55% [35 to 74] | 6/125, 5% [0 to 15] | 11% | n/a | about 2,700 |
| gemma4:12b alone | 23/38, 61% [39 to 79] | 13/125, 10% [3 to 22] | 24% | n/a | 2,681 |
| EoMT, not trained here | 20/38, 53% [23 to 77] | 7/125, 6% [0 to 11] | 0% | 0.00 | 95 |
| CLIPSeg, not trained here | 4/38, 11% [3 to 22] | 31/125, 25% [12 to 39] | 19% | 0.31 | 29 |
| Grounding DINO and SAM 2.1, not trained here | 0/38 | 0/125 | 0% | 0.33 | 448 |

The setup was chosen on other cameras and written down before the locked one was scored. A row that looks better afterwards was not swapped in. IoU is on 35 pictures from one road camera on one day; on public photos like the training ones the chosen model scores 0.91. There it marks too little and not too much: 82% of what it marks is water, but it marks only 33% of the water outlined. The gemma4 rows are one model with one prompt, shown one picture at a time, and do not speak for vision-language models in general.

**On roads with no standing water,** 53 Caltrans cameras the model never saw: false alarms on 5 of 477 pictures by day (1% [0 to 3]) and 18 of 245 from dusk on (7% [2 to 14]).

**Over whole recordings, with the live rules.** These are three real streets in North Carolina. "Published" is the dataset's own label, which counts puddles a car can pass: of 13 pictures it calls flooded on the second street, our labels call 11 passable.

| Recording | Hours | Published flood events that raised an alert | Alerts outside them |
|---|---|---|---|
| Beach street, used to set the alert line | 271 | 17 of 21 | 15 |
| Corner, check | 163 | 1 of 6 | 0 |
| Waterfront, check | 113 | 2 of 4 | 2 |

By our own labels, the two check streets have only 4 pictures with water in the way. Alerts were on for 2 of them, and "some water" or an alert for all 4. That is too few for a rate.

**Against river gauges,** with no labels at all: the model sees more water when the gauge reads higher, mean correlation 0.52 [0.26 to 0.75] over 10 cameras and 232 pictures. It fails where the lens is fogged, where plants hide the water, or where the river already fills the view.

![Water seen against gauge height, ten rivers](docs/img/gauge.svg)

**Live in Austin:** the log ran for part of 25 December 2026 and is paused, because the camera site's terms do not allow automatic checks without permission ([docs/DATA.md](docs/DATA.md)). No flood happened in view, so there is no live detection result.

## What goes wrong

112 mistakes were looked at and tagged ([error analysis](results/error_analysis.md)). The largest groups were dry, pale ground (24), puddles a car can pass (23) and a fogged or wet lens (22). Judged one picture at a time, 41 tagged pictures from the recordings were false alarms. Under the live rules, 4 still are.

![Three river views that are hard for the model](docs/img/hard_views.jpg)
*Water marked by the model, in blue. Left: through a fogged lens it marks water where nothing can be made out. Middle: a barge covers the river, so less water is seen at the same level. Right: plants hide the river, and part of the water in the gap is missed. Pictures: U.S. Geological Survey, public domain. Road pictures are not shown, because they can include people and number plates.*

Training the model to ignore dirty lenses worked, but cost it shallow floods, so it was not used.

## Limits

- **No real flood seen live yet,** and few in the recordings.
- **One locked camera in one town.** The interval covers its days, not other places.
- **One person made the labels.** 20 repeated pictures got the same answer 20 times, but that flatters: of 87 pairs taken within 30 minutes on the locked camera, 14 first disagreed. After a clearer rule and a second look, 6 still do. No second person has labelled them.
- **A wet or fogged lens** is the main open weakness, and it comes with rain.
- **Night** is harder: false alarms on dry and wet roads rise from 1% to 7%.
- **Depth is not estimated.** One picture cannot show it reliably.
- **Austin needs permission.** The site's terms forbid copying its pictures and checking them automatically. None were saved, so a past alert has numbers but no picture.

## Run it

Needs Docker, Python 3.12 and, for the live part, a graphics card PyTorch can use. The full steps, including the ones that failed, are in [docs/GUIDE.md](docs/GUIDE.md).

```bash
bash scripts/make-env.sh          # random database password
docker compose up -d --build      # dashboard on http://localhost:8094
python scripts/monitor.py         # looks at the cameras, needs the weights and permission, see below
```

**Do not run `monitor.py` on the Austin cameras without written permission** from ATXfloods. The dashboard and the recorded floods work without it.

| Where | What |
|---|---|
| [docs/WRITEUP.md](docs/WRITEUP.md) | the short story, and a two-minute demo |
| [docs/RESULTS.md](docs/RESULTS.md) | the locked camera in detail |
| [docs/DECISIONS.md](docs/DECISIONS.md) | every choice and its reason, dated |
| [docs/DATA.md](docs/DATA.md) | sources and their terms |
| [docs/LABELS.md](docs/LABELS.md), [docs/EVAL_V2.md](docs/EVAL_V2.md) | what counts as water on the road, and the test set |

**Stack:** PyTorch on ROCm, DINOv2, FastAPI, PostgreSQL, React, Leaflet, Docker Compose, GitHub Actions.

## Credits and licences

| Source | Used for | Licence |
|---|---|---|
| Wang, Y. (2024). [Urban Flood Image Dataset](http://www.hydroshare.org/resource/24866122a6ee456c8f7c80aa87a9abcb), HydroShare. Its Deepflood and Sazara parts, and WebCOOS | training, and WebCOOS for testing outlines | CC BY 4.0 |
| Sazara, C., Cetin, M., Iftekharuddin, K. (2019). [Image Dataset for Roadway Flooding](https://doi.org/10.17632/t395bwcvbw.1), Mendeley Data | training | CC BY 4.0 |
| Goldstein, E., Farquhar, E., Anarde, K. (2025). [TinyCamML dataset](https://doi.org/10.5281/zenodo.16740295), Zenodo | testing and recordings | CC BY 4.0 |
| [DINOv2 with registers](https://huggingface.co/facebook/dinov2-with-registers-base), Meta | the model this one is trained from | Apache 2.0 |
| U.S. Geological Survey | river pictures, river and rain gauges | public domain |
| Caltrans | roads without standing water, not republished | see [docs/DATA.md](docs/DATA.md) |

Changes made to the training data: duplicates removed, pictures resized and cropped. No dataset pictures are in this repository except from the Geological Survey. The code is under the MIT licence. The weights are a changed version of DINOv2, trained on the first two sources.
