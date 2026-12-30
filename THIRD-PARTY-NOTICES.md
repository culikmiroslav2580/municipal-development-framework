# Third-party components

The framework source uses separately installed dependencies. It conveys no third-party
datasets, source PDFs, fonts, compiled wheels or browser library. Source/data rights
belong to each consuming project and are separate from the framework's software licence.
The browser JavaScript and stylesheet in the package are corresponding project source.

| Dependency | Upstream licence family | Use |
| --- | --- | --- |
| DuckDB, PyYAML, jsonschema | MIT | Data queries, YAML, validation |
| Polars | MIT | Data normalization and aggregation |
| PyMuPDF | AGPL-3.0 or upstream commercial licence | Optional PDF extraction; this package uses the AGPL release |
| GeoPandas, Shapely, xlrd | BSD family | Optional geospatial and legacy tabular processing |
| pyproj, Pyogrio | MIT | Optional CRS and spatial I/O |
| PyArrow | Apache-2.0 | Optional Arrow and geospatial exchange |
| pytest, Ruff | MIT | Development tooling |

Native wheels may convey further upstream components (for example GEOS, PROJ and
GDAL). This repository only declares dependencies. Preserve each distribution's bundled
notices when redistributing a dependency or environment. Local package metadata and
licence texts were inspected for the dependency families used in the verification run.

## Portal photograph

`portal/assets/handlova-view.webp` (and its published copy) is a resized and
WebP-encoded version of [Handlová – panoramio.jpg](https://commons.wikimedia.org/wiki/File:Handlov%C3%A1_-_panoramio.jpg)
by **Branik P**, taken on 20 August 2010, licensed under
[Creative Commons Attribution-ShareAlike 3.0 Unported](https://creativecommons.org/licenses/by-sa/3.0/).
The photo is not part of the AGPL software or the project's own CC BY-SA 4.0
methodology. It is an archival image, not evidence of present-day land use.
See `portal/release.json` for hashes and the source-specific rights record.
