# Data

Local frame: x along Elm Street, y to its left, z up, in metres. `z` in `trees.json` is across the street, as in OpenStreet3D.

- `buildings.json`: outline (City of Somerville, public domain) with ground and roof height (USGS 3DEP, public domain). `elm` marks the 11 that face the block, `guessed` marks a default height.
- `ground.npz`: ground height in centimetres on a 2 m grid (USGS 3DEP).
- `trees.json`: position and height from OpenStreet3D (CC BY 4.0), crown base and radius from USGS 3DEP. `points` is how many LiDAR points that rests on.
- `antennas.csv`: the antennas listed in the permit for 49 Davis Square.
