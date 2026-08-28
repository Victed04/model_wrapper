from ...BASE import REGISTRY_URL
from ...MODEL_BASE import MODEL_BASE, LOCKS
from ...helpers.conversions import *
from ...helpers.matlab_interface_parser import extract_datatypes

from ctypes import CDLL, Structure
import time
from typing import Dict, List, Union
import os
import requests
import zipfile
import json
from glob import glob
import shutil


class FLAP_AERO(MODEL_BASE):
    """Class for handling the Flap Internal Aero Simulink model."""

    os_based_file_endings = {'posix': 'so', 'nt': 'dll'}

    # Main Model Meta
    MODEL_NAME_PREFIX = "flap_aero"
    MODEL_FILE_BASE_NAME = "flap_aero"
    MODEL_EXTU_CLASS = "ExtU_flap_aero_T"

    # Scenario Generator Meta
    SCENARIO_MODEL_NAME = "flap_aero_scenario_generator"
    SCENARIO_EXTY = "flap_aero_scenario_generator_Y"

    def __init__(self):
        # Call Model Base Ctor
        super().__init__()
        self.ncomponents = 30

        # Model input/output shortcuts
        self.LIB_INPUT = None
        self.LIB_OUTPUT = None

        # Model solver step size
        # NOTE: Default overwritten by declaration in datatypes.py
        self.solver_step_size = 0.01

    def __del__(self) -> None:
        return super().__del__()

    def load_library(self, version: str):
        """Initialize the library and link LIB_INPUT / LIB_OUTPUT to library data structs."""
        assert version in self.get_model_versions(
        ), f'Model version {version} not available for FLAP_AERO.'

        self.VERSION = version
        self.MODEL_NAME = self.MODEL_NAME_PREFIX + "_" + version

        lib_path = self.get_lib_path(version=version)

        # Download model if not available locally
        if version not in self.get_model_versions(only_local=True):
            print(
                f'Version {version} not available locally, downloading from registry.')

            directory = os.path.dirname(lib_path)
            os.makedirs(directory, exist_ok=True)

            r = requests.get(
                f'{REGISTRY_URL}/wrapper_model_download/flap_aero/{version}/all/{os.name}')

            if r.status_code == 200:
                model_zipfile = os.path.join(directory, f"model_{os.name}.zip")
                with open(model_zipfile, 'wb') as f:
                    f.write(r.content)

                # unzip the file
                with zipfile.ZipFile(model_zipfile, 'r') as zip_ref:
                    zip_ref.extractall(directory)

                os.remove(model_zipfile)

            else:
                raise ImportError(
                    f"Failed to download model, status code: {r.status_code}")

        # Waiting until model is not locked anymore
        lock_id = self.MODEL_NAME
        while lock_id in LOCKS and LOCKS[lock_id]:
            time.sleep(0.001)
        LOCKS[lock_id] = True

        # Try to load the model version, dynamically include datatypes specification
        try:
            MODEL_BASE.set_library_state(
                namespace=self.MODEL_NAME, module_path=self.get_datatypes_path(version=version))
            self.LIB = CDLL(lib_path)
            print(
                f"Loading {self.MODEL_NAME_PREFIX} version {version}.")
        except OSError:
            raise OSError(f"Could not load {self.MODEL_NAME}.")

        # Link datastructs between class and library
        # fmt: off
        namespace             = MODEL_BASE._namespaces[self.MODEL_NAME]
        self.LIB_INPUT        = namespace.ExtU_flap_aero_T.in_dll(self.LIB, "flap_aero_U")
        self.LIB_OUTPUT       = namespace.ExtY_flap_aero_T.in_dll(self.LIB, "flap_aero_Y")
        # fmt: on

        # Initialize the library
        self.init()

        # Potentially overwrite default solver step size
        if hasattr(namespace, 'solver_step_size'):
            self.solver_step_size = namespace.solver_step_size
        print(f"Using solver step size {self.solver_step_size}.")

        # Parse model interface
        self.get_interface(version=version)

        # Load scenario generator data if present
        scenario_generator_data_path = self.get_scenariodata_path(
            version=version)
        if scenario_generator_data_path:
            print(f"Loading scenario generator data for {self.MODEL_NAME}.")
            with open(file=scenario_generator_data_path, mode="r") as f:
                scenario_generator_data = json.load(f)
                self.set_settings(json_input=scenario_generator_data)
                self.update_library()

    def init(self) -> None:
        assert self.LIB != None, "Flap Aero library is not loaded!"
        self.LIB.flap_aero_initialize()

    def step(self) -> None:
        assert self.LIB != None, "Flap Aero library is not loaded!"
        try:
            self.LIB.flap_aero_step()
        except Exception as e:
            raise RuntimeError(
                f"Error occured in FLAP_AERO: step(): {e}")

    def terminate(self) -> None:
        assert self.LIB != None, "Flap Aero library is not loaded!"
        self.LIB.flap_aero_terminate()

    def allows_scenario_generator(self) -> bool:
        return True

    def get_storage_location(self, structure, field_name):
        """
        Function for retrieving the storage location of a given "field_name" within a 
        potentially nested ctypes "structure".
        """
        for field, field_type in structure._fields_:
            if field == field_name:
                return f"{field}"

            # If the field type is another ctypes structure, recurse into it
            elif issubclass(field_type, Structure):
                sub_location = self.get_storage_location(
                    field_type, field_name)
                if sub_location:
                    return f"{field}.{sub_location}"

        return None

    def get_library_value(self, variable) -> List:
        return self.get_matlab_model_value(variable)

    def set_library_value(self, variable, value, index=None):
        self.set_matlab_model_value(variable, value, index)

    def get_module_path(self) -> str:
        return os.path.dirname(__file__)

    def get_lib_path(self, version: str, operating_system: str = os.name) -> str:
        lib_path = self.get_module_path() + \
            f'/model_src_{version}/{self.MODEL_NAME_PREFIX}.{self.os_based_file_endings[operating_system]}'

        return lib_path

    def get_basic_variables(self) -> Dict:
        """
        Function for retrieving a potential subset of input and or output variables based on what has been
        specified as being a basic variable. 
        """
        assert hasattr(
            self, 'input_variables') and self.input_variables, "Input variables not yet defined, please load the interface / model first."
        assert hasattr(
            self, 'output_variables') and self.output_variables, "Output variables not yet defined, please load the interface / model first."

        basic_input_structs = ["flap_aero_ic.flap.engine.engine_thermal"]
        basic_output_structs = ["flap_aero_values_out.aero",
                                "flap_aero_events_out.aero", "flap_aero_log.aero"]
        basic_input_variables = [
            "flap_aero_values_in.aero.equivalent_airspeed_UNIT_m_d_s",
            "flap_aero_values_in.aero.pressure_altitude_UNIT_m",
            "flap_aero_values_in.aero.delta_T_ISA_UNIT_K",
            "flap_aero_values_in.aero.aircraft_cg_dist_from_ground_UNIT_m",
            "flap_aero_values_in.aero.global_AoS_UNIT_deg",
            "flap_aero_values_in.aero.global_AoA_UNIT_deg",
            "flap_aero_values_in.aero.pitch_UNIT_deg",
            "flap_aero_values_in.aero.roll_UNIT_deg",
            "flap_aero_values_in.flap.engine.engine_motor.rotor_speed_cmd_UNIT_rpm",
            "flap_aero_values_in.flap.PVS.servo_motor.servo_position_cmd_UNIT_deg",
            "flap_aero_values_in.flap.flap_structure.v_dc_wing_flap_interface_UNIT_V",
            "flap_aero_events_in.flap.engine.engine_motor.enable_engine_dynamics",
            "flap_aero_parameters.flap.PVS.servo_motor.enable_servo_dynamics",
            "flap_aero_events_in.flap.engine.engine_thermal.engine_thermal_reset_temp_UNIT_none",
            "flap_aero_parameters.aero.malfunctions.malfunction.malfunction_code",
            "flap_aero_parameters.aero.malfunctions.custom_engine_health",
            "flap_aero_parameters.aero.malfunctions.custom_thrust_multiplier",
            "flap_aero_events_in.aero.enable_instantaneous_engine_failure",
            "flap_aero_parameters.aero.malfunctions.malfunction.malfunction_enable",
            "flap_aero_events_in.flap.engine.engine_thermal.engine_thermal_reset_temp_UNIT_none",
            "flap_aero_events_in.aero.enable_integration_effects.enable_ground_effects",
            "flap_aero_events_in.aero.enable_integration_effects.enable_installation_effects"
        ]
        basic_output_variables = ["---"]

        variables = {}
        variables["inputs"] = [key for key in self.input_variables.keys(
        ) if key.startswith(tuple(basic_input_structs+basic_input_variables))]
        variables["outputs"] = [key for key in self.output_variables.keys(
        ) if key.startswith(tuple(basic_output_structs+basic_output_variables))]

        self.basic_variables = variables

        # Append basic variables information to interface
        for key, value in self.input_variables.items():
            value["basic"] = True if key in self.basic_variables["inputs"] else False
        for key, value in self.output_variables.items():
            value["basic"] = True if key in self.basic_variables["outputs"] else False

        return variables

    def compile(self, code_zipfile: str, version: str, scenario_zipfile: Union[str, None] = None) -> Dict:
        if not os.path.exists(code_zipfile):
            return {"API Message": f"Could not find file {code_zipfile}.", "success": False}
        if version in self.get_model_versions(only_local=False):
            return {"API Message": f"Model version {version} already available in the database", "success": True}

        lib_path = self.get_lib_path(version=version)
        output_dir = os.path.dirname(lib_path)

        # Compile for Linux
        ret_dict = self.compile_matlab_model(
            output_dir=output_dir, code_zipfile=code_zipfile, scenario_zipfile=scenario_zipfile, operating_system='posix')
        if not ret_dict['success']:
            return ret_dict

        # Compile for Windows
        ret_dict = self.compile_matlab_model(
            output_dir=output_dir, code_zipfile=code_zipfile, scenario_zipfile=scenario_zipfile, operating_system='nt')
        if not ret_dict['success']:
            return ret_dict

        # Extract datatypes specifications dynamically
        extract_datatypes(base_directory=output_dir, base_file=f'{self.MODEL_FILE_BASE_NAME}.h',
                          input_struct="ExtU_flap_aero_T", output_struct="ExtY_flap_aero_T", write_file=True, write_interface=True)
        if not os.path.exists(os.path.join(output_dir, "datatypes.py")):
            return {"API Message": f"Flap Aero datatypes file does not exist.", "success": False}
        if not os.path.exists(os.path.join(output_dir, "interface.json")):
            return {"API Message": f"Flap Aero interface file does not exist.", "success": False}
        else:
            # check if interface is not empty
            interface_file = os.path.join(output_dir, "interface.json")
            interface = {}
            with open(file=interface_file, mode="r") as f:
                interface = json.load(f)

            if not interface:
                return {"API Message": f"Flap Aero interface file is empty.", "success": False}
            else:
                if "inputs" not in interface or not interface["inputs"]:
                    return {"API Message": f"Flap Aero interface 'inputs' are missing or empty.", "success": False}
                if "outputs" not in interface or not interface["outputs"]:
                    return {"API Message": f"Flap Aero interface 'outputs' are missing or empty.", "success": False}

        # Extract default model data through scenario generator and dump content to file
        if scenario_zipfile:
            scenario_generator_data = self.get_scenario_generator_data(
                version=version)

            if not scenario_generator_data:
                return {"API Message": f"Flap Aero scenario generator data is empty.", "success": False}

            with open(file=os.path.join(output_dir, "scenario_generator_data.json"), mode='w') as f:
                json.dump(scenario_generator_data, f, indent=2)

        # Clean-up local directory: zip files and unzipped folders
        items = [d for d in glob(os.path.join(output_dir, '*'))]
        for item in items:
            if os.path.isdir(item):
                shutil.rmtree(item)
            elif item.endswith('.zip'):
                os.remove(item)

        return {"API Message": f"File {code_zipfile} uploaded, extracted, compiled and datatypes generated.", "success": True}
