import numpy as np
import math
import cv2
import matplotlib.pyplot as plt

def compute_fbr(sss_blind_angle, roll, alt):
        """
        Compute the First Bottom Return (FBR) for left and right beams.

        Args:
            sss_blind_angle (float): Blind angle of the side-scan sonar (radians).
            roll (float): AUV roll angle (radians).
            altitude_compensated (float): Compensated altitude (meters).

        Returns:
            tuple: (right_fbr, left_fbr)
        """
        # Calculate the right beam FBR
        right_fbr = alt / math.cos(sss_blind_angle - roll) if sss_blind_angle - roll > 0 else alt
        left_fbr = alt / math.cos(sss_blind_angle + roll) if sss_blind_angle + roll > 0 else alt
        return right_fbr, left_fbr


def ll2ne(ll0, ll):
    lat0, lon0 = map(math.radians, ll0)  # Converti origine in radianti
    lat, lon = map(math.radians, ll)  # Converti coordinate in radianti
    
    # Parametri della Terra
    a = 6378137.0  # Semiasse maggiore (m)
    f = 1 / 298.257223563  # Schiacciamento
    
    # Calcolo dei raggi di curvatura
    Rn = a / math.sqrt(1 - (2 * f - f * f) * math.sin(lat0) ** 2)
    Rm = Rn * (1 - (2 * f - f * f)) / (1 - (2 * f - f * f) * math.sin(lat0) ** 2)
    
    # Differenze in latitudine e longitudine
    dlat = lat - lat0
    dlon = lon - lon0
    
    # Converti in metri
    north = dlat / math.atan2(1, Rm)
    east = dlon / math.atan2(1, Rn * math.cos(lat0))

    return np.array([north, east])


def ne2ll(ll0, ne):
    lat0 = ll0[0]
    lon0 = ll0[1]
    north = ne[0]
    east = ne[1]

    # Convert degrees to radians
    lat0 = math.radians(lat0)
    lon0 = math.radians(lon0)

    # Earth parameters
    a = 6378137.0  # Semi-major axis of the Earth (meters)
    f = 1 / 298.257223563  # Flattening factor

    # Calculate radii of curvature
    Rn = a / math.sqrt(1 - (2 * f - f * f) * math.sin(lat0) ** 2)
    Rm = Rn * (1 - (2 * f - f * f)) / (1 - (2 * f - f * f) * math.sin(lat0) ** 2)

    # Compute latitude and longitude differences
    dlat = north * math.atan2(1, Rm)
    dlon = east * math.atan2(1, Rn * math.cos(lat0))

    # Convert back to degrees
    lat = math.degrees(lat0 + dlat)
    lon = math.degrees(lon0 + dlon)

    return np.array([lat, lon])



def ne2ll_batch(ll0, north_array, east_array):
    # Convert origin to radians
    lat0_rad = np.radians(ll0[0])
    lon0_rad = np.radians(ll0[1])

    # Earth parameters
    a = 6378137.0
    f = 1 / 298.257223563

    # Radii of curvature
    sin_lat0 = np.sin(lat0_rad)
    e2 = (2 * f - f**2)
    Rn = a / np.sqrt(1 - e2 * sin_lat0**2)
    Rm = Rn * (1 - e2) / (1 - e2 * sin_lat0**2)

    # Convert displacements to radians
    dlat = north_array * np.arctan2(1, Rm)
    dlon = east_array * np.arctan2(1, Rn * np.cos(lat0_rad))

    # Add to origin, convert to degrees
    lat = np.degrees(lat0_rad + dlat)
    lon = np.degrees(lon0_rad + dlon)

    return np.stack([lat, lon], axis=-1)  # shape (N, 2)


def rotate_points(points, angle):

    # Clockwise rotation of points by an angle
    rotation_matrix = np.array([[np.cos(angle), -np.sin(angle)], 
                                [np.sin(angle), np.cos(angle)]])
    return np.dot(points, rotation_matrix)


def rpy2dcm(roll, pitch, yaw):

    R_roll = np.array([
        [1, 0, 0],
        [0, np.cos(roll), -np.sin(roll)],
        [0, np.sin(roll), np.cos(roll)]
    ])

    R_pitch = np.array([
        [np.cos(pitch), 0, np.sin(pitch)],
        [0, 1, 0],
        [-np.sin(pitch), 0, np.cos(pitch)]
    ])

    R_yaw = np.array([
        [np.cos(yaw), -np.sin(yaw), 0],
        [np.sin(yaw), np.cos(yaw), 0],
        [0, 0, 1]
    ])

    return np.dot(np.dot(R_yaw, R_pitch), R_roll)