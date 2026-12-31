"""Read-only, local IFC batch preflight."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import sys

GUID = re.compile(r"[0-3][0-9A-Za-z_$]{21}")
SKIP = ("IfcFeatureElement", "IfcElementAssembly", "IfcVirtualElement")


def inspect_model(model, requirements=(), geometry=False, schema=False):
    from ifcopenshell.util.element import get_psets
    issues = []
    def issue(code, obj=None, detail=""):
        issues.append({"code": code, "id": obj.id() if obj is not None else None, "detail": detail})
    seen = {}
    for elem in model.by_type("IfcRoot"):
        gid = elem.GlobalId
        if not isinstance(gid, str) or not GUID.fullmatch(gid):
            issue("GUID_FORMAT", elem, str(gid))
        if gid in seen:
            issue("GUID_DUPLICATE", elem, f"also #{seen[gid]}")
        seen[gid] = elem.id()
    projects = model.by_type("IfcProject")
    if len(projects) != 1:
        issue("PROJECT_COUNT", detail=str(len(projects)))
    for project in projects:
        assignment = project.UnitsInContext
        if not any(getattr(u, "UnitType", "") == "LENGTHUNIT" for u in getattr(assignment, "Units", ())):
            issue("LENGTH_UNIT_MISSING", project)
    checked = skipped = meshes = 0
    if geometry:
        import ifcopenshell.geom as geom
        settings = geom.settings()
    for elem in model.by_type("IfcElement"):
        if any(elem.is_a(kind) for kind in SKIP):
            skipped += 1
            continue
        checked += 1
        if requirements:
            psets = get_psets(elem, psets_only=True, should_inherit=True)
            for name in requirements:
                pset, prop = name.split(".", 1)
                value = psets.get(pset, {}).get(prop)
                if value is None or isinstance(value, str) and not value.strip():
                    issue("PROPERTY_MISSING", elem, name)
        reps = getattr(getattr(elem, "Representation", None), "Representations", ()) or ()
        if not any(getattr(rep, "Items", ()) for rep in reps):
            issue("REPRESENTATION_MISSING", elem)
        elif geometry:
            try:
                shape = geom.create_shape(settings, elem)
                vertices = shape.geometry.verts
                if not vertices or not shape.geometry.faces or not all(math.isfinite(x) for x in vertices):
                    raise ValueError("no finite triangle mesh")
                meshes += 1
            except Exception as exc:
                issue("MESH_FAILURE", elem, str(exc))
    if schema:
        import ifcopenshell.validate as validator
        logger = validator.json_logger()
        validator.validate(model, logger, express_rules=True)
        for row in logger.statements:
            issue("SCHEMA_DIAGNOSTIC", detail=str(row.get("message", row)))
    return dict(schema=model.schema, elements_checked=checked, elements_excluded=skipped, meshes_built=meshes, issues=issues)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("paths", nargs="+", type=Path)
    cli.add_argument("--require-property", action="append", default=[], metavar="PSET.PROP")
    cli.add_argument("--schema", action="store_true", help="run native schema validation including EXPRESS rules")
    cli.add_argument("--geometry", action="store_true", help="try building a triangle mesh for each checked element")
    cli.add_argument("--format", choices=("json","csv"), default="json")
    args = cli.parse_args(argv)
    if any(not all(s.strip() for s in x.partition(".")[::2]) or "." not in x for x in args.require_property):
        cli.error("property rules must have form PSET.PROP")
    files = set()
    for path in args.paths:
        if path.is_file() and path.suffix.lower() == ".ifc":
            files.add(path.resolve())
        elif path.is_dir():
            files.update(p.resolve() for p in path.rglob("*") if p.is_file() and p.suffix.lower() == ".ifc")
        else:
            cli.error(f"not an IFC file or directory: {path}")
    if not files:
        cli.error("no .ifc files")
    try:
        import ifcopenshell
    except ImportError:
        cli.exit(2, "IfcOpenShell is required: install this package with its dependencies.\n")
    reports = []
    for path in sorted(files):
        try:
            report = inspect_model(ifcopenshell.open(str(path)), args.require_property, args.geometry, args.schema)
        except Exception as exc:
            report = {"issues":[{"code":"FILE_CHECK_FAILED","id":None,"detail":str(exc)}]}
        reports.append({"file":str(path), **report})
    failures = sum(bool(r["issues"]) for r in reports)
    if args.format == "json":
        print(json.dumps({"files_checked":len(files),"files_failed":failures,"files":reports}, ensure_ascii=False, indent=2))
    else:
        writer = csv.writer(sys.stdout)
        writer.writerow(["file","status","code","entity_id","detail"])
        for r in reports:
            for i in r["issues"] or [{}]:
                writer.writerow([r["file"],"fail" if i else "pass",i.get("code"),i.get("id"),i.get("detail")])
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
