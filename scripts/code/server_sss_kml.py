#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import json
import time
import threading
from datetime import datetime
from flask import Flask, send_from_directory

# === CONFIGURAZIONE ===
MISSION_DIR = "/home/alberto/zeno_ws/src/sss_interface/mission/"
MAP_DIR     = "/home/alberto/zeno_ws/src/sss_interface/mission/map"
JSON_DIR    = "/home/alberto/zeno_ws/src/sss_interface/mission/json"
KML_DIR     = os.path.join(MISSION_DIR, "kml")
INDEX_KML   = os.path.join(MAP_DIR, "index.kml")
NETWORK_LINK_FILE = os.path.join(MAP_DIR, "network_link.kml")
SERVER_PORT = 5000

app = Flask(__name__)

@app.route('/<path:filename>')
def serve_file(filename):
    """Serve i file KML nella directory kml."""
    return send_from_directory(KML_DIR, filename)


def create_network_link_once():
    """Crea solo una volta il file network_link.kml che punta a index.kml"""
    if os.path.exists(NETWORK_LINK_FILE):
        print(f"ℹ️  NetworkLink KML già presente → {NETWORK_LINK_FILE}")
        return

    index_path = os.path.abspath(INDEX_KML)
    content = f"""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://earth.google.com/kml/2.2">
<Document>
  <NetworkLink>
    <name>SSS Live Index</name>
    <open>1</open>
    <Link>
      <href>file://{index_path}</href>
      <refreshMode>onInterval</refreshMode>
      <refreshInterval>3</refreshInterval>
    </Link>
  </NetworkLink>
</Document>
</kml>
"""
    os.makedirs(os.path.dirname(NETWORK_LINK_FILE), exist_ok=True)
    with open(NETWORK_LINK_FILE, "w") as f:
        f.write(content)

    print(f"✅ Creato network_link.kml → {NETWORK_LINK_FILE}")
    print(f"🔗 Punta a index.kml → {index_path}")


def update_index_kml():
    """Aggiorna index.kml includendo tutti i file points_*.kml."""
    kml_files = sorted(
        [f for f in os.listdir(KML_DIR) if f.startswith("points_") and f.endswith(".kml")]
    )

    content = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://earth.google.com/kml/2.2">
<Document>
  <name>SSS KML Index</name>
"""
    for f in kml_files:
        file_path = os.path.abspath(os.path.join(KML_DIR, f))
        content += f"""  <NetworkLink>
    <name>{f}</name>
    <Link>
      <href>file://{file_path}</href>
      <refreshMode>onInterval</refreshMode>
      <refreshInterval>3</refreshInterval>
    </Link>
  </NetworkLink>
"""

    content += """</Document></kml>"""

    os.makedirs(KML_DIR, exist_ok=True)
    with open(INDEX_KML, "w") as f:
        f.write(content)

    print(f"📄 index.kml aggiornato con {len(kml_files)} file.")


def convert_json_to_kml(json_path):
    """Converte un file JSON in un nuovo file points_*.kml."""
    with open(json_path, "r") as f:
        data = json.load(f)

    kml_header = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://earth.google.com/kml/2.2">
<Document>
"""
    kml_footer = """</Document></kml>"""
    placemarks = ""

    for area in data.get("areas", []):
        area_id = area.get("id", "unknown")
        for p in area.get("points", []):
            lat = p.get("lat")
            lon = p.get("lon")
            placemarks += f"""  <Placemark>
    <name>{area_id}</name>
    <Point><coordinates>{lon},{lat},0</coordinates></Point>
  </Placemark>
"""

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    history_path = os.path.join(KML_DIR, f"points_{timestamp}.kml")

    os.makedirs(KML_DIR, exist_ok=True)
    with open(history_path, "w") as f:
        f.write(kml_header + placemarks + kml_footer)

    print(f"💾 Creato nuovo KML storico: {history_path}")

    # Aggiorna solo l'indice, non il network link
    update_index_kml()


def monitor_json_folder():
    """Controlla i file JSON nuovi nella mission e crea KML."""
    last_json = None
    last_mtime = 0
    while True:
        try:
            json_files = [f for f in os.listdir(JSON_DIR) if f.endswith(".json")]
            if json_files:
                newest = max(json_files, key=lambda f: os.path.getmtime(os.path.join(JSON_DIR, f)))
                newest_path = os.path.join(JSON_DIR, newest)
                newest_mtime = os.path.getmtime(newest_path)

                if newest != last_json or newest_mtime > last_mtime:
                    convert_json_to_kml(newest_path)
                    last_json = newest
                    last_mtime = newest_mtime
        except Exception as e:
            print(f"❌ Errore nel monitoraggio cartella: {e}")
        time.sleep(1)


def main():
    os.makedirs(KML_DIR, exist_ok=True)
    create_network_link_once()
    update_index_kml()

    threading.Thread(target=monitor_json_folder, daemon=True).start()

    print(f"🚀 Server Flask in esecuzione su http://localhost:{SERVER_PORT}")
    print("Apri in Google Earth Pro → File → Apri:")
    print(NETWORK_LINK_FILE)
    print("\n🛰️ Tutti i nuovi .kml appariranno automaticamente nel layer.")
    app.run(host="0.0.0.0", port=SERVER_PORT, debug=False)


if __name__ == "__main__":
    main()