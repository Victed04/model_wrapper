from ...BASE import REGISTRY_URL
from ...MODEL_BASE import MODEL_BASE, LOCKS
from ...helpers.conversions import *
from .EngineDeckLilium import Deck

import time
from typing import Dict, List, Union
import os
import requests
import zipfile
from glob import glob
import shutil


class ENGINE_DECK(MODEL_BASE):
    """
    Class for handling the Aero Engine Deck Model.

    The engine deck is installed as a python package called "engine_deck".
    """

    MODEL_NAME_PREFIX = "engine_deck"
    MODEL_FILE_BASE_NAME = "engine_deck"
    os_based_file_endings = {'posix': 'csv', 'nt': 'csv'}

    def __init__(self):
        # Call Model Base Ctor
        super().__init__()

        self.ncomponents = 1

        self.LIB_INPUT = {}
        self.LIB_OUTPUT = {}

        # Model solver step size
        # NOTE: Purely arbitrary for engine deck
        self.solver_step_size = 0.5

    def __del__(self) -> None:
        return super().__del__()

    def load_library(self, version: str):
        assert version in self.get_model_versions(
        ), f'Model version {version} not available for ENGINE_DECK.'

        self.VERSION = version
        self.MODEL_NAME = self.MODEL_NAME_PREFIX + "_" + version

        lib_path = self.get_lib_path(version=version)

        # Download model if not available locally
        if version not in self.get_model_versions(only_local=True):
            print(
                f'Engine deck {version} not available locally, downloading from registry.')

            directory = os.path.dirname(lib_path)
            os.makedirs(directory, exist_ok=True)

            r = requests.get(
                f'{REGISTRY_URL}/wrapper_model_download/engine_deck/{version}/library/{os.name}')

            if r.status_code == 200:
                with open(lib_path, 'wb') as f:
                    f.write(r.content)
            else:
                raise ImportError(
                    f"Failed to download model, status code: {r.status_code}")

        # Waiting until model is not locked anymore
        lock_id = self.MODEL_NAME
        while lock_id in LOCKS and LOCKS[lock_id]:
            time.sleep(0.001)
        LOCKS[lock_id] = True

        # Create engine deck object with associated CSV file input (=lib_path)
        try:
            self.LIB = Deck(
                lib_path)
            print(f"Loading {self.MODEL_NAME_PREFIX} version {version}.")
        except OSError:
            raise OSError(f"Could not load Model {version}.")

        print(f"Using solver step size {self.solver_step_size}.")

        # Parse model interface
        self.get_interface(version=version)

    def init(self):
        return super().init()

    def step(self) -> None:
        # TODO: step function should return an error string, which the GUI can capture
        assert self.LIB != None, "Engine Deck library is not loaded!"

        # Check whether all inputs are set
        for variable in self.input_variables.keys():
            assert variable in self.LIB_INPUT or hasattr(
                self.LIB, variable), f"Input variable {variable} missing in self.LIB_INPUT or in Library."

        # Call the engine deck
        try:
            # This assumes the order of variables in default_interface.json is the same as what is returned by the compute function.
            self.LIB_OUTPUT = {
                list(self.output_variables.keys())[i]: val for i, val in
                enumerate(self.LIB.compute(Vel_target=self.LIB_INPUT["eas"], VAN_target=self.LIB_INPUT["delta_van"], rpm_target=self.LIB_INPUT["rpm"]))}
        except Exception as e:
            raise RuntimeError(f"Error occured in ENGINE_DECK: step(): {e}")

    def terminate(self):
        return super().terminate()

    def allows_scenario_generator(self) -> bool:
        return False

    def set_library_value(self, variable, value, index=None):
        if index != None:
            assert index == 1, f"Engine deck only operates on size 1 arrays."

        key = self.get_input_key(variable=variable)
        if key == None:
            raise ValueError(
                f"Could not find key for {variable} in self.input_variables.")

        self.LIB_INPUT[key] = value
        if hasattr(self.LIB, key):
            setattr(self.LIB, key, value)

    def get_library_value(self, variable) -> List:
        key = self.get_output_key(variable=variable)
        if key == None:
            raise ValueError(
                f"Could not find key for {variable} in self.output_variables.")

        return [self.LIB_OUTPUT[key]]

    def get_module_path(self) -> str:
        return os.path.dirname(__file__)

    def get_lib_path(self, version: str, operating_system: str = os.name) -> str:
        lib_path = self.get_module_path() + \
            f'/model_src_{version}/{self.MODEL_FILE_BASE_NAME}.{self.os_based_file_endings[operating_system]}'

        return lib_path

    def compile(self, code_zipfile: str, version: str, scenario_zipfile: Union[str, None] = None) -> Dict:
        """Extracts code_zipfile and puts the engine deck to the correct place."""
        if not os.path.exists(code_zipfile):
            return {"API Message": f"Could not find file {code_zipfile}.", "success": False}
        if version in self.get_model_versions(only_local=False):
            return {"API Message": f"Model version {version} already available in the database", "success": True}

        lib_path = self.get_lib_path(version=version)
        output_dir = os.path.dirname(lib_path)

        # unzip the file
        with zipfile.ZipFile(code_zipfile, 'r') as zip_ref:
            zip_ref.extractall(output_dir)

        # search for a csv file and potentially rename it
        found_engine_deck = False
        for file in os.listdir(output_dir):
            if file.endswith(".csv"):
                found_engine_deck = True
                os.rename(os.path.join(output_dir, file),
                          os.path.join(output_dir, f"{self.MODEL_FILE_BASE_NAME}.{self.os_based_file_endings[os.name]}"))
                break

        # Clean-up local directory: zip files and unzipped folders
        items = [d for d in glob(os.path.join(output_dir, '*'))]
        for item in items:
            if os.path.isdir(item):
                shutil.rmtree(item)
            elif item.endswith('.zip'):
                os.remove(item)

        if found_engine_deck:
            return {"API Message": f"File {code_zipfile} uploaded and extracted.", "success": True}
        else:
            return {"API Message": f"File {code_zipfile} uploaded and extracted, but no CSV file could be found.", "success": False}
