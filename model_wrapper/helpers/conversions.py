import numpy as np


def rpm_to_rads(x):
    """Converts RPM to RAD/s"""
    return x * 2.0 * np.pi / 60.0


def deg_to_rad(x):
    """Converts ° to RAD"""
    return x * np.pi / 180.0
