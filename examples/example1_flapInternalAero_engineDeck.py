import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))
from model_wrapper.MODEL_FACTORY import MODEL_FACTORY
import json
import numpy as np

rpm_to_rads = 2.0 * np.pi / 60.0
deg_to_rad = np.pi / 180.0

# Common settings for flap internal aero and engine deck
# Perfect Match Settings (no interpolation within engine deck)
# rpm = 4000
# van_angle = 0.0
# pressure_altitude = -152.4
# Delta_T_ISA = -56.0
# airspeed = 0.0

# Flap Internal Aero GUI defaults
g = 9.81
mtow = 3175.0
rpm = 10000
van_angle = 0.0
pressure_altitude = 3048.
Delta_T_ISA = 0.0
airspeed = 63.3

print(f"Available models: {MODEL_FACTORY.available_models}\n")

# Create Flap Aero model
flap_aero = MODEL_FACTORY.create(type="flap_aero")
print(
    f"Available Flap Aero model versions: {flap_aero.get_model_versions()}")
flap_aero.load(version="7_1_0_S")

settings_flap_aero = {"flap_aero_values_in.aero.g_UNIT_m_d_s2": g,
                      "flap_aero_values_in.aero.equivalent_airspeed_UNIT_m_d_s": airspeed,
                      "flap_aero_values_in.flap.flap_structure.equivalent_airspeed_UNIT_m_d_s": airspeed,
                      "flap_aero_values_in.aero.delta_T_ISA_UNIT_K": Delta_T_ISA,
                      "flap_aero_values_in.aero.pressure_altitude_UNIT_m": pressure_altitude,
                      "flap_aero_values_in.aero.mass_UNIT_kg": mtow,
                      "flap_aero_values_in.aero.theta_dot_rotor_UNIT_rad_d_s": rpm * rpm_to_rads,
                      "flap_aero_values_in.aero.theta_dot_rotor_cmd_UNIT_rad_d_s": rpm * rpm_to_rads,
                      "flap_aero_values_in.flap.engine.ECU.rotor_speed_UNIT_rpm": rpm,
                      "flap_aero_values_in.flap.engine.engine_thermal.rotor_speed_UNIT_rpm": rpm,
                      "flap_aero_values_in.flap.engine.engine_motor.rotor_speed_cmd_UNIT_rpm": rpm,
                      "flap_aero_values_in.aero.VAN_angle_UNIT_rad": van_angle * deg_to_rad,
                      "flap_aero_ic.flap.flap_structure.servo_position_UNIT_deg": 0.0,
                      "flap_aero_values_in.flap.PVS.servo_motor.servo_position_cmd_UNIT_deg": 0.0}

flap_aero.set_settings(json_input=settings_flap_aero)
flap_aero.update_library()
flap_aero.step()

_, results_flap_aero = flap_aero.get_results(
    subset=["flap_aero_values_out.aero.mass_flow_rate_UNIT_kg_d_s"])


# Create Flap Internal Aero model
flap_internal_aero = MODEL_FACTORY.create(type="flap_internal_aero")
print(
    f"\nAvailable Flap Internal Aero model versions: {flap_internal_aero.get_model_versions()}")
flap_internal_aero.load(version="7_1_0_S")

settings_flap_internal_aero = {"g": g, "airspeed": airspeed, "Delta_T_ISA": Delta_T_ISA,
                               "pressure_altitude": pressure_altitude, "mtow": mtow, "rpm": rpm, "van_angle": van_angle}

flap_internal_aero.set_settings(
    json_input=settings_flap_internal_aero)
flap_internal_aero.update_library()
flap_internal_aero.step()

_, results_flap_internal_aero = flap_internal_aero.get_results(
    subset=["massflow"])

# Create Engine Deck model
engine_deck = MODEL_FACTORY.create(type="engine_deck")
print(
    f"\nAvailable Engine Deck model versions: {engine_deck.get_model_versions(only_local=False)}")
engine_deck.load(version="release_1_1")

settings_engine_deck = {"pressure_altitude": pressure_altitude,
                        "Delta_T_ISA": Delta_T_ISA, "airspeed": airspeed, "van_angle": van_angle, "rpm": rpm}

engine_deck.set_settings(json_input=settings_engine_deck)
engine_deck.update_library()
engine_deck.step()

_, results_engine_deck = engine_deck.get_results(subset=["massflow"])

print(f"\nFlap Aero results:\n{json.dumps(results_flap_aero, indent=2)}")
print(
    f"\nFlap Internal Aero results:\n{json.dumps(results_flap_internal_aero, indent=2)}")
print(f"\nEngine Deck results:\n{json.dumps(results_engine_deck, indent=2)}")
