"""One builder per collection: tools/collections/build_<id>.py.

Each builder downloads its own source, writes the GeoParquet, PMTiles or COG into
staging/publish/<group>/<id>/, and writes catalog/<group>/<id>/ through
marcommon.write_collection and marcommon.write_readme. Nothing under catalog/ is
edited by hand. tools/build_all.sh runs every builder here, then the icons, the
root catalog and the gates.

This file only marks the directory, so an empty collections/ does not break the
`pyflakes tools/collections/*.py` step in .github/workflows/ci.yml. The builders
are scripts, not modules: nothing imports them.
"""
