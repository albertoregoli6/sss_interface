#!/usr/bin/env python
# -*- coding: utf-8 -*-
import rospy

import cv2
import json
import os
import math
import numpy as np
import utils as ut
from datetime import datetime

from marta_msgs.msg import SideScanSonar
from marta_msgs.msg import NavStatus
from marta_msgs.msg import Altitude

class SideScanInterface(object):
    def __init__(self):
        rospy.init_node('sss_interface', anonymous=True)

        # Subscriber
        rospy.Subscriber("/drivers/sss", SideScanSonar, self.callback_sss)
        rospy.Subscriber("/nav_status", NavStatus, self.callback_navStatus, queue_size=10)
        rospy.Subscriber("/drivers/altitude", Altitude, self.callback_altimeter, queue_size=10)

        # NavStatus
        self.navStatus           = None
        self.first_navStatus     = True
        self.ll_origin           = None
        self.navStatusList       = []

        # Altitude
        self.altitude            = None

        # Parametri Sonar
        self.sss_mountaing_angle = rospy.get_param("/sss_interface/mounting_angle", 28)
        self.sss_beam_aperture   = rospy.get_param("/sss_interface/beam_aperture", 60)
        self.sss_n_samples       = rospy.get_param("/sss_interface/samples", 1000)
        self.sss_range           = rospy.get_param("/sss_interface/range", 25)
        self.K_b                 = rospy.get_param("/sss_interface/K_b", 0.08)
        self.K_g                 = rospy.get_param("/sss_interface/K_g", 0.15)
        self.sigma               = rospy.get_param("/sss_interface/sigma", 3)
        self.percent             = rospy.get_param("/sss_interface/percent", 1)
        self.sss_blind_angle     = math.pi/2 - math.radians(self.sss_beam_aperture/2) - math.radians(self.sss_mountaing_angle)
        
        # Parametri immagine
        self.image_height        = rospy.get_param("~image_height", 600)
        self.image_width         = rospy.get_param("~image_width", 2000)
        self.display_scale       = rospy.get_param("~display_scale", 0.5)

        # Immagine
        self.image               = None
        self.window_name         = "SSS Interface"
        cv2.namedWindow(self.window_name, cv2.WINDOW_AUTOSIZE)

        # Cartella salavataggio json
        self.save_dir = "/home/alberto/zeno_ws/src/sss_interface/mission/json"

        # Lista punti cliccati
        self.points_ll = []

        # Callback mouse
        cv2.setMouseCallback(self.window_name, self.mouse_callback)

    ####################################################################
    #                              FUNCTION                            #
    ####################################################################

    def TGV_sss_compensation(self, left_beam_data, right_beam_data):
        """
        Compensate the Time Varying Gain (TVG) for left and right beams.
        """
        samples = np.arange(1, self.sss_n_samples + 1)
        r = samples * self.sss_range / self.sss_n_samples

        # OLD GAIN FUNCTION
        gain_old = 1 + self.K_g * np.exp(-0.12 * (self.sss_range - r)) + self.K_b * (1 / (np.sqrt(2 * np.pi * self.sigma ** 2))) * np.exp(-(r - self.sss_range * 0.75) ** 2 / (2 * self.sigma ** 2))

        # TVG in dB: A*log(r) + B*r + C
        gain_db = 20 * np.log10(r+1) + 0.02 * r + 0

        # Normalize gain to a usable multiplier range
        gain = (gain_db - np.min(gain_db)) / (np.max(gain_db) - np.min(gain_db))
        gain = 0.8 + gain * 0.4  # scales gain to [0.8, 1.2]

        tvg_left  = gain * left_beam_data
        tvg_right = gain * right_beam_data

        max_val = max(np.percentile(tvg_left, self.percent), np.percentile(tvg_right, self.percent))
        tvg_left += max(0, max_val - np.percentile(tvg_left, self.percent))
        tvg_right += max(0, max_val - np.percentile(tvg_right, self.percent))

        return tvg_left, tvg_right
    
    # Funzione per convertire da Pixel a LL
    def pixel2LL(self, clicked_point):
        x_pixel, y_pixel     = clicked_point

        altitude_compensated = self.altitude * math.cos(self.navStatus[3])
        rotation_matrix      = ut.rpy2dcm(0.0, self.navStatus[4], self.navStatus[5])
        right_fbr, left_fbr  = ut.compute_fbr(self.sss_blind_angle, self.navStatus[3], altitude_compensated)

        slant_range         = (self.sss_n_samples - x_pixel) * self.sss_range / self.sss_n_samples

        # Coordinates in body frame
        if slant_range >= 0:
            ground = np.sqrt(np.clip(slant_range**2 - altitude_compensated**2, a_min=0, a_max=None))
            if slant_range < left_fbr:
                ground = 0
            body_point = np.array([0.0, -ground, 0.0])
        else:
            ground = np.sqrt(np.clip(slant_range**2 - altitude_compensated**2, a_min=0, a_max=None))
            if abs(slant_range) < right_fbr:
                ground = 0
            body_point = np.array([0.0,  ground, 0.0])

        # Transform to NED frame
        position_ne    = ut.ll2ne(self.ll_origin, self.navStatusList[y_pixel][:2])
        ned_body_point = np.dot(rotation_matrix, body_point)

        # NE position
        ne_point = (ned_body_point[:2].T + position_ne)

        # LL position
        point_ll = ut.ne2ll(self.ll_origin, ne_point)

        print("Click ({}, {}) → LL ({:.8f}, {:.8f})".format(x_pixel, y_pixel, point_ll[0], point_ll[1]))
        return point_ll
    
    # Callback eventi del mouse e calcolo punti di interesse in LL
    def mouse_callback(self, event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            self.points_ll.append(self.pixel2LL([x/self.display_scale, y]))
            # disegna un piccolo cerchio sull'immagine
            if self.image is not None:
                x_correct = int(x/self.display_scale)
                cv2.circle(self.image, (x_correct, y), 3, (0,0,255), -1)  # red

    # Funzione per scrittura del json
    def write_json(self, points_ll):
        # costruiamo la struttura JSON
        data = {
            "areas": []
        }

        for i, (lat, lon) in enumerate(points_ll, start=1):
            area = {
                "id": "point_%d" % i,
                "points": [
                    {"lat": lat, "lon": lon}
                ]
            }
            data["areas"].append(area)

        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

        if not os.path.exists(self.save_dir):
            os.makedirs(self.save_dir)


        filename = "points_%s.json" % timestamp
        filepath = os.path.join(self.save_dir, filename)

        # scriviamo su file
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)

        print ("✅ File JSON salvato come: {}".format(filename))

        return filepath

    # Funzione per convertire json in kml
    def convert_json_to_kml(self,json_path, output_dir):
        if not os.path.isfile(json_path):
            return None
        
        output_dir = output_dir + "/kml"

        # Cartella di output
        if output_dir is None:
            output_dir = os.path.dirname(json_path)

        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        # Nome del file KML
        base_name = os.path.splitext(os.path.basename(json_path))[0]
        kml_path = os.path.join(output_dir, base_name + ".kml")

        # Legge il JSON
        with open(json_path, 'r') as f:
            data = json.load(f)

        # Header e footer KML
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

        # Scrive il file KML
        with open(kml_path, 'w') as f:
            f.write(kml_header + placemarks + kml_footer)
            
        return kml_path

    # Funzione per il calcolo e salvataggio dei punti di interesse
    def calcolo_punti_interesse(self):
        key = cv2.waitKey(1) & 0xFF
        if key == ord("s"):  # salva punti su file
            if len(self.points_ll) > 0:
                json_path = self.write_json(self.points_ll)
                #kml_path  = self.convert_json_to_kml(json_path, self.save_dir)
            self.points_ll = []

        elif key == 27:  # ESC per uscire
            rospy.signal_shutdown("Chiusura utente")

    ####################################################################
    #                           CALLBACK ROS                           #
    ####################################################################

    def callback_navStatus(self, msg):
        lat   = msg.position.latitude
        lon   = msg.position.longitude
        depth = msg.position.depth
        yaw   = msg.orientation.yaw
        pitch = msg.orientation.pitch
        roll  = msg.orientation.roll
        self.navStatus = [lat, lon, depth, roll, pitch, yaw]

        if self.first_navStatus:
            self.ll_origin = [lat, lon]
            self.first_navStatus = False

    def callback_altimeter(self, msg):
        if msg is not None and msg.validity:
            self.altitude = msg.altitude; 

    def callback_sss(self, msg):
        
        ####################################################################
        #                           SSS WATERFALL                          #
        ####################################################################

        # Converti i due beam in numpy array 1D uint8
        left  = np.frombuffer(msg.left_beam.data, dtype=np.uint8).copy()[::-1]
        right = np.frombuffer(msg.right_beam.data, dtype=np.uint8).copy()

        tvg_left, tvg_right = self.TGV_sss_compensation(left, right)

        # Concatenali (sinistra + destra)
        row = np.concatenate((tvg_left, tvg_right))

        # Se l'immagine non è ancora inizializzata, creala
        if self.image is None:
            self.image = np.zeros((self.image_height, len(row)), dtype=np.uint8)

        # Sposta tutto giù di una riga
        self.image[1:, :] = self.image[:-1, :]
        # Inserisci la nuova riga in cima
        self.image[0, :] = row

        # Buffer dei NavStatus
        if self.navStatus is not None:
            self.navStatusList.insert(0, self.navStatus)

        if len(self.navStatusList) > self.image_height:
            self.navStatusList.pop()

        # Immagine
        # self.image   = cv2.cvtColor(self.image, cv2.COLOR_GRAY2BGR)
        width            = int(self.image.shape[1] * self.display_scale)
        self.display_img = cv2.resize(self.image, (width, self.image.shape[0]), interpolation=cv2.INTER_NEAREST)
        
        cv2.imshow(self.window_name, self.display_img)
        cv2.waitKey(1)

        ####################################################################
        #                             NEW POINTS                           #
        ####################################################################

        # Calcolo della posizione del punto di interesse
        self.calcolo_punti_interesse()

    ####################################################################
    #                             ROS SPIN                             #
    ####################################################################

    def spin(self):
        rospy.loginfo("Running sss interface")
        try:
            rospy.spin()
        except KeyboardInterrupt:
            rospy.loginfo("Shutting down ss interface")
        cv2.destroyAllWindows()

if __name__ == '__main__':
    interface = SideScanInterface()
    interface.spin()