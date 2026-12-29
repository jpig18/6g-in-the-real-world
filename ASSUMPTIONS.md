# Assumptions

Both streets use the same settings unless a row says otherwise. The comparison follows [Testolina et al.](https://arxiv.org/abs/2402.08649). Anything their paper does not state is a choice made here.

## Radio

| Item | Used | Why |
| --- | --- | --- |
| Simulator | Sionna RT 2.2.1 on a CPU | |
| Antennas | 1x1 at 3.5 GHz, 4x4 at 12.7, 8x8 at 28, vertical polarisation, 3GPP 38.901 elements, 12 degree downtilt | The paper prints an array of "~40 mm2". Read here as 40 mm on a side, because 40 square mm would not fit the arrays it describes |
| Beams | The sector facing Elm Street steers from -30 to +30 degrees in steps of 10. Each square takes its best beam | A single antenna cannot steer, so 3.5 GHz has one beam |
| Power | 44 dBm in every band | Sionna's default, not the permitted power |
| Noise | Thermal at 290 K plus 9 dB, over 100 MHz (3.5 GHz) or 400 MHz (12.7 and 28 GHz) | From the paper |
| Bounces | Up to 5 reflections, with scattering 0.3 (0 for metal). First-order diffraction | The paper includes scattering but not how much. Runs without it are in the results |
| Through walls | Off. Buildings, windows and signs are solid | |
| Receiver | 1.5 m above the ground, 0 dBi, one per square metre | |
| Rays | 12 million per beam and seed, 4 seeds | A second set of seeds moves the typical square by 0.05 to 0.06 dB |

## Street

- **Materials** come from the surface names in the 3D model, mapped to ITU radio materials: brick, wood, glass, metal, and concrete for the rest. Painted street objects are treated as metal. Anything labelled fabric is left out.
- **Buildings only** (called `box` in the code and results): city outlines raised to the 70th percentile of LiDAR building height. Ten of the 224 had too few points and got 8.5 m.
- **Only the 11 buildings facing the block change** between the versions. The model's background buildings have approximate heights. One of them stood about 5 m too tall between the antennas and the street, so both versions keep LiDAR boxes there.
- **Trees** stand where the model puts them, at its heights. Crown base and width come from federal aerial LiDAR. The model draws stock trees with leaves from about 1.5 m up, while the LiDAR says 2 to 5 m. Using the drawn shapes would raise the 12.7 GHz figure from 45% to 70%, so it matters.
- **Foliage loss** is Weissberger's in-leaf formula: 0.64, 0.93 and 1.16 dB per metre at 3.5, 12.7 and 28 GHz. That is lower than the roughly 1.8 dB per metre measured at 12 to 13 GHz by [Abbasi et al.](https://arxiv.org/abs/2412.17864) Sionna has no foliage model of its own, so this is added in `src/simulate.py`.

## Cell site

- **Position and directions** are from the permit: sectors at 60, 160 and 320 degrees, in two chimneys on the roof of 49 Davis Square. The positions were fitted to the city outline by hand, to within about half a metre.
- **Height** is the permit's 7'-4" above the lower roof, added to the LiDAR roof height. The permit's height above ground uses a different ground level.
- `data/antennas.csv` lists every antenna in the filing. Two aperture lengths look swapped there. They are copied as filed and noted.
