#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import json

# Cartelle di input e output
INPUT_DIR = "/home/alberto/zeno_ws/src/sss_interface/mission"
OUTPUT_DIR = "/home/alberto/zeno_ws/src/sss_interface/mission/kml"

def json_to_kml(json_path, kml_path):
    """Converte un file JSON nel formato specificato in un file KML."""
    with open(json_path, 'r') as f:
        data = json.load(f)

    # Header e footer del KML
    kml_header = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://earth.google.com/kml/2.2">
<Document>
'''
    kml_footer = '''</Document>
</kml>
'''

    placemarks = ""

    # Ciclo su ogni area e punto
    for area in data.get("areas", []):
        area_id = area.get("id", "unknown")
        for p in area.get("points", []):
            lat = p.get("lat")
            lon = p.get("lon")

            placemark = '''  <Placemark>
    <name>{}</name>
    <Point>
      <coordinates>{},{},0</coordinates>
    </Point>
  </Placemark>
'''.format(area_id, lon, lat)

            placemarks += placemark

    # Scrittura del file KML
    with open(kml_path, 'w') as f:
        f.write(kml_header + placemarks + kml_footer)

    print("Creato KML: {}".format(kml_path))


def main():
    # Crea la cartella di output se non esiste
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    # Scansiona tutti i file JSON nella cartella di input
    for filename in os.listdir(INPUT_DIR):
        if filename.endswith(".json"):
            json_path = os.path.join(INPUT_DIR, filename)
            kml_filename = os.path.splitext(filename)[0] + ".kml"
            kml_path = os.path.join(OUTPUT_DIR, kml_filename)

            print("Convertendo: {}".format(json_path))
            json_to_kml(json_path, kml_path)

    print("✅ Conversione completata per tutti i file JSON.")


if __name__ == "__main__":
    main()
