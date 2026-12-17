# Portolan Conformance

Conformance means passing [rashid](https://github.com/portolan-sdi/rashid),
not claiming to conform, so it runs in CI:

```bash
python3 tests/test_conformance.py
```

That gate fails on any error-severity finding that is not listed below. The
global list `ACCEPTED` is empty and must stay empty. The per-collection list
`ACCEPTED_FOR` in `tests/test_conformance.py` holds pairs of a rule id and a
collection path. A pair needs a row here. A known deviation with an issue
number is a debt someone can pay off. A silently widened allow-list is a false
claim about what this catalog conforms to.

## The rashid version floor

The gate needs rashid `>=0.4.0,<0.5.0`. It reads `rashid --version` and fails
outside that range. It also fails when rashid is absent, and prints the install
command. A skip would report a green run for a catalog that no validator read.
The same range is in the CI install step.

## Accepted deviations

| Rule | Where | Why accepted | Tracking |
|---|---|---|---|
| PTL-AST-007 | `maritime-zones/marineregions-archipelagic-waters`, `-contiguous-zone-24nm`, `-eez-boundaries`, `-eez`, `-high-seas`, `-internal-waters`, `-territorial-sea-12nm` | VLIZ asks users not to rehost Marine Regions data. The maintainer holds the data until VLIZ answers. The collections carry metadata and no `data` asset. | [#9](https://github.com/portolan-mirrors/maritime-data-catalog/issues/9) |
| PTL-AST-007 | `maritime-zones/marineregions-iho-sea-areas` | Same hold. The IHO sea areas are a Marine Regions product, so the same VLIZ question applies. | [#9](https://github.com/portolan-mirrors/maritime-data-catalog/issues/9) |
| PTL-COL-004 | `shipping-traffic/worldbank-shipping-traffic-density` | The collection lists six COGs as collection-level assets. Rashid wants one item per scene. The fix needs the staged rasters and a builder rewrite. | [#10](https://github.com/portolan-mirrors/maritime-data-catalog/issues/10) |

Add a row here for every new pair in `ACCEPTED_FOR`. Both, or neither.
