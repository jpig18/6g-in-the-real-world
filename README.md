# Testing Real 6G Wireless Deployment Sites in a Digital Twin

[![Testing Real 6G Wireless Deployment Sites in a Digital Twin, the 38 second film](media/film.webp)](https://jpig18.github.io/6g-in-the-real-world/media/film.mp4)

**The latest research says most digital twin datasets rely on ["simplified, building-only environments"](https://arxiv.org/abs/2612.09180). So I simulated 6G on a real street twice: once with only the buildings, and once with the trees, storefronts, poles and materials too. On 45% of the sidewalk, the two answers were more than 6 dB apart.**

"Buildings only" means each building is its outline raised to one flat height, all concrete, with nothing else on the street.

[Click around the street, and see where the antenna points](https://jpig18.github.io/6g-in-the-real-world/) · [Watch the film](https://jpig18.github.io/6g-in-the-real-world/media/film.mp4) · [Get the numbers](results/comparisons.csv)

Built over the holidays by [John Pignato](https://github.com/jpig18) on [OpenStreet3D](https://openstreet3d.org) and NVIDIA's open-source [Sionna](https://github.com/NVlabs/sionna).

![Simulated signal on Elm Street: buildings only, the street in 3D, and the gap between them](media/chart.png)

## What I found

| | 3.5 GHz | 12.7 GHz | 28 GHz |
| --- | --- | --- | --- |
| Median SNR, buildings only | 48.9 dB | 42.9 dB | 38.9 dB |
| Median SNR, 3D street | 44.8 dB | 37.4 dB | 32.5 dB |
| **Sidewalk where they differ by more than 6 dB** | **37%** | **45%** | **51%** |

- **The gap grows with frequency.** That matters because 6G is headed up, into the 7 to 24 GHz range.
- **Trees do the most.** Add the same ten trees to the buildings-only version and the 12.7 GHz figure falls from 45% to 21%.
- **The other half is the street itself.** Storefronts, poles, signs and roof shapes still move the signal by more than 6 dB on 21% of the sidewalk.
- **Both versions have signal everywhere.** The site is only 100 to 230 m away, so this is about how strong it is, not whether you get any.

6 dB is a factor of four in power.

## Why this is important for the future of 6G wireless

6G is headed for higher frequencies, where trees, storefronts and poles change the signal more. **The higher 6G goes, the more the plan depends on the map.** Get the street wrong and you can put the antenna in the wrong place.

The physics is ready. Ray tracing is decades old, and Sionna already does it well. Detailed 3D streets have been the hard part, and now one is free to download.

The research points the same way:

- **Detail matters.** A December 2026 study built six versions of a street in Sionna, from bare buildings up to objects, foliage and real materials. In areas with trees, leaving out the foliage overestimated capacity "by a factor of 1.64 at 3.5 GHz and 1.87 at 60 GHz". It ran on a map from a driving simulator. Its conclusion: "the main cost of an HF DT lies in scene preparation", meaning a high-fidelity digital twin. ([Yildirim et al., 2026](https://arxiv.org/abs/2612.09180))
- **Simple maps fall short.** Researchers compared Sionna with real measurements in Rome, on OpenStreetMap buildings all 10 m tall and all concrete. They report that they "were not able to find easy-to-use 3D models of buildings in Rome". ([Manukyan et al., 2025](https://arxiv.org/abs/2507.19653))
- **Trees matter in this band.** Measurements in Los Angeles from 6 to 18 GHz found about 1.8 dB of extra loss per metre of foliage at 12 to 13 GHz, and note that such studies "remain rare". ([Abbasi et al., 2024](https://arxiv.org/abs/2412.17864))
- **Detailed streets can match reality.** NYU hand-corrected a campus model, added trees, lamp posts and signs, and checked its ray tracer against measurements at 6.75 and 16.95 GHz. ([Ying et al., 2025](https://arxiv.org/abs/2507.22027))

I'm not the first to simulate a detailed street. This one is real, scanned, labelled by material and open, and so is every step that follows. That means anyone working on 6G can test their ideas on a real street, from a laptop.

The method follows [Testolina, Polese and Melodia (2024)](https://arxiv.org/abs/2402.08649), who simulated these three bands across Boston from the city's 3D building data. This is one block, so it neither reproduces nor contradicts their results.

## What this does not show

- **Nothing here was measured.** Two simulations disagree. That shows the answer depends on the map, not which map is right. A walk down Elm Street with a receiver would settle it, and I'd love help with that.
- **It is one block,** 132 m long, with one cell site.
- **Trees are simple.** Each crown is an egg shape with a textbook loss per metre, in full leaf. In winter the gap would shrink towards the "no trees" rows in [the results](results/comparisons.csv).
- **No cars, people or awnings,** and no signal through walls.
- **12.7 GHz is not on air there.** The site's position and directions are from the permit. The antennas and power are the same generic ones in every run.

Every setting is in [ASSUMPTIONS.md](ASSUMPTIONS.md).

## Run it

Python 3.11 or newer. It took about 15 minutes on a 16-core laptop, with no graphics card.

```sh
git clone https://github.com/jpig18/6g-in-the-real-world && cd 6g-in-the-real-world
python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt

python src/scene.py       # downloads Elm Street and builds both versions
python src/simulate.py    # ten setups, three frequencies
python src/report.py      # tables, chart and the file behind the web page
python -m http.server     # then open http://localhost:8000
```

## What is in here

```
src/          build the scenes, simulate, report
data/         buildings, ground, trees and the permitted antennas
results/      signal at every square metre, and the comparisons
index.html    the page you can click
```

## Where the data comes from

| What | Source | Terms |
| --- | --- | --- |
| The 3D street | [OpenStreet3D](https://openstreet3d.org), built by Cyvl and contributors | CC BY 4.0 |
| Building outlines | [City of Somerville](https://data.somervillema.gov/d/uzdd-gyjv) | Public domain |
| Building heights, ground and tree crowns | US Geological Survey 3DEP LiDAR, `MA_CentralEastern_1_2021` | Public domain |
| Cell site | [Permit application for 49 Davis Square](https://s3.amazonaws.com/somervillema-live/s3fs-public/2025-09/DavisSq49_HP25-000079_ApplicationMaterials.pdf), City of Somerville, 2025 | Public record |

The film shows the scan behind the model and an earlier, more detailed build of the same block. Every number here comes from the public model.

Code is [MIT](LICENSE). This is a personal project. It isn't affiliated with or endorsed by NVIDIA, Verizon or the City of Somerville.
