from .BASE import BASE, REGISTRY_URL
from .helpers.conversions import *
from .helpers.ssh import *
from typing import Dict, Tuple, List, Union, Callable
from abc import abstractmethod
from glob import glob
import json
import os
import importlib.util
import requests
import zipfile
import subprocess
import copy
from ctypes import CDLL
import shutil

# Library locks
LOCKS = {}


class MODEL_BASE(BASE):
    """Abstract model base class."""

    # Every model instance gets its own namespace
    _namespaces = {}

    # Model meta data
    MODEL_NAME_PREFIX = ""
    MODEL_FILE_BASE_NAME = ""
    os_based_file_endings = {}

    def __init__(self):
        # Call the Base Ctor
        super().__init__()

        self.LIB = None

    def __del__(self) -> None:
        """Call model terminate function and unlock model library."""
        if ('LIB' in self.__dict__ and self.LIB is not None):
            self.terminate()
            del self.LIB

            # Unlocking model library
            # NOTE: Putting a try/except here, as it is non-deterministic in which order
            #       the garbage collector cleans up objects / global variables, i.e.
            #       it might be that LOCKS does not exist anymore when trying to delete
            #       this object.
            try:
                lock_id = self.MODEL_NAME
                if lock_id in LOCKS and LOCKS[lock_id]:
                    LOCKS[lock_id] = False
            except:
                pass

    @abstractmethod
    def load_library(self, version: str):
        """Load the model library."""
        pass

    @abstractmethod
    def get_module_path(self) -> str:
        """Path to the module."""
        pass

    @abstractmethod
    def get_lib_path(self, version: str, operating_system: str = os.name) -> str:
        """Path to the library."""
        pass

    @abstractmethod
    def init(self):
        """Initialize the model library."""
        pass

    @abstractmethod
    def step(self) -> None:
        """Define the model library step function."""
        pass

    @abstractmethod
    def terminate(self):
        """Define the model library terminate function."""
        pass

    @abstractmethod
    def allows_scenario_generator(self) -> bool:
        """Defines if a model allows the use of a scenario generator."""
        pass

    def load(self, version: str):
        """Load the model library."""
        self.load_library(version=version)

    def get_versions(self, only_local: bool = False, operating_system: str = os.name) -> List:
        """
        Collects a list of available model versions. If only_local = False, remote model versions
        available in the Registry will also be added to the list. Optionally, the operating_system
        can be specified.
        """
        return self.get_model_versions(only_local=only_local, operating_system=operating_system)

    def upload(self, code_zipfile: str, version: str, scenario_zipfile: Union[str, None] = None) -> Dict:
        """Upload function triggered by Model Registry API."""
        return self.compile(code_zipfile=code_zipfile, version=version, scenario_zipfile=scenario_zipfile)

    def download(self, version: str, content: str, operating_system: str = os.name) -> Tuple[List, Dict]:
        """
        Download function triggered by Model Registry API.
        Returns a list of requested files to be downloaded.
        """
        allowed_content = ["library", "datatypes",
                           "interface", "scenariodata", "all"]

        if content not in allowed_content:
            return [], {"API Message": f"Requested content {content} unknown, available modes are {allowed_content}", "success": False}

        lib_path = self.get_lib_path(
            version=version, operating_system=operating_system)
        if content == "library":
            return [lib_path], {"API Message": "", "success": True}
        elif content == "datatypes":
            file_path = self.get_datatypes_path(version=version)
            if file_path != "":
                return [file_path], {"API Message": "", "success": True}
            else:
                return [], {"API Message": f"No datatypes file available for selected model '{type(self).__name__}'", "success": False}
        elif content == "interface":
            file_path = self.get_interface_path(version=version)
            if file_path != "":
                return [file_path], {"API Message": "", "success": True}
            else:
                return [], {"API Message": f"No interface file available for selected model '{type(self).__name__}'", "success": False}
        elif content == "scenariodata":
            file_path = self.get_scenariodata_path(version=version)
            if file_path != "":
                return [file_path], {"API Message": "", "success": True}
            else:
                return [], {"API Message": f"No scenario data file available for selected model '{type(self).__name__}'", "success": False}
        elif content == "all":
            all_files = []

            # library
            all_files.append(lib_path)

            # datatypes
            file_path = self.get_datatypes_path(version=version)
            if file_path != "":
                all_files.append(file_path)

            # interface
            file_path = self.get_interface_path(version=version)
            if file_path != "":
                all_files.append(file_path)

            # scenario generator data
            file_path = self.get_scenariodata_path(version=version)
            if file_path != "":
                all_files.append(file_path)

            return all_files, {"API Message": "", "success": True}

    def set_matlab_model_value(self, variable, value, index=None):
        assert hasattr(
            self, 'LIB_INPUT') and self.LIB_INPUT != None, f"LIB_INPUT of {self.MODEL_NAME_PREFIX} not properly linked."

        # Search for library key
        key = self.get_input_key(variable=variable)
        if key == None:
            raise ValueError(
                f"Could not find key for {variable} in self.input_variables.")

        # Get storage location of library variable
        if "storage_location" not in self.input_variables[key]:
            if '.' in key:
                self.input_variables[key]["storage_location"] = key
            else:
                # Search for it only once
                storage_location = self.get_storage_location(
                    structure=self.LIB_INPUT, field_name=key)
                if storage_location is not None:
                    self.input_variables[key]["storage_location"] = storage_location
                else:
                    raise ValueError(f"Could not find {key} in self.LIB_INPUT")

        try:
            self.LIB_INPUT.set(
                variable=self.input_variables[key]["storage_location"], value=value, index=index)
        except Exception as e:
            print(f'Input for {variable} not found in model: {str(e)}')
            raise ValueError(
                f'Input for {variable} not found in model: {str(e)}')

    @abstractmethod
    def set_library_value(self, variable, value, index=None):
        """Set value for variable in the library."""
        pass

    def get_matlab_model_value(self, variable, type='output') -> List:
        assert hasattr(
            self, f'LIB_{type.upper()}'), f"LIB_{type.upper()} of {self.MODEL_NAME_PREFIX} not properly linked."
        lib_bus = self.LIB_OUTPUT if type == 'output' else self.LIB_INPUT
        assert lib_bus is not None, f"LIB_{type.upper()} of {self.MODEL_NAME_PREFIX} is empty."

        # Search for library key
        vars = self.output_variables if type == 'output' else self.input_variables

        key = self.get_output_key(
            variable=variable) if type == 'output' else self.get_input_key(variable=variable)
        if key == None:
            raise ValueError(
                f"Could not find key for {variable} in self.{type}_variables.")

        # Get storage location of library variable
        if '.' in key:
            vars[key]["storage_location"] = key
        elif "storage_location" not in vars[key]:
            # Search for it only once
            storage_location = self.get_storage_location(
                structure=lib_bus, field_name=key)
            if storage_location is not None:
                vars[key]["storage_location"] = storage_location
            else:
                raise ValueError(
                    f"Could not find {key} in self.LIB_{type.upper()}")

        try:
            return lib_bus.get(variable=vars[key]["storage_location"])
        except Exception as e:
            print(f'Output for {variable} not found in model: {str(e)}')
            raise ValueError(
                f'Output for {variable} not found in model: {str(e)}')

    @abstractmethod
    def get_library_value(self, variable) -> List:
        """Get variable value from the library."""
        pass

    @abstractmethod
    def compile(self, code_zipfile: str, version: str, scenario_zipfile: Union[str, None] = None) -> Dict:
        """"Compile the model."""
        pass

    @staticmethod
    def set_library_state(namespace: str = "", module_path: str = "") -> None:
        """
        Set library state by loading the model-specific datatypes. A namespace with name
        "namespace" is created for the module specified through "module_path".
        """
        if namespace == "" or module_path == "":
            raise ValueError(
                f"Namespace {namespace} and/or module path {module_path} invalid.")
        if not os.path.exists(module_path):
            raise FileNotFoundError(
                f"File {module_path} not found, could not set library state.")

        def load_module_from_path(path, module_name):
            """
            Dynamically loads a module from a given path with importlib.
            """
            spec = importlib.util.spec_from_file_location(module_name, path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

        # Load namespace only once
        if namespace in MODEL_BASE._namespaces:
            return

        # Create new namespace
        MODEL_BASE._namespaces[namespace] = load_module_from_path(
            module_path, namespace)

    @staticmethod
    def parse_interface_file(interface_file: str, scenario_file: str = "") -> Tuple[Dict, Dict]:
        """
        Parses a given interface JSON file and returns inputs / outputs dicts.
        Optionally replaces model input defaults with scenario generator data.
        """
        if not os.path.exists(interface_file):
            raise FileNotFoundError(
                f"Provided interface file {interface_file} does not exist!")
        if scenario_file and not os.path.exists(scenario_file):
            raise FileNotFoundError(
                f"Provided scenario generator file {scenario_file} does not exist!")

        with open(interface_file, 'r') as f:
            interface = json.load(f)

        inputs = interface["inputs"]
        outputs = interface["outputs"]

        # Set conversion function for input/output variables
        for key, value in inputs.items():
            if "conversion" in value:
                conversion_func = value["conversion"]

                if conversion_func != "None":
                    try:
                        inputs[key]["conversion"] = eval(conversion_func)
                    except NameError:
                        raise NameError(
                            f"Conversion function {conversion_func} specified for {key} not available.")
                else:
                    inputs[key]["conversion"] = None
            else:
                inputs[key]["conversion"] = None

        for key, value in outputs.items():
            if "conversion" in value:
                conversion_func = value["conversion"]

                if conversion_func != "None":
                    try:
                        outputs[key]["conversion"] = eval(conversion_func)
                    except NameError:
                        raise NameError(
                            f"Conversion function {conversion_func} specified for {key} not available.")
                else:
                    outputs[key]["conversion"] = None
            else:
                outputs[key]["conversion"] = None

        # Replace default value with value from scenario generator
        if scenario_file:
            with open(scenario_file, 'r') as f:
                scenario = json.load(f)
            for key, value in inputs.items():
                if "gui_settings" in value and key in scenario:
                    if "type" in value["gui_settings"] and value["gui_settings"]["type"]:
                        # Reduce equal values list to single global value
                        if isinstance(scenario[key], list) and len(set(scenario[key])) == 1:
                            inputs[key]["gui_settings"]["default"] = scenario[key][0]
                        else:
                            inputs[key]["gui_settings"]["default"] = scenario[key]

        return inputs, outputs

    def get_model_versions(self, only_local: bool = False, operating_system: str = os.name) -> Dict:
        """
        Collects a list of available model versions. If only_local = False, remote model versions
        available in the Registry will also be added to the list. Optionally, the operating_system
        can be specified.
        """
        assert operating_system in ['posix', 'nt'] and operating_system in self.os_based_file_endings, f'Operating System {operating_system} not supported ' + \
            f'- currently only "posix" (Linux) and "nt" (Windows) allowed.'
        model_versions = {}

        model_folders = glob(self.get_module_path() +
                             f'/model_src_*', recursive=False)

        for folder in model_folders:
            if os.path.exists(os.path.join(folder, f"{self.MODEL_FILE_BASE_NAME}.{self.os_based_file_endings[operating_system]}")):

                model_version = str(os.path.basename(
                    folder)).replace("model_src_", "")
                model_versions[model_version] = os.path.exists(
                    os.path.join(folder, 'verify_success'))

        if not only_local:
            try:
                s = requests.Session()
                resp = s.get(
                    f'{REGISTRY_URL}/wrapper_model_get_versions/{self.MODEL_NAME_PREFIX}/{operating_system}')
                model_versions_remote = resp.json()
                model_versions.update(model_versions_remote)
            except:
                print(
                    f'Warning, registry query failed: {REGISTRY_URL}/wrapper_model_get_versions/{self.MODEL_NAME_PREFIX}/{operating_system}')

        return {key: model_versions[key] for key in sorted(list(model_versions.keys()))}

    def get_datatypes_path(self, version: str) -> str:
        file_path = os.path.join(os.path.dirname(
            self.get_lib_path(version=version)), 'datatypes.py')
        if os.path.exists(file_path):
            return file_path
        else:
            return ""

    def get_interface_path(self, version: str) -> str:
        file_path = os.path.join(os.path.dirname(
            self.get_lib_path(version=version)), 'interface.json')
        if os.path.exists(file_path):
            return file_path
        else:
            return ""

    def get_scenariodata_path(self, version: str) -> str:
        file_path = os.path.join(os.path.dirname(
            self.get_lib_path(version=version)), 'scenario_generator_data.json')
        if os.path.exists(file_path):
            return file_path
        else:
            return ""

    def get_interface(self, version: str = "") -> Tuple[Dict, Dict]:
        """
        Loads the interface for the specified version and returns:
            input_variables
            output_variables
        """

        # Default interface defintion
        default_interface_path = os.path.join(
            self.get_module_path(), "default_interface.json")
        file_path = default_interface_path
        scenario_path = ""

        # Potentially load model-specific interface definition
        version_specific_interface = False
        directory = os.path.dirname(self.get_lib_path(version=version))

        if version not in self.get_model_versions(only_local=True):
            print(
                f'Version {version} not available locally, downloading interface definition from registry.')

            r = requests.get(
                f'{REGISTRY_URL}/wrapper_model_download/{self.MODEL_NAME_PREFIX}/{version}/interface')
            try:
                if r.status_code == 200:
                    version_specific_interface = True

                    os.makedirs(directory, exist_ok=True)
                    file_path = os.path.join(directory, 'interface.json')

                    with open(file_path, 'w') as f:
                        f.write(r.content.decode('utf-8'))
                else:
                    print(
                        f"Interface definition file not found for model version {version}. Loading default interface definition.")
            except:
                print(
                    f'Warning, registry query failed: {REGISTRY_URL}/wrapper_model_download/{self.MODEL_NAME_PREFIX}/{version}/interface')

            r = requests.get(
                f'{REGISTRY_URL}/wrapper_model_download/{self.MODEL_NAME_PREFIX}/{version}/scenariodata')
            try:
                if r.status_code == 200:
                    os.makedirs(directory, exist_ok=True)
                    scenario_path = os.path.join(
                        directory, 'scenario_generator_data.json')

                    with open(scenario_path, 'w') as f:
                        f.write(r.content.decode('utf-8'))
                else:
                    print(
                        f"Scenario generator data not found for model version {version}.")
            except:
                print(
                    f'Warning, registry query failed: {REGISTRY_URL}/wrapper_model_download/{self.MODEL_NAME_PREFIX}/{version}/scenariodata')
        else:
            if self.get_interface_path(version=version):
                version_specific_interface = True
                file_path = self.get_interface_path(version=version)
            else:
                print(
                    f"Interface definition file not found for model version {version}. Loading default interface definition.")
            if self.get_scenariodata_path(version=version):
                scenario_path = self.get_scenariodata_path(version=version)
            else:
                print(
                    f"Scenario generator data not found for model version {version}.")

        # Load and parse interface / scenario file
        interface_file = file_path
        scenario_file = scenario_path

        with open(interface_file, 'r') as f:
            interface = json.load(f)

        inputs = interface["inputs"]
        outputs = interface["outputs"]

        # Replace internal variable names by those from default interface if possible
        if version_specific_interface:
            with open(default_interface_path, 'r') as f:
                default_interface = json.load(f)

            default_inputs = default_interface["inputs"]
            default_outputs = default_interface["outputs"]

            for default, specific in [(default_inputs, inputs), (default_outputs, outputs)]:
                for key, value in specific.items():
                    # Replace version-specific interface by default one
                    if key in default:
                        value["name"] = default[key]["name"]
                        if "conversion" in value and "conversion" in default[key]:
                            value["conversion"] = default[key]["conversion"]
                        if "gui_settings" in value and "gui_settings" in default[key]:
                            # do not overwrite gui settings if type of variable has changed
                            for guikey in ['type', 'length']:
                                if value[guikey] != default[key][guikey]:
                                    break
                            else:
                                value["gui_settings"] = copy.deepcopy(
                                    default[key]["gui_settings"])

        # Set conversion function for input/output variables
        for key, value in inputs.items():
            if "conversion" in value:
                conversion_func = value["conversion"]

                if conversion_func != "None":
                    try:
                        inputs[key]["conversion"] = eval(conversion_func)
                    except NameError:
                        raise NameError(
                            f"Conversion function {conversion_func} specified for {key} not available.")
                else:
                    inputs[key]["conversion"] = None
            else:
                inputs[key]["conversion"] = None

        for key, value in outputs.items():
            if "conversion" in value:
                conversion_func = value["conversion"]

                if conversion_func != "None":
                    try:
                        outputs[key]["conversion"] = eval(conversion_func)
                    except NameError:
                        raise NameError(
                            f"Conversion function {conversion_func} specified for {key} not available.")
                else:
                    outputs[key]["conversion"] = None
            else:
                outputs[key]["conversion"] = None

        # Replace default value with value from scenario generator
        if scenario_file:
            with open(scenario_file, 'r') as f:
                scenario = json.load(f)
            for key, value in inputs.items():
                if "gui_settings" in value and key in scenario:
                    if "type" in value["gui_settings"] and value["gui_settings"]["type"]:
                        # Reduce equal values list to single global value
                        if isinstance(scenario[key], list) and len(set(scenario[key])) == 1:
                            inputs[key]["gui_settings"]["default"] = scenario[key][0]
                        else:
                            inputs[key]["gui_settings"]["default"] = scenario[key]

        # Set members
        self.input_variables = inputs
        self.output_variables = outputs

        # Get basic interface variables
        self.get_basic_variables()

        return self.input_variables, self.output_variables

    def update_library(self, only: Union[str, set, list] = "") -> None:
        """Update model settings in the library."""
        subset = set(key for key in self.settings if key != 'version')
        if isinstance(only, str):
            if only:
                subset = set([only])
        elif isinstance(only, set):
            if only:
                subset = only
        elif isinstance(only, list):
            if only:
                subset = set(only)
        else:
            raise ValueError(
                "Specified subset in update_library must be of type 'str', 'set' or 'list'.")

        def update_library_value(variable: str, length: int, conversion_func: Union[None, Callable]) -> None:
            if length > 1:
                if isinstance(self.settings[variable], list):
                    if length != len(self.settings[variable]):
                        raise ValueError(
                            f"Expected '{variable}' list of length '{length}', but got {len(self.settings['variable'])}.")
                    else:
                        values = self.settings[variable]
                else:
                    values = length * [self.settings[variable]]

                # Apply conversion
                values = values if conversion_func is None else [
                    conversion_func(val) for val in values]

                # Set library values
                for i in range(length):
                    self.set_library_value(
                        variable=variable, value=values[i], index=i)

            else:
                if isinstance(self.settings[variable], list):
                    # NOTE: Taking the first value
                    value = self.settings[variable][0]
                else:
                    value = self.settings[variable]

                 # Apply conversion
                value = value if conversion_func is None else conversion_func(
                    value)

                # Set library values
                self.set_library_value(variable=variable, value=value)

        # Update model settings in library
        for variable in subset:
            if variable not in self.settings:
                raise ValueError(
                    f"Variable {variable} not found in self.settings.")

            key = self.get_input_key(variable=variable)
            if key == None:
                raise ValueError(
                    f"Could not find key for {variable} in self.input_variables.")

            name = self.input_variables[key]["name"]
            length = self.input_variables[key]["length"]

            # Apply conversion function only if variable is accessed by "name", not "key"
            conversion_func = self.input_variables[key]["conversion"] if variable == name else None

            update_library_value(
                variable=variable, length=length, conversion_func=conversion_func)

    def get_results(self, subset: Union[str, set, list] = "") -> Tuple[Dict, Dict]:
        """
        Get model results. Model results are always returned together with model settings.
        If no 'subset' is specified, all available output variables are returned.

        Results are always returned as a list independent of the length of the data.
        """
        subset_tmp = set(key for key in self.output_variables)
        if isinstance(subset, str):
            if subset:
                subset_tmp = set([subset])
        elif isinstance(subset, list):
            if subset:
                subset_tmp = set(subset)
        elif isinstance(subset, set):
            if subset:
                subset_tmp = subset
        else:
            raise ValueError(
                "Specified subset in get_results must be of type 'str', 'set' or 'list'.")

        subset = subset_tmp

        def get_result(variable: str, conversion_func: Union[None, Callable]) -> list:
            result = self.get_library_value(variable=variable)

            if not isinstance(result, list):
                raise TypeError(
                    "Result from library must be returned as a list.")

            if conversion_func is not None:
                result = conversion_func(result)

            return result

        # Retrieve subset or all model data
        output = {}
        for variable in subset:
            key = self.get_output_key(variable=variable)
            if key == None:
                raise ValueError(
                    f"Could not find key for {variable} in self.output_variables.")

            name = self.output_variables[key]["name"]

            # Apply conversion function only if variable is accessed by "name", not "key"
            conversion_func = self.output_variables[key]["conversion"] if variable == name else None

            output[variable] = get_result(
                variable=variable, conversion_func=conversion_func)

        return copy.deepcopy(self.settings), output

    def get_components(self) -> List:
        components = [i for i in range(self.ncomponents)]

        return components

    def compile_matlab_model(self, output_dir: str, code_zipfile: str, scenario_zipfile: Union[str, None] = None, operating_system: str = os.name, model_file_mod_cmds: list = []) -> Dict:
        assert operating_system in [
            'posix', 'nt'] and operating_system in self.os_based_file_endings, f'Operating system {operating_system} not supported. Supported options posix and nt.'

        print(f'Compiling {operating_system} model')

        # unzip the model zip file
        with zipfile.ZipFile(code_zipfile, 'r') as zip_ref:
            zip_ref.extractall(output_dir)

        print('Extracted Model')

        # unzip the scenario zip file
        if scenario_zipfile:
            with zipfile.ZipFile(scenario_zipfile, 'r') as zip_ref:
                zip_ref.extractall(output_dir)

            print('Extracted Scenario Generator')

        if len(model_file_mod_cmds) > 0:
            mod_results = subprocess.Popen(
                ';'.join(model_file_mod_cmds), stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)
            mod_results.wait()
            _, mod_err = mod_results.communicate()

            if len(mod_err.decode('utf-8').splitlines()) > 0:
                return {"API Message": f"File {code_zipfile} uploaded and extracted, but model modifications failed: {mod_err.decode('utf-8')}",
                        "success": False}

        # gather compile commands
        cmds = []
        if operating_system == 'posix':
            # Compile main model
            cmds.append(f'model="{output_dir}"')
            cmds.append(
                f'codepath=$(find "$model" -name "{self.MODEL_FILE_BASE_NAME}.h" | head -n 1 | ' + 'xargs -I{} dirname "{}")')
            cmds.append('matlabincludes=$(find $model -type d -name "include" | awk ' +
                        '\'BEGIN{out="";}{ out = out " -I " $0;}END{print out}\')')
            cmds.append(
                f'gcc $matlabincludes -I "$codepath/" -shared -o $model/{self.MODEL_FILE_BASE_NAME}.so -fPIC $codepath/*.c -w')
            compile_cmd = ';'.join(cmds)

            print(f'Running model compilation: {compile_cmd}')

            compile_results = subprocess.Popen(
                compile_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)
            compile_results.wait()
            _, compile_err = compile_results.communicate()

            if len(compile_err.decode('utf-8').splitlines()) > 0:
                return {"API Message": f"File {code_zipfile} uploaded and extracted, but model compilation failed: {compile_err.decode('utf-8')}",
                        "success": False}

            print('Finished model compilation')

            # Optionally compile scenario generator model
            if scenario_zipfile:
                cmds = []
                cmds.append(f'model="{output_dir}"')
                cmds.append(
                    f'codepath=$(find "$model" -name "{self.SCENARIO_MODEL_NAME}.h" | head -n 1 | ' + 'xargs -I{} dirname "{}")')
                cmds.append('matlabincludes=$(find $model -type d -name "include" | awk ' +
                            '\'BEGIN{out="";}{ out = out " -I " $0;}END{print out}\')')
                cmds.append(
                    f'gcc $matlabincludes -I "$codepath/" -shared -o $model/{self.SCENARIO_MODEL_NAME}.so -fPIC $codepath/*.c -w')
                compile_cmd = ';'.join(cmds)

                print(f'Running scenario generator compilation: {compile_cmd}')

                compile_results = subprocess.Popen(
                    compile_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)
                compile_results.wait()
                _, compile_err = compile_results.communicate()

                if len(compile_err.decode('utf-8').splitlines()) > 0:
                    return {"API Message": f"File {code_zipfile} uploaded and extracted, but scenario generator model compilation failed: {compile_err.decode('utf-8')}",
                            "success": False}

                print('Finished scenario generator compilation')
        elif operating_system == 'nt':
            # Compile main model
            cmds.append(f'model="{output_dir}"')
            cmds.append(
                f'codepath=$(find "$model" -name "{self.MODEL_FILE_BASE_NAME}.h" | head -n 1 | ' + 'xargs -I{} dirname "{}")')
            cmds.append('matlabincludes=$(find $model -type d -name "include" | awk ' +
                        '\'BEGIN{out="";}{ out = out " -I " $0;}END{print out}\')')
            cmds.append(
                f'x86_64-w64-mingw32-gcc $matlabincludes -I $codepath/ -shared -o $model/{self.MODEL_FILE_BASE_NAME}.dll -static-libstdc++ -static-libgcc $codepath/*.c -w')
            compile_cmd = ';'.join(cmds)

            print(f'Running model compilation: {compile_cmd}')

            compile_results = subprocess.Popen(
                compile_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)
            compile_results.wait()
            _, compile_err = compile_results.communicate()

            if len(compile_err.decode('utf-8').splitlines()) > 0:
                return {"API Message": f"File {code_zipfile} uploaded and extracted, but model compilation failed: {compile_err.decode('utf-8')}",
                        "success": False}

            print('Finished model compilation')

            # Optionally compile scenario generator model
            if scenario_zipfile:
                cmds = []
                cmds.append(f'model="{output_dir}"')
                cmds.append(
                    f'codepath=$(find "$model" -name "{self.SCENARIO_MODEL_NAME}.h" | head -n 1 | ' + 'xargs -I{} dirname "{}")')
                cmds.append('matlabincludes=$(find $model -type d -name "include" | awk ' +
                            '\'BEGIN{out="";}{ out = out " -I " $0;}END{print out}\')')
                cmds.append(
                    f'x86_64-w64-mingw32-gcc $matlabincludes -I $codepath/ -shared -o $model/{self.SCENARIO_MODEL_NAME}.dll -static-libstdc++ -static-libgcc $codepath/*.c -w')
                compile_cmd = ';'.join(cmds)

                print(f'Running scenario generator compilation: {compile_cmd}')

                compile_results = subprocess.Popen(
                    compile_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)
                compile_results.wait()
                _, compile_err = compile_results.communicate()

                if len(compile_err.decode('utf-8').splitlines()) > 0:
                    return {"API Message": f"File {code_zipfile} uploaded and extracted, but scenario generator model compilation failed: {compile_err.decode('utf-8')}",
                            "success": False}

        return {"API Message": f"File {code_zipfile} uploaded, extracted, compiled", "success": True}

    def get_scenario_generator_data(self, version: str) -> Dict:
        """
        Function for retrieving model defaults through a separate scenario generator model.

        The scenario generator model is assumed to be located in the same model directory with the naming
        convention f"{self.MODEL_NAME_PREFIX}_scenario_generator.{self.os_based_file_endings[os.name]}".

        The scenario generator model output is linked to the model input.
        """
        if not self.allows_scenario_generator():
            print(
                f"The current model {self.MODEL_NAME_PREFIX} does not allow a scenario generator.")
            return {}

        # Make sure model meta data is set
        if not self.MODEL_NAME:
            self.MODEL_NAME = self.MODEL_NAME_PREFIX + "_" + version

        # Load scenario generator model
        scenario_lib_path = os.path.join(os.path.dirname(self.get_lib_path(
            version=version)), f'{self.SCENARIO_MODEL_NAME}.{self.os_based_file_endings[os.name]}')

        if os.path.exists(scenario_lib_path):
            try:
                MODEL_BASE.set_library_state(
                    namespace=self.MODEL_NAME, module_path=self.get_datatypes_path(version=version))
                scenario_generator = CDLL(scenario_lib_path)
                print(
                    f"Loading scenario generator model for {self.MODEL_NAME}.")
            except OSError:
                raise OSError(
                    f"Could not load scenario generator for {self.MODEL_NAME}.")
        else:
            print(
                f"No scenario generator model available for {self.MODEL_NAME}.")
            return {}

        # Link output datastruct of scenario generator to model input
        namespace = MODEL_BASE._namespaces[self.MODEL_NAME]

        extu_attr = getattr(namespace, self.MODEL_EXTU_CLASS)
        lib_output = extu_attr.in_dll(
            scenario_generator, self.SCENARIO_EXTY)

        # Initialize and step the model
        # fmt: off
        init      = getattr(scenario_generator, f"{self.SCENARIO_MODEL_NAME}_initialize")
        step      = getattr(scenario_generator, f"{self.SCENARIO_MODEL_NAME}_step")
        terminate = getattr(scenario_generator, f"{self.SCENARIO_MODEL_NAME}_terminate")
        # fmt: on

        init()
        step()

        # Get model defaults
        scenario_generator_data = lib_output.to_dict(method="flat")

        # Terminate model
        terminate()

        return scenario_generator_data
