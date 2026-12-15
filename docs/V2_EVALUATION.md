# V2 synthetic map evaluation

All maps are original synthetic fixtures. These scores do not establish real-world accuracy or time savings.
Length sampled every ~4 pixels; match within 8 pixels and 15 degrees. Endpoint match uses authored nodes; extra splits can lower it. Null door precision means no predictions.

| Map | Wall coverage | False-positive length | Endpoint match | Door precision / recall | Segments | Seconds |
|---|---:|---:|---:|---|---:|---:|
| clean_dungeon | 100.0% | 2.0% | 94.4% | 100.0% / 100.0% | 9 | 0.578 |
| gridless | 100.0% | 0.4% | 87.5% | — / — | 8 | 0.029 |
| visible_grid | 100.0% | 2.0% | 94.4% | 100.0% / 100.0% | 9 | 0.032 |
| cave | 100.0% | 0.0% | 100.0% | — / — | 19 | 0.102 |
| ruins | 96.6% | 7.0% | 61.1% | 0.0% / — | 9 | 0.029 |
| furnished | 100.0% | 2.0% | 94.4% | 100.0% / 100.0% | 9 | 0.047 |
| painted_synthetic | 12.1% | 14.5% | 66.7% | — / 0.0% | 3 | 0.049 |
| scanned | 100.0% | 1.8% | 88.9% | 100.0% / 100.0% | 9 | 0.118 |
