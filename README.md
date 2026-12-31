# IFC Model Checker

A local, read-only batch preflight for IFC product libraries. Give it a folder:
it checks every plain .ifc file underneath, prints one machine-readable report
and returns a status code suitable for a build pipeline. It uses IfcOpenShell;
it is an opinionated reporting layer, not a new IFC parser or a substitute for
an IDS specification. No cloud account is required. The included wall is a
synthetic example written for this repository.

## Try it

In a Python 3.10+ virtual environment on a platform with an IfcOpenShell wheel:

    python -m pip install ".[schema]"
    ifc-preflight examples --geometry
    ifc-preflight examples --schema
    ifc-preflight examples --require-property Pset_WallCommon.Reference --format csv

The last command intentionally reports a missing property for the sample wall.
Pass multiple files or folders in one invocation. Repeat --require-property for
additional rules. JSON is the default output; CSV has a row for each finding or
one pass row per clean file. Redirect stdout to save either report. Exit codes:
0 passed enabled checks; 1 at least one file failed; 2 input/dependency error.
Reports include absolute paths; review before sharing externally.

## What is checked?

- Each IfcRoot must have a correctly formed 22-character compressed GUID, unique
  **within that file**. This does not check provenance or uniqueness across revisions.
- Exactly one IfcProject must be present, with a length unit. This does not audit
  conversion factors, physical dimensions, or consistency with real products.
- Each IfcElement needs at least one representation with items. Features such as
  openings, virtual elements, and assemblies are excluded: this policy is aimed
  at physical products, not every legitimate usage of IFC. A representation need
  not be a 3D body to pass the default check.
- Optional property rules require non-blank values on checked elements, including
  inherited type properties. Rules apply to all checked elements, not by class.
  False and zero are valid values. Property data types and engineering limits
  are not assessed.
- --geometry additionally asks IfcOpenShell to tessellate each included element
  and checks that triangle faces and finite vertex coordinates exist. This is
  not a collision, dimensional-accuracy, manufacturing, or watertightness test.
- --schema invokes IfcOpenShell's schema validator with EXPRESS rules enabled;
  its diagnostics are reported as findings. Both optional modes cost extra
  time. Use trusted IFC inputs; this program does not isolate native parsing
  or impose CPU/memory limits.

IFC4 is covered by the sample. IFC2X3/IFC4X3 support depends on the installed
backend and has not been verified by this fixture. IFCZIP is not supported.
There are no claims of external adoption, certification, or endorsements.

## Development

    python -m unittest discover -s tests -v

Tests use the included IFC or generate temporary damaged variants; no customer
models are distributed. A GitHub Actions workflow runs tests, but does not publish.
License: MIT (dependencies have their own licenses).

**По-русски:** локальная проверка папки IFC перед передачей заказчику.
Не заменяет инженерную приёмку и не изменяет исходные файлы.
