# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from tools.export_track import export, segments

DEMO = Path(__file__).resolve().parents[1] / "examples/demo.csv"


class ExportTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.prefix = Path(directory.name) / "track"
        self.csv = self.prefix.with_suffix(".csv")

    def test_formats_and_no_overwrite(self):
        export(DEMO, self.prefix)
        gpx = ET.parse(self.prefix.with_suffix(".gpx"))
        kml = ET.parse(self.prefix.with_suffix(".kml"))
        self.assertEqual(len(gpx.findall(".//{*}trkseg")), 2)
        self.assertEqual(len(gpx.findall(".//{*}time")), 4)
        lines = kml.findall(".//{*}LineString/{*}coordinates")
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0].text.split()[0], "12.00000000,54.00000000")
        with self.assertRaises(FileExistsError):
            export(DEMO, self.prefix)

    def test_source_and_gap(self):
        self.csv.write_text(DEMO.read_text().replace("02Z,,,sim,0", "02Z,54,12,b,1")
                            .replace("04Z", "59Z"))
        self.assertEqual([len(s) for s in segments(self.csv)], [2, 1, 1, 1])
        export(self.csv, self.prefix)
        self.assertEqual(len(ET.parse(self.prefix.with_suffix(".kml")).findall(".//{*}Point")), 3)

    def test_invalid_input(self):
        for old, new in [("54.00000", "91"), ("01Z", "00Z"), (",1\n", ",0\n")]:
            self.csv.write_text(DEMO.read_text().replace(old, new))
            with self.assertRaises(ValueError):
                export(self.csv, self.prefix)
            self.assertFalse(self.prefix.with_suffix(".gpx").exists())
