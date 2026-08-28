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


class FLAP_INTERNAL_AERO_LILIPACE(MODEL_BASE):
    """Class for handling the Flap Internal Aero Lilipace Simulink model."""

    os_based_file_endings = {'posix': 'so', 'nt': 'dll'}

    # Main Model Meta
    MODEL_NAME_PREFIX = "flap_internal_aero_lilipace"
    MODEL_FILE_BASE_NAME = "wrapper_flap_internal_aero_lilipace"
    MODEL_EXTU_CLASS = "ExtU_wrapper_flap_internal_aero_lilipace_T"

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
        ), f'Model version {version} not available for FLAP_INTERNAL_AERO_LILIPACE.'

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
                f'{REGISTRY_URL}/wrapper_model_download/flap_internal_aero_lilipace/{version}/all/{os.name}')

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
            raise OSError(f"Could not load Model {version}.")

        # Link datastructs between class and library
        # fmt: off
        namespace             = MODEL_BASE._namespaces[self.MODEL_NAME]
        self.LIB_INPUT        = namespace.ExtU_wrapper_flap_internal_aero_lilipace_T.in_dll(self.LIB, "wrapper_flap_internal_aero_lilipace_U")
        self.LIB_OUTPUT       = namespace.ExtY_wrapper_flap_internal_aero_lilipace_T.in_dll(self.LIB, "wrapper_flap_internal_aero_lilipace_Y")
        # fmt: on

        # Initialize the library
        self.init()

        # Potentially overwrite default solver step size
        if hasattr(namespace, 'solver_step_size'):
            self.solver_step_size = namespace.solver_step_size
        print(f"Using solver step size {self.solver_step_size}.")

        # Parse model interface
        self.get_interface(version=version)

    def init(self) -> None:
        assert self.LIB != None, "Flap Internal Aero Lilipace library is not loaded!"
        self.LIB.wrapper_flap_internal_aero_lilipace_initialize()

    def step(self) -> None:
        assert self.LIB != None, "Flap Internal Aero Lilipace library is not loaded!"
        try:
            self.LIB.wrapper_flap_internal_aero_lilipace_step()
        except Exception as e:
            raise RuntimeError(
                f"Error occured in FLAP_INTERNAL_AERO: step(): {e}")

    def terminate(self) -> None:
        assert self.LIB != None, "Flap Aero library is not loaded!"
        self.LIB.wrapper_flap_internal_aero_lilipace_terminate()

    def allows_scenario_generator(self) -> bool:
        return False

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
            f'/model_src_{version}/{self.MODEL_FILE_BASE_NAME}.{self.os_based_file_endings[operating_system]}'

        return lib_path

    def compile(self, code_zipfile: str, version: str, scenario_zipfile: Union[str, None] = None) -> Dict:
        if not os.path.exists(code_zipfile):
            return {"API Message": f"Could not find file {code_zipfile}.", "success": False}
        if version in self.get_model_versions(only_local=False):
            return {"API Message": f"Model version {version} already available in the database", "success": True}

        lib_path = self.get_lib_path(version=version)
        output_dir = os.path.dirname(lib_path)

        # Additional commands to add setter/getter functions for root-level inports/outputs (ExtU / ExtY)
        # NOTE: This is needed when integrating the DLL/SO into a C# code, as global structs cannot be directly linked
        model_mod_cmds = []
        model_mod_cmds.append(f'model="{output_dir}"')
        model_mod_cmds.append(
            'codepath=$(find "${model}" -name "' + f'{self.MODEL_FILE_BASE_NAME}.h' + '" | head -n 1 | xargs -I{} dirname "{}")')

        header_file_append = """
// Getter and Setter for the input structure
extern ExtU_wrapper_flap_internal_aero_lilipace_T wrapper_flap_internal_aero_lilipace_U_get();
extern void wrapper_flap_internal_aero_lilipace_U_set(ExtU_wrapper_flap_internal_aero_lilipace_T value);

// Getter for the output structure
extern ExtY_wrapper_flap_internal_aero_lilipace_T wrapper_flap_internal_aero_lilipace_Y_get();
        """

        c_file_append = """
// Getter and Setter for the input structure
extern ExtU_wrapper_flap_internal_aero_lilipace_T wrapper_flap_internal_aero_lilipace_U_get() {
    return wrapper_flap_internal_aero_lilipace_U;
}

extern void wrapper_flap_internal_aero_lilipace_U_set(ExtU_wrapper_flap_internal_aero_lilipace_T value) {
    wrapper_flap_internal_aero_lilipace_U = value;
}

// Getter for the output structure
extern ExtY_wrapper_flap_internal_aero_lilipace_T wrapper_flap_internal_aero_lilipace_Y_get() {
    return wrapper_flap_internal_aero_lilipace_Y;
}
        """

        model_mod_cmds.append(
            f'echo "{header_file_append.strip()}" >> $codepath/{self.MODEL_FILE_BASE_NAME}.h')
        model_mod_cmds.append(
            f'echo "{c_file_append.strip()}" >> $codepath/{self.MODEL_FILE_BASE_NAME}.c')

        # Compile for Linux
        ret_dict = self.compile_matlab_model(
            output_dir=output_dir, code_zipfile=code_zipfile, scenario_zipfile=scenario_zipfile, operating_system='posix', model_file_mod_cmds=model_mod_cmds)
        if not ret_dict['success']:
            return ret_dict

        # Compile for Windows
        ret_dict = self.compile_matlab_model(
            output_dir=output_dir, code_zipfile=code_zipfile, scenario_zipfile=scenario_zipfile, operating_system='nt', model_file_mod_cmds=model_mod_cmds)
        if not ret_dict['success']:
            return ret_dict

        # Extract datatypes specifications dynamically
        extract_datatypes(base_directory=output_dir, base_file=f'{self.MODEL_FILE_BASE_NAME}.h',
                          input_struct="ExtU_wrapper_flap_internal_aero_lilipace_T", output_struct="ExtY_wrapper_flap_internal_aero_lilipace_T", write_file=True, write_interface=True)
        if not os.path.exists(os.path.join(output_dir, "datatypes.py")):
            return {"API Message": f"Flap Internal Aero datatypes have not been extracted", "success": False}

        # Extract default model data through scenario generator and dump content to file
        if scenario_zipfile:
            scenario_generator_data = self.get_scenario_generator_data(
                version=version)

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
