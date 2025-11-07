#!/bin/bash

# Percorsi
WORKSPACE="/home/alberto/zeno_ws"
MISSION_DIR="$WORKSPACE/src/sss_interface/mission/map"
KML_FILE="$MISSION_DIR/network_link.kml"

# Attiva l'ambiente ROS
source /opt/ros/melodic/setup.bash
source "$WORKSPACE/devel/setup.bash"

# server kml
gnome-terminal -- bash -c "cd $WORKSPACE/src/sss_interface/scripts/code && python3.8 server_sss_kml.py; exec bash"

sleep 2

# SSS interface
gnome-terminal -- bash -c "roslaunch sss_interface sss_interface.launch; exec bash"

sleep 2

# Apri Google Earth Pro con il file network_link.kml
google-earth-pro "$KML_FILE" &