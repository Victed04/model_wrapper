import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), os.path.pardir))
from model_wrapper.MODEL_FACTORY import MODEL_FACTORY
import json
import numpy as np

# Create Flap Internal Aero Lilipace model
model = MODEL_FACTORY.create(type="flap_internal_aero_lilipace")
model.load(version="pu120_1_2")

settings = {
    "engine_speed_UNIT_rpm": 12000.0,
    "flap_angle_UNIT_deg": 0.0,
    "ISA_delta_T_UNIT_K": 0.0,
    "pressure_altitude_UNIT_m": 3048.0,
    "equivalent_airspeed_UNIT_m_d_s": 63.3,
    "angle_of_attack_alpha_tilde_UNIT_deg": 0.0,
    "angle_of_sideslip_beta_tilde_UNIT_deg": 0.0,
    "degradation_effect_UNIT_none": 0.0,
    "malfunction_code_UNIT_none": 0,
    "malfunction_enable_UNIT_none": False,
    "enable_ground_effects_UNIT_none": False,
    "aircraft_pitch_UNIT_deg": 0.0,
    "aircraft_roll_UNIT_deg": 0.0,
    "aircraft_cg_distance_from_ground_UNIT_m": 1.85,
    "enable_installation_effects_UNIT_none": False,
    "enable_oei_effects_UNIT_none": False
}

model.set_settings(json_input=settings)
model.update_library()
model.step()

_, results = model.get_results(subset=["total_thrust_UNIT_N"])

print(
    f"\nTotal Thrust:\n{json.dumps(results, indent=2)}")
