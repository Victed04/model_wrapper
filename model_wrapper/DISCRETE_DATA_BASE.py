from .BASE import BASE, REGISTRY_URL
from .helpers.conversions import *

from typing import Dict, Tuple, List, Union
from abc import abstractmethod
from glob import glob
import json
import os
import requests
import pandas as pd
import copy
import zipfile
import shutil
import ast
import numpy as np


class DISCRETE_DATA_BASE(BASE):
    """Abstract discrete data base class."""

    def __init__(self):
        # Call the Base Ctor
        super().__init__()

        # Meta
        self.TYPE = ""

        # Source dataframe
        self.data = None

    def __del__(self):
        return super().__del__()

    @abstractmethod
    def load(self, version: str):
        """Loads the discrete data into a pandas dataframe, stored in self.data"""
        pass

    @abstractmethod
    def get_module_path(self) -> str:
        """Path to the module."""
        pass

    @abstractmethod
    def get_lib_path(self, version: str) -> str:
        """Path to the source data."""
        pass

    @abstractmethod
    def post_process_data(self):
        """Post processes self.data if necessary."""
        pass

    @abstractmethod
    def get_required_outputs(self) -> List:
        """Returns a list of required output variables which are always part of a data query."""
        return []

    def load(self, version: str):
        """
        (1) Downloads version from Model Registry API if not available locally. 
        (2) Sets the interface (self.input_variables, self.output_variables).
        (3) Checks for existence of required output variables in interface definition.
        (4) Sets default filter settings.
        (5) Loads the discrete data self.FILE_NAME into a pandas dataframe.
        (6) Applies data post-processing (abstract function).
        (7) Consistency checks + datatypes conversion according to interface definition.
        """
        assert version in self.get_versions(
        ), f'Model version {version} not available for {self.TYPE}.'

        new_version = version != self.VERSION
        self.VERSION = version
        self.MODEL_NAME = self.TYPE + "_" + version

        data_path = self.get_lib_path(version=version)

        # (1) Download data from registry if not available locally
        if version not in self.get_versions(only_local=True):
            print(
                f"{self.TYPE} data for version {version} not available locally, downloading from registry.")

            directory = os.path.dirname(data_path)
            os.makedirs(directory, exist_ok=True)

            r = requests.get(
                f"{REGISTRY_URL}/wrapper_model_download/{self.TYPE}/{version}/all")

            if r.status_code == 200:
                data_zipfile = os.path.join(directory, "data.zip")

                # write zipfile
                with open(data_zipfile, "wb") as f:
                    f.write(r.content)

                # unzip
                with zipfile.ZipFile(data_zipfile, "r") as zip_ref:
                    zip_ref.extractall(directory)

                os.remove(data_zipfile)
            else:
                raise ImportError(
                    f"Failed to download {self.TYPE} data, status code: {r.status_code}")

        # (2) Parse model data interface
        self.get_interface(version=version)

        # (3) Check if required output variables exist in interface
        for variable in self.get_required_outputs():
            key = self.get_output_key(variable=variable)
            if key == None:
                raise ValueError(
                    f"Could not find required output variable {variable} in interface definition.")

        # (4) Get default filter settings
        self.settings = self.get_filter(default=True)

        if self.data is None or new_version:
            # (5) Read data into pandas dataframe
            self.data = pd.read_csv(data_path, na_values="#DIV/0!")

            # (6) Apply data post-processing
            self.post_process_data()

            # (7) Consistency checks + datatypes conversion
            datatypes = {"float": float, "double": float,
                         "string": str, "int": int, "bool": bool}

            # Inputs
            for var, value in self.input_variables.items():
                assert hasattr(
                    self.data, var), f"{self.TYPE} data for version {version} does not contain input variable {var}."

                var_type = value["type"]
                var_length = value["length"]

                if var_length > 1:
                    self.data[var] = self.data[var].apply(ast.literal_eval)

                    dtypes_conv_func = datatypes[var_type]
                    self.data[var] = self.data[var].apply(
                        lambda x: [dtypes_conv_func(item) for item in x])
                else:
                    self.data[var] = self.data[var].astype(datatypes[var_type])

            # Outputs
            for var, value in self.output_variables.items():
                assert hasattr(
                    self.data, var), f"{self.TYPE} data for version {version} does not contain output variable {var}."

                var_type = value["type"]
                var_length = value["length"]

                if var_length > 1:
                    self.data[var] = self.data[var].apply(ast.literal_eval)

                    dtypes_conv_func = datatypes[var_type]
                    self.data[var] = self.data[var].apply(
                        lambda x: [dtypes_conv_func(item) for item in x])
                else:
                    self.data[var] = self.data[var].astype(datatypes[var_type])

    def download(self, version: str, content: str, operating_system: str = os.name) -> Tuple[List, Dict]:
        """
        Download function triggered by Model Registry API.
        Returns a list of requested files to be downloaded.
        """
        allowed_content = ["data", "interface", "all"]
        if content not in allowed_content:
            return [], {"API Message": f"Requested content {content} unknown, available modes are {allowed_content}", "success": False}

        lib_path = self.get_lib_path(version=version)
        if content == "data":
            return [lib_path], {"API Message": "", "success": True}
        elif content == "interface":
            file_path = self.get_interface_path(version=version)
            if file_path != "":
                return [file_path], {"API Message": "", "success": True}
            else:
                return [], {"API Message": f"No interface file available for selected model '{type(self).__name__}'", "success": False}
        elif content == "all":
            all_files = []

            # data
            all_files.append(lib_path)

            # interface
            file_path = self.get_interface_path(version=version)
            if file_path != "":
                all_files.append(file_path)
            return all_files, {"API Message": "", "success": True}

    def upload(self, data_zipfile: str, version: str) -> Dict:
        """Upload function triggered by Model Registry API."""
        if not os.path.exists(data_zipfile):
            return {"API Message": f"Could not find file {data_zipfile}.", "success": False}
        if version in self.get_versions(only_local=False):
            return {"API Message": f"Version {version} already available in the database", "success": True}

        success = True
        msg_success = []
        msg_fail = []

        data_path = self.get_lib_path(version=version)
        output_dir = os.path.dirname(data_path)

        # unzip
        with zipfile.ZipFile(data_zipfile, "r") as zip_ref:
            zip_ref.extractall(output_dir)

        # search for a csv file and potentially rename it
        found_file = False
        for file in os.listdir(output_dir):
            if file.endswith(".csv"):
                found_file = True
                os.rename(os.path.join(output_dir, file),
                          os.path.join(output_dir, self.FILE_NAME))
                break

        if found_file:
            msg_success.append(
                f"File {data_zipfile} uploaded and extracted. Dataset: {file}.")
        else:
            success = False
            msg_fail.append(
                f"File {data_zipfile} uploaded and extracted, but no CSV file could be found.")

        # integration test: load data
        if success:
            try:
                self.load(version=version)
                msg_success.append("Successfully loaded the data.")
            except:
                success = False
                msg_fail.append(
                    "load() returned an error, upload failed.")

        # Clean-up local directory: zip files and unzipped folders
        items = [d for d in glob(os.path.join(output_dir, '*'))]
        for item in items:
            if os.path.isdir(item):
                shutil.rmtree(item)
            elif item.endswith('.zip'):
                os.remove(item)

        if success:
            return {"API Message:": ', '.join(msg_success), "success": success}
        else:
            # Delete output_dir
            shutil.rmtree(output_dir)
            return {"API Message:": ', '.join(msg_fail), "success": success}

    def get_versions(self, only_local: bool = False, operating_system: str = os.name) -> Dict:
        """
        Collects a list of available versions. If only_local = False, remote versions
        available in the Registry will also be added to the list. Optionally, the operating_system
        can be specified.
        """
        versions = {}

        folders = glob(self.get_module_path() +
                       f'/data_src_*', recursive=False)

        for folder in folders:
            if os.path.exists(os.path.join(folder, f"{self.FILE_NAME}")):
                version = str(os.path.basename(folder)
                              ).replace("data_src_", "")
                versions[version] = os.path.exists(
                    os.path.join(folder, 'verify_success'))

        if not only_local:
            try:
                s = requests.Session()
                resp = s.get(
                    f'{REGISTRY_URL}/wrapper_model_get_versions/{self.TYPE}')
                versions_remote = resp.json()
                versions.update(versions_remote)
            except:
                print(
                    f'Warning, registry query failed: {REGISTRY_URL}/wrapper_model_get_versions/{self.TYPE}')

        return {key: versions[key] for key in sorted(list(versions.keys()))}

    def get_components(self) -> List:
        components = [i for i in range(self.ncomponents)]

        return components

    def get_interface(self, version: str = "") -> Tuple[Dict, Dict]:
        """
        Loads the interface for the specified version and returns:
            input_variables
            output_variables
            default_filter
        """
        # Default interface defintion
        version_specific_interface = False
        default_interface_path = os.path.join(
            self.get_module_path(), "default_interface.json")
        file_path = default_interface_path
        directory = os.path.dirname(self.get_lib_path(version=version))

        if version not in self.get_versions(only_local=True):
            print(
                f"Version {version} not available locally, donwloading interface definition from registry")

            r = requests.get(
                f"{REGISTRY_URL}/wrapper_model_download/{self.TYPE}/{version}/interface")
            try:
                if r.status_code == 200:
                    version_specific_interface = True

                    os.makedirs(directory, exist_ok=True)
                    file_path = os.path.join(directory, "interface.json")

                    with open(file_path, "w") as f:
                        f.write(r.content.decode('utf-8'))
                else:
                    print(
                        f"Interface definition file not found for model version {version}. Loading default interface definition.")
            except:
                print(
                    f'Warning, registry query failed: {REGISTRY_URL}/wrapper_model_download/{self.TYPE}/{version}/interface')
        else:
            if self.get_interface_path(version=version):
                version_specific_interface = True
                file_path = self.get_interface_path(version=version)
            else:
                print(
                    f"Interface definition file not found for model version {version}. Loading default interface definition.")

        # Load and parse interface file
        with open(file_path, "r") as f:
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
                        if "filter" in value and "filter" in default[key]:
                            value["filter"] = copy.deepcopy(
                                default[key]["filter"])

        # Set conversion function for input/output variables
        for in_out in [inputs, outputs]:
            for key, value in in_out.items():
                if "conversion" in value:
                    conversion_func = value["conversion"]

                    if conversion_func:
                        try:
                            in_out[key]["conversion"] = eval(conversion_func)
                        except NameError:
                            raise NameError(
                                f"Conversion function {conversion_func} specified for {key} not available.")
                else:
                    in_out[key]["conversion"] = None

        # Consistency checks
        for key, value in inputs.items():
            variable = value["name"]
            assert "type" in value, f"Type definition missing for variable {variable}."
            assert "filter" in value, f"Filter definition missing for variable {variable}."
            assert "gui_settings" in value, f"'gui_settings' definition missing for variable {variable}."
            assert "default" in value[
                "gui_settings"], f"Default value definition missing for variable {variable}."

            if value["type"] in ["float", "double", "int"]:
                assert "absolute" in value["filter"] and "relative" in value[
                    "filter"], f"Filter definition for variable {variable} invalid."
            elif value["type"] == "bool":
                assert "value" in value[
                    "filter"], f"Filter definition for variable {variable} invalid."
            elif value["type"] == "string":
                assert "value" in value[
                    "filter"], f"Filter definition for variable {variable} invalid."
            else:
                raise ValueError(
                    f"Unsupported variable type {value['type']} for variable {variable}.")

        # Set members
        self.input_variables = inputs
        self.output_variables = outputs

        # Get basic interface variables
        self.get_basic_variables()

        return self.input_variables, self.output_variables

    def check_filter(self, variable: str, filter: Dict):
        """
        Validates filter settings for specified variable.

        Required filter settings differ depending on the variable type:
          - numeric variables require the definition of a value plus relative and/or absolute threshold.
          - boolean variables require only the definition of a value.
        """
        key = self.get_input_key(variable=variable)
        assert key is not None, f"Could not find {variable} in available input variables."

        # Get variable type from interface
        var_type = self.input_variables[key]["type"]

        if var_type in ["float", "double", "int"]:
            assert "value" in filter, f"Specified filter for variable {variable} is missing 'value'."
            assert isinstance(
                filter["value"], (int, float, np.int64, np.float64)), f"Specified filter value for variable {variable} is not of type int/float. Given: {type(filter['value'])}"
            assert "absolute" in filter or "relative" in filter, f"Specified filter for variable {variable} has not defined 'absolute' or 'relative' threshold."
            assert isinstance(filter["absolute"], (int, float, np.int64, np.float64)) if "absolute" in filter else isinstance(
                filter["relative"], (int, float, np.int64, np.float64)), f"Specified filter threshold for variable {variable} is not of type int/float."
        elif var_type == "bool":
            assert "value" in filter, f"Specified filter for variable {variable} is missing 'value'."
            assert isinstance(
                filter["value"], str), f"Specified filter value for variable {variable} is not of type str. Allowed values are ['true', 'false', 'any']."
            assert filter["value"] in [
                "true", "false", "any"], f"Specified filter value for variable {variable} is none of ['true', 'false', 'any']."
        elif var_type == "string":
            assert "value" in filter, f"Specified filter for variable {variable} is missing 'value'."
            assert isinstance(
                filter["value"], str), f"Specified filter value for variable {variable} is not of type str."
        else:
            raise ValueError(
                f"Unsupported variable type {var_type} for variable {variable}.")

    def get_filter(self, subset: Union[str, set, list] = "", default: bool = False) -> Dict:
        """Returns set or default filter values."""
        subset_tmp = set(key for key in self.input_variables)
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
                "Specified subset in self.get_filter must be of type 'str', 'set' or 'list'.")

        subset = subset_tmp
        output = {}

        for variable in subset:
            key = self.get_input_key(variable=variable)
            if key == None:
                raise ValueError(
                    f"Could not find key for {variable} in self.get_filter")

            if default:
                output[variable] = self.input_variables[key]["filter"]
                output[variable]["value"] = self.input_variables[key]["gui_settings"]["default"]
            else:
                name = self.input_variables[key]["name"]
                if key in self.settings:
                    output[variable] = self.settings[key]
                elif name in self.settings:
                    output[variable] = self.settings[name]

        return output

    # def query_data(self, subset: Union[str, set, list] = "", add_source_values: bool = True) -> Tuple[Dict, pd.DataFrame]:
    #     """
    #     Main function for querying discrete data based on self.settings.

    #     Filter settings as a dict are returned next to a filtered pandas dataframe.
    #     Optionally, source input values will be reported in the dataframe.
    #     """
    #     assert self.data is not None, "Source dataframe not loaded, please use load() first."
    #     assert self.input_variables and self.output_variables, "Interface not properly loaded."
    #     assert self.settings, "Filter not set, please use set_settings() first."

    #     subset_tmp = set(key for key in self.output_variables)
    #     if isinstance(subset, str):
    #         if subset:
    #             subset_tmp = set([subset])
    #     elif isinstance(subset, list):
    #         if subset:
    #             subset_tmp = set(subset)
    #     elif isinstance(subset, set):
    #         if subset:
    #             subset_tmp = subset
    #     else:
    #         raise ValueError(
    #             "Specified subset in query_data must be of type 'str', 'set' or 'list'.")

    #     subset = subset_tmp

    #     # Validate filter inputs
    #     for filter_var, filter_params in self.settings.items():
    #         self.check_filter(variable=filter_var, filter=filter_params)

    #     # Filter source dataframe
    #     data_filtered = self.data.copy()

    #     for filter_var, filter_params in self.settings.items():
    #         # Early exit if dataframe becomes empty
    #         if data_filtered.empty:
    #             break

    #         # Allow data access by key or variable name
    #         key = self.get_input_key(variable=filter_var)

    #         input_value = filter_params["value"]

    #         # Apply conversion function only if variable is accessed by "name", not "key"
    #         name = self.input_variables[key]["name"]
    #         conversion_func = self.input_variables[key]["conversion"] if filter_var == name else None

    #         if conversion_func:
    #             input_value = conversion_func(input_value)

    #         # Distinguish numeric and boolean filter
    #         if self.input_variables[key]["type"] in ["float", "double", "int"]:
    #             # Get threshold: Max of relative/absolute
    #             epsilon = 0
    #             if "relative" in filter_params:
    #                 epsilon = max(epsilon, abs(
    #                     input_value * filter_params["relative"]))
    #             if "absolute" in filter_params:
    #                 epsilon = max(epsilon, abs(filter_params["absolute"]))

    #             # Filter dataframe
    #             # fmt: off
    #             data_filtered = data_filtered[(data_filtered[key] >= input_value - epsilon) & 
    #                                         (data_filtered[key] <= input_value + epsilon)  ]
    #             # fmt: on
    #         elif self.input_variables[key]["type"] == "bool":
    #             if input_value == "any":
    #                 continue
    #             else:
    #                 # Filter dataframe
    #                 input_value = True if input_value == "true" else False
    #                 # fmt: off
    #                 data_filtered = data_filtered[data_filtered[key] == input_value]
    #                 # fmt: on

    #     # Post-processing
    #     #   (1) Gather requested output variables
    #     #   (2) Optionally add source filter values
    #     #   (3) Extract subset dataframe and rename
    #     #   (4) Convert output columns to lists
    #     if not data_filtered.empty:
    #         # (1)
    #         subset_dict = {}
    #         for variable in subset:
    #             key = self.get_output_key(variable=variable)
    #             if key == None:
    #                 raise ValueError(
    #                     f"Could not find key for {variable} in self.output_variables.")

    #             # Renaming
    #             subset_dict[key] = variable

    #         # (2)
    #         if add_source_values:
    #             for filter_var, _ in self.settings.items():
    #                 key = self.get_input_key(variable=filter_var)
    #                 subset_dict[key] = filter_var

    #         # (3)
    #         df_subset = data_filtered[list(subset_dict.keys())].rename(
    #             columns=subset_dict)

    #         # (4)
    #         for variable in subset:
    #             df_subset[variable] = df_subset[variable].apply(
    #                 lambda x: [x] if not isinstance(x, list) else x)

    #         return copy.deepcopy(self.settings), df_subset
    #     else:
    #         return {}, pd.DataFrame()

    def query_data(self, subset: Union[str, set, list] = "", add_source_values: bool = True) -> Tuple[Dict, pd.DataFrame]:
        """
        Main function for querying discrete data based on self.settings.

        Filter settings as a dict are returned next to a filtered pandas dataframe.
        Optionally, source input values will be reported in the dataframe.
        """
        assert self.data is not None, "Source dataframe not loaded, please use load() first."
        assert self.input_variables and self.output_variables, "Interface not properly loaded."
        assert self.settings, "Filter not set, please use set_settings() first."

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
                "Specified subset in query_data must be of type 'str', 'set' or 'list'.")

        subset = subset_tmp

        # Augment by model-specific required output variables
        subset.update(self.get_required_outputs())

        # Validate filter inputs
        for filter_var, filter_params in self.settings.items():
            self.check_filter(variable=filter_var, filter=filter_params)

        # Initialize a mask of True values: all rows are initially included
        composite_mask = pd.Series(
            [True] * len(self.data), index=self.data.index)

        for filter_var, filter_params in self.settings.items():
            # Allow data access by key or variable name
            key = self.get_input_key(variable=filter_var)
            input_value = filter_params["value"]

            # Apply conversion function only if variable is accessed by "name", not "key"
            name = self.input_variables[key]["name"]
            conversion_func = self.input_variables[key]["conversion"] if filter_var == name else None

            if conversion_func:
                input_value = conversion_func(input_value)

            # Distinguish numeric and boolean filter
            if self.input_variables[key]["type"] in ["float", "double", "int"]:
                # Get threshold: Max of relative/absolute
                epsilon = 0
                if "relative" in filter_params:
                    epsilon = max(epsilon, abs(
                        input_value * filter_params["relative"]))
                if "absolute" in filter_params:
                    epsilon = max(epsilon, abs(filter_params["absolute"]))

                # Create current mask
                # fmt: off
                current_mask = ((self.data[key] >= input_value - epsilon) & (self.data[key] <= input_value + epsilon)) | pd.isna(self.data[key])
                # fmt: on
            elif self.input_variables[key]["type"] == "bool":
                # No filtering for "any"
                if input_value == "any":
                    continue

                # Create current mask
                input_value = True if input_value == "true" else False
                current_mask = (self.data[key] == input_value) | pd.isna(
                    self.data[key])
            elif self.input_variables[key]["type"] == "string":
                # No filtering for "any"
                if input_value == "any":
                    continue

                # Create current mask
                current_mask = (self.data[key] == input_value) | pd.isna(
                    self.data[key])

            # Combine current mask with composite mask
            composite_mask = composite_mask & current_mask

        # Apply the composite mask to filter the dataframe all at once
        data_filtered = self.data[composite_mask]

        # Post-processing
        #   (1) Gather requested output variables
        #   (2) Optionally add source filter values
        #   (3) Extract subset dataframe and rename
        #   (4) Convert output columns to lists
        if not data_filtered.empty:
            # (1)
            subset_dict = {}
            for variable in subset:
                key = self.get_output_key(variable=variable)
                if key == None:
                    raise ValueError(
                        f"Could not find key for {variable} in self.output_variables.")

                # Renaming
                subset_dict[key] = variable

            # (2)
            if add_source_values:
                for filter_var, _ in self.settings.items():
                    key = self.get_input_key(variable=filter_var)
                    subset_dict[key] = filter_var

            # (3)
            df_subset = data_filtered[list(subset_dict.keys())].rename(
                columns=subset_dict)

            # (4)
            for variable in subset:
                df_subset[variable] = df_subset[variable].apply(
                    lambda x: [x] if not isinstance(x, list) else x)

            return copy.deepcopy(self.settings), df_subset
        else:
            return {}, pd.DataFrame()
