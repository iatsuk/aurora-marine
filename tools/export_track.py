"""Export one UTC voyage from Aurora CSV to GPX 1.1 and KML 2.2."""
# SPDX-License-Identifier: Apache-2.0
import argparse
import csv
from datetime import datetime
from pathlib import Path
import xml.etree.ElementTree as ET


def segments(source, max_gap=30):
    previous = None
    current = []
    with Path(source).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"utc", "lat", "lon", "source", "fix"} <= set(reader.fieldnames or []):
            raise ValueError("Неполный заголовок CSV")
        for row in reader:
            instant = datetime.strptime(row["utc"], "%Y-%m-%dT%H:%M:%SZ")
            if previous and instant <= previous:
                raise ValueError("Нарушена последовательность UTC")
            valid = row["fix"] == "1"
            if row["fix"] not in ("0", "1"):
                raise ValueError("Ожидается fix 0 или 1")
            if current and (not valid or row["source"] != current[-1]["source"]
                            or (instant - previous).total_seconds() > max_gap):
                yield current
                current = []
            previous = instant
            if valid:
                lat, lon = float(row["lat"]), float(row["lon"])
                if not (-90 <= lat <= 90 and -180 <= lon <= 180 and row["source"]):
                    raise ValueError(f"Недостоверная позиция в строке {reader.line_num}")
                current.append(dict(row, lat=f"{lat:.8f}", lon=f"{lon:.8f}"))
    if current:
        yield current


def export(source, prefix):
    gpx = ET.Element("gpx", xmlns="http://www.topografix.com/GPX/1/1",
                     version="1.1", creator="Aurora Marine")
    track = ET.SubElement(gpx, "trk")
    kml = ET.Element("kml", xmlns="http://www.opengis.net/kml/2.2")
    document = ET.SubElement(kml, "Document")
    for group in segments(source):
        segment = ET.SubElement(track, "trkseg")
        mark = ET.SubElement(document, "Placemark")
        ET.SubElement(mark, "name").text = group[0]["utc"]
        geometry = ET.SubElement(mark, "LineString" if len(group) > 1 else "Point")
        ET.SubElement(geometry, "coordinates").text = " ".join(
            f"{p['lon']},{p['lat']}" for p in group)
        for p in group:
            point = ET.SubElement(segment, "trkpt", lat=p["lat"], lon=p["lon"])
            ET.SubElement(point, "time").text = p["utc"]
    if not len(track):
        raise ValueError("Нет достоверных точек")
    paths = [Path(f"{prefix}.{ext}") for ext in ("gpx", "kml")]
    for path in paths:
        if path.exists():
            raise FileExistsError(path)
    paths[0].parent.mkdir(parents=True, exist_ok=True)
    for path, root in zip(paths, (gpx, kml)):
        ET.indent(root)
        with path.open("xb") as stream:
            ET.ElementTree(root).write(stream, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    parser.add_argument("prefix")
    args = parser.parse_args()
    try:
        export(args.csv, args.prefix)
    except (ValueError, TypeError, OSError, csv.Error) as error:
        parser.error(str(error))
