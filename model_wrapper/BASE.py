from abc import ABC, abstractmethod
from typing import Dict, List, Tuple
import os
import json

# Registry API
# LCx
# REGISTRY_URL = 'http://10.104.93.9:5200'
# LCs
REGISTRY_URL = 'http://10.16.2.200:8102'


class BASE(ABC):
    """Abstract base class for any kind of model / data."""

    def __init__(self):
        # fmt: off
        self.MODEL_NAME       = ""
        self.VERSION          = ""

        self.settings         = {}
        self.input_variables  = {}
        self.output_variables = {}
        self.basic_variables  = {}
        # fmt: on

    def __del__(self):
        pass

    @abstractmethod
    def load(self, version: str):
        """Load version {version}."""
        pass

    @abstractmethod
    def get_lib_path(self) -> str:
        """Path to the library / source data."""
        pass

    @abstractmethod
    def get_interface(self, version: str = "") -> Tuple[Dict, Dict]:
        """
        Loads the interface for the specified version. If no version is specified, 
        the default interface is loaded.
        """
        pass

    @abstractmethod
    def upload(self) -> Dict:
        """Upload function triggered by Model Registry API."""
        pass

    @abstractmethod
    def download(self, version: str, content: str, operating_system: str = os.name) -> Tuple[str, Dict]:
        """
        Download function triggered by Model Registry API.
        Collects a list of requested files to be downloaded and creates a zip file, returns
        the name of the zip file.
        """
        pass

    @abstractmethod
    def get_versions(self, only_local: bool = False, operating_system: str = os.name) -> Dict:
        """
        Collects a list of available model versions. If only_local = False, remote model versions
        available in the Registry will also be added to the list. Optionally, the operating_system
        can be specified.
        """
        pass

    @abstractmethod
    def get_components(self) -> List:
        """List of components that the model supports."""
        pass

    def get_basic_variables(self) -> Dict:
        """
        Function for retrieving a potential subset of input and output variables based on what has been
        specified as being a basic variable. 

        The base implementation takes all available inputs / outputs as basic variables, i.e. no subset is generated.
        """
        assert hasattr(
            self, 'input_variables') and self.input_variables, "Input variables not yet defined, please load the interface / model first."
        assert hasattr(
            self, 'output_variables') and self.output_variables, "Output variables not yet defined, please load the interface / model first."

        variables = {}
        variables["inputs"] = list(self.input_variables.keys())
        variables["outputs"] = list(self.output_variables.keys())

        self.basic_variables = variables

        # Append basic variables information to interface
        for key in self.input_variables.keys():
            self.input_variables[key]["basic"] = True
        for key in self.output_variables.keys():
            self.output_variables[key]["basic"] = True

        return variables

    def set_settings(self, json_input: json = None, file_input: str = "", update: bool = False):
        """Set settings from json or file source."""
        settings = {}
        if json_input != None:
            settings = json_input
        elif file_input != "" and os.path.exists(file_input):
            with open(file_input, 'r') as f:
                settings = json.load(f)

        if settings:
            if update:
                self.settings.update(settings)
            else:
                self.settings = settings
        else:
            raise ValueError("Could not set settings.")

    def print_settings(self):
        """Pretty-print settings."""
        print("Current settings:")
        print(json.dumps(self.settings, indent=2))

    def save_settings(self, file_out: str = ""):
        """Save settings to file."""
        if file_out == "":
            raise ValueError("No output file specified!")
        elif not self.settings:
            raise ValueError("Settings are empty!")

        with open(file=file_out, mode="w") as f:
            json.dump(self.settings, f, indent=2)

    def get_interface_path(self, version: str) -> str:
        """Function for returning the interface path for a specific version, empty string otherwise."""
        file_path = os.path.join(os.path.dirname(
            self.get_lib_path(version=version)), 'interface.json')
        if os.path.exists(file_path):
            return file_path
        else:
            return ""

    def get_input_variables(self, version: str = "") -> List:
        """Function for returning a list of internal input variable names."""
        inputs, _ = self.get_interface(version=version)

        variables = []
        for _, value in inputs.items():
            variables.append(value["name"])

        return variables

    def get_output_variables(self, version: str = "") -> List:
        """Function for returning a list of internal output variable names."""
        _, outputs = self.get_interface(version=version)

        variables = []
        for _, value in outputs.items():
            variables.append(value["name"])

        return variables

    def get_input_key(self, variable: str) -> str:
        """
        Returns the data key for a given internal variable name, returns None otherwise.
        """
        # Query by key
        if variable in self.input_variables:
            return variable

        # Query by internal variable name
        for key, inner_dict in self.input_variables.items():
            if inner_dict['name'] == variable:
                return key

        # No match
        return None

    def get_output_key(self, variable: str) -> str:
        """
        Returns the data key for a given internal variable name, returns None otherwise.
        """
        # Query by key
        if variable in self.output_variables:
            return variable

        # Query by internal variable name
        for key, inner_dict in self.output_variables.items():
            if inner_dict['name'] == variable:
                return key

        # No match
        return None

    def get_sweep_options(self) -> Dict:
        """Returns a dictionary of input sweep variables with key:name pairs"""
        sweep_options = {}
        for key, value in self.input_variables.items():
            if "gui_settings" in value:
                if "sweep" in value["gui_settings"]:
                    if value["gui_settings"]["sweep"]:
                        sweep_options[key] = value["name"]

        return sweep_options
