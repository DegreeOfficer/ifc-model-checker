import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "ifc_preflight.py"
FIXTURE = ROOT / "examples/synthetic-wall.ifc"


def run(*opts):
    return subprocess.run([sys.executable,str(SCRIPT),*map(str,opts)], capture_output=True,text=True)


class TestPreflight(unittest.TestCase):
    def test_bad_rule(self):
        self.assertEqual(run(FIXTURE,"--require-property","NoDot").returncode,2)

    @unittest.skipUnless(importlib.util.find_spec("ifcopenshell"),"requires IfcOpenShell")
    def test_mesh(self):
        proc = run(FIXTURE,"--geometry")
        self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["files"][0]["meshes_built"],1)

    @unittest.skipUnless(importlib.util.find_spec("ifcopenshell"),"requires IfcOpenShell")
    def test_findings(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder)/"negative.ifc"
            f.write_text(FIXTURE.read_text().replace("0000000000000000000002","0000000000000000000001").replace("#12,#11,$","#12,$,$"))
            proc = run(folder, "--require-property","Pset_Example.Serial")
            self.assertEqual(proc.returncode,1)
            codes = {i["code"] for i in json.loads(proc.stdout)["files"][0]["issues"]}
            self.assertEqual(codes,{"GUID_DUPLICATE","REPRESENTATION_MISSING","PROPERTY_MISSING"})
            self.assertIn("GUID_DUPLICATE",run(f,"--format","csv").stdout)

    @unittest.skipUnless(importlib.util.find_spec("ifcopenshell"),"requires IfcOpenShell")
    def test_unreadable_content_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder)/"invalid.ifc"
            f.write_text("not IFC")
            proc = run(f)
            self.assertEqual(proc.returncode,1)
            self.assertEqual(json.loads(proc.stdout)["files_failed"],1)
