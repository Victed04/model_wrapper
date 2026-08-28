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
import numpy as np
from glob import glob
import shutil
import copy
from scipy.spatial.transform import Rotation
import math
from collections.abc import Sequence


class VAM(MODEL_BASE):
    """Class for handling the VAM Simulink model."""

    os_based_file_endings = {'posix': 'so', 'nt': 'dll'}

    # Main Model Meta
    MODEL_NAME_PREFIX = "vam"
    MODEL_FILE_BASE_NAME = "wrapper_VAM"
    MODEL_EXTU_CLASS = "ExtU_wrapper_VAM_T"

    # Scenario Generator Meta
    SCENARIO_MODEL_NAME = "VAM_scenario_generator"
    SCENARIO_EXTY = "VAM_scenario_generator_Y"

    def __init__(self):
        # Call Model Base Ctor
        super().__init__()
        self.ncomponents = 1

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
        ), f'Model version {version} not available for VAM.'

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
                f'{REGISTRY_URL}/wrapper_model_download/vam/{version}/all/{os.name}')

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
        self.LIB_INPUT        = namespace.ExtU_wrapper_VAM_T.in_dll(self.LIB, "wrapper_VAM_U")
        self.LIB_OUTPUT       = namespace.ExtY_wrapper_VAM_T.in_dll(self.LIB, "wrapper_VAM_Y")
        # fmt: on

        # Initialize the library
        self.init()

        # Potentially overwrite default solver step size
        if hasattr(namespace, 'solver_step_size'):
            self.solver_step_size = namespace.solver_step_size
        print(f"Using solver step size {self.solver_step_size}.")

        # Parse model interface
        self.get_interface(version=version)

        self.input_variables['airspeed'] = {"name": "airspeed",
                                            "type": "float",
                                            "length": 1,
                                            "conversion": None,
                                            "gui_settings": {
                                                "type": "field",
                                                "default": 0.,
                                                "sweep": True
                                            }}
        self.input_variables['cmu'] = {"name": "cmu",
                                       "type": "float",
                                       "length": self.input_variables['VAM_values_in.mass_flow_rate_UNIT_kg_d_s']['length'],
                                       "conversion": None,
                                       "gui_settings": {
                                           "type": "field",
                                           "default": 0.,
                                           "sweep": True
                                       }}
        self.input_variables["useInput_euler_angles"] = {
            "name": "useInput_euler_angles",
            "type": "bool",
            "length": 1,
            "conversion": None,
            "gui_settings": {
                "type": "toggle",
                "default": False,
                "sweep": False
            }}
        self.input_variables["roll_UNIT_deg"] = {
            "name": "roll_UNIT_deg",
            "type": "float",
            "length": 1,
            "conversion": None,
            "gui_settings": {
                "type": "field",
                "default": 0.,
                "sweep": True
            }}
        self.input_variables["pitch_UNIT_deg"] = {
            "name": "pitch_UNIT_deg",
            "type": "float",
            "length": 1,
            "conversion": None,
            "gui_settings": {
                "type": "field",
                "default": 0.,
                "sweep": True
            }}
        self.input_variables["yaw_UNIT_deg"] = {
            "name": "yaw_UNIT_deg",
            "type": "float",
            "length": 1,
            "conversion": None,
            "gui_settings": {
                "type": "field",
                "default": 0.,
                "sweep": True
            }}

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
        assert self.LIB != None, "VAM library is not loaded!"
        self.LIB.wrapper_VAM_initialize()

    def step(self) -> None:
        assert self.LIB != None, "VAM library is not loaded!"
        try:
            self.LIB.wrapper_VAM_step()
        except Exception as e:
            raise RuntimeError(
                f"Error occured in VAM: step(): {e}")

    def terminate(self) -> None:
        assert self.LIB != None, "VAM library is not loaded!"
        self.LIB.wrapper_VAM_terminate()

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

    def get_master_value(self, variable, inout='input'):
        '''return variable value that's passed from settings.
         If that doesn't exist, take the matlab_model value.
         If that variable doesn't exist as a model_value, take 
         the input_variable or output_variable default.
         Returns a list if more than one entry, else delist.
         variable -- string. Name of variable as listed in 
                    matlab model variables list
         inout    -- string. Needs "input" or "output" 
                    to distinguish something.'''
        if inout == 'input':
            var_entry = self.input_variables[variable]
        elif inout == 'output':
            var_entry = self.output_variables[variable]
        else:
            raise Exception(
                "Variable must be either input or output associated.")

        try:
            default_value = self.get_matlab_model_value(variable, inout)
        except:
            default_value = var_entry['length'] * \
                [var_entry['gui_settings']['default']]

        val = self.settings.get(var_entry['name'],
                                self.settings.get(variable,
                                                  default_value))
        # if this, like, a list or whateverrr
        if isinstance(val, (Sequence, np.ndarray)):
            if len(val) == 1:
                return VAM._delist(val)
        return val

    def get_library_value(self, variable) -> List:
        return self.get_matlab_model_value(variable)

    @staticmethod
    def _delist(value) -> float:
        if isinstance(value, list):
            assert len(value) > 0, f'Did not get valid value: {value}'
            return value[0]
        return value

    def set_airspeed(self, value, index=None):
        self.update_airspeed_angles(airspeed=value)

    def update_airspeed_angles(self, airspeed=None, useEuler_overwrite=None):
        """
        Update relative air speed with respect to set alpha/beta or euler angles,
        and make wind (alpha, beta) and earth frame angles (roll, pitch, yaw) consistent.
        DCM=directional cosine matrix
        https://academicflight.com/articles/aircraft-attitude-and-euler-angles/
        https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.transform.Rotation.apply.html

        airspeed   --  None or float. Reference airspeed in m/s, if float. 
                    If None (default), use VAM_values_in.V_rel_air_UNIT_m_d_s 
        useEuler_overwrite -- None or bool. 
                    Determines if you want to explicitly use euler angles
                    instead of aoa/aos. 
                    If None, self.useInput_euler_anlges will be used. 
                    [no use-case currently]

        To simplify, the wind frame W is same as the earth frame E.
        [DCM_WB] W = B
        [DCM_BW] B = W
        DCM_EB = inv(DCM_WB)
        [DCM_BW] = XYZ
        """

        airspeed_name = "VAM_values_in.V_rel_air_UNIT_m_d_s"
        eulerbool_name = "useInput_euler_angles"
        aoa_name = 'VAM_values_in.alpha_UNIT_deg'
        aos_name = 'VAM_values_in.beta_UNIT_deg'
        eulerVectIdcs = {"roll_UNIT_deg": 0,
                         "pitch_UNIT_deg": 1,
                         "yaw_UNIT_deg": 2}

        self.settings[eulerbool_name] = self.get_master_value(eulerbool_name)

        # if argument is passed, use that instead of the object property
        if useEuler_overwrite is not None:
            assert type(
                useEuler_overwrite) is bool, "None or bool type expected!"
            use_euler_now = useEuler_overwrite
        else:
            use_euler_now = self.settings[eulerbool_name]

        if not use_euler_now:
            """
            #if DCM == "WB":
            # V^B
            """
            aoa = VAM._delist(self.get_master_value(aoa_name))
            aos = VAM._delist(self.get_master_value(aos_name))

            alpha = aoa * np.pi / 180.0
            beta = aos * np.pi / 180.0
            cos_a = np.cos(alpha)
            cos_b = np.cos(beta)
            sin_a = np.sin(alpha)
            sin_b = np.sin(beta)

            # Rotation matrix from Wind frame to Body frame, "A"
            # this is active rotation matrix - COS transpose is the inverse (passive)
            DCM_BW = Rotation.from_matrix(np.array(
                [
                    [cos_a * cos_b, -cos_a * sin_b, -sin_a],
                    [sin_b, cos_b, 0.0],
                    [sin_a * cos_b, -sin_a * sin_b, cos_a],
                ],
            ))
            # inverse for passive matrix, i.e. COS transpose not vector transpose info
            DCM_WB = DCM_BW.inv()
            '''
            # order roll, pitch, yaw: 'xyz'
            euler_angles = DCM_WB.as_euler('xyz', degrees=True) # (same as 'ZYX' which gives different indexing, yaw, pitch, roll though.
            # troubles with roll=180 BS... why not take the easy route? No roll defines in setup / method description. 
            '''
            # never rolling!
            # LD-00-1226
            # #resultant 7.11.3 expressions on C^(b,0)==C^(b,w) (see 9.5, 9.8) for wind system = inertial system.
            # roll, pitch, yaw
            euler_angles = [0.0, aoa, -aos]
            for eulerComp, idx in eulerVectIdcs.items():
                self.set_euler(eulerComp, euler_angles[idx])

        else:  # elif DCM == "BW":
            def get_angle(sina, cosa):
                if np.sign(cosa) > 0:
                    return np.rad2deg(math.asin(round(sina, 8)))
                elif np.sign(sina) > 0:
                    return np.rad2deg(math.acos(round(cosa, 8)))
                else:
                    return -np.rad2deg(math.acos(round(cosa, 8)))
            euler_angles = np.zeros(3)
            for eulerComp, idx in eulerVectIdcs.items():
                euler_angles[idx] = self.get_master_value(eulerComp)
            # changed BW to WB 2024-07-09
            DCM_WB = Rotation.from_euler('xyz', euler_angles, degrees=True)
            DCM_BW = DCM_WB.inv()
            sin_a = -DCM_BW.as_matrix()[0][2]  # -sin(theta)
            cos_a = DCM_BW.as_matrix()[2][2]  # cos(alpha)
            sin_b = DCM_BW.as_matrix()[1][0]  # sin(beta)
            cos_b = DCM_BW.as_matrix()[1][1]  # cos(beta)
            aoa = get_angle(sin_a, cos_a)
            aos = get_angle(sin_b, cos_b)
            # intrinsic axes rotations definitions - wrong, see above.
            # euler_angles = [euler_angles_aux[2], euler_angles_aux[1], euler_angles_aux[0]]
            # DCM_BW = Rotation.from_euler('ZYX', euler_angles, degrees=True)

            self.set_matlab_model_value(aoa_name, aoa)
            self.set_matlab_model_value(aos_name, aos)

        if airspeed is None:
            airspeed = np.linalg.norm(
                np.array(self.get_master_value(airspeed_name, inout="input")))

        v_rel = list(DCM_WB.apply(np.array([airspeed, 0.0, 0.0])))
        for i, v in enumerate(v_rel):
            self.set_matlab_model_value(airspeed_name, v, i)

    def set_useInput_euler_angles(self, value, index=None):
        'set the boolean whether or not to use Euler angle attitude formulation'
        if value is None:
            value = False
        assert type(
            value) is bool, "\'useInput_euler_angles\' has to be boolean input!"
        self.settings['useInput_euler_angles'] = value

    def set_euler(self, comp, value):
        '''set Euler angle component as active input or dependent variable.'''
        self.settings[comp] = value
        # in case we actually have euler angles as matlab model values:
        if comp in [self.input_variables, self.output_variables]:
            self.set_matlab_model_value(comp, value)
        # if Euler angles are dominant and not dependent variables: Update alpha/beta/airspeed.
        if self.get_master_value("useInput_euler_angles"):
            self.update_airspeed_angles()

    def set_roll(self, value, index=None):
        self.set_euler('roll_UNIT_deg', value)

    def set_pitch(self, value, index=None):
        self.set_euler('pitch_UNIT_deg', value)

    def set_yaw(self, value, index=None):
        self.set_euler('yaw_UNIT_deg', value)

    def set_alpha(self, value, index=None):
        '''special treatment for alpha because it shall evoke an 
        update on the relative airspeed vector'''
        # this method should only be called if you set the bool to use Euler angles.
        eulerbool_name = "useInput_euler_angles"
        if self.get_master_value(eulerbool_name):
            print("WARNING: Ignoring alpha angle input value, because {0:s} is True. exit".format(
                eulerbool_name))
            return
        self.set_matlab_model_value(
            "VAM_values_in.alpha_UNIT_deg", value, index)
        self.update_airspeed_angles()

    def set_beta(self, value, index=None):
        '''special treatment for beta because it shall evoke an 
        update on the relative airspeed vector'''
        # this method should only be called if you set the bool to use Euler angles.
        eulerbool_name = "useInput_euler_angles"
        if self.get_master_value(eulerbool_name):
            print("WARNING: Ignoring beta angle input value, because {0:s} is True. exit".format(
                eulerbool_name))
            return
        self.set_matlab_model_value(
            "VAM_values_in.beta_UNIT_deg", value, index)
        self.update_airspeed_angles()

    def set_cmu(self, value, index=None):
        if not hasattr(self, 'cmu'):
            self.cmu = [None] * self.input_variables['cmu']['length']

        if index is None:
            self.cmu = value
            for i, cmu in enumerate(self.cmu):
                self.set_matlab_model_value(
                    'VAM_values_in.mass_flow_rate_UNIT_kg_d_s', cmu, i)
        else:
            self.cmu[index] = value
            self.set_matlab_model_value(
                'VAM_values_in.mass_flow_rate_UNIT_kg_d_s', self.cmu[index], index)

    def set_library_value(self, variable, value, index=None):
        # catch exceptions for non-matlab model values that are passes as input settings
        additional_conversions = {
            'airspeed': self.set_airspeed,
            'cmu': self.set_cmu,
            'roll_UNIT_deg': self.set_roll,
            'pitch_UNIT_deg': self.set_pitch,
            'yaw_UNIT_deg': self.set_yaw,
            'VAM_values_in.alpha_UNIT_deg': self.set_alpha,
            'VAM_values_in.beta_UNIT_deg': self.set_beta,
            'useInput_euler_angles': self.set_useInput_euler_angles
        }
        if variable in additional_conversions:
            additional_conversions[variable](value, index)
        else:
            mfr_name = "VAM_values_in.mass_flow_rate_UNIT_kg_d_s"
            if variable in [self.input_variables[mfr_name]['name'], mfr_name]:
                if hasattr(self, 'cmu'):
                    delattr(self, 'cmu')
            self.set_matlab_model_value(variable, value, index)

        # Switch on enable_VAM_teting if cmu is present
        # NOTE: This triggers an internal cmu to massflow conversion within the VAM wrapper
        if hasattr(self, 'cmu'):
            self.set_matlab_model_value(
                'VAM_events_in.enable_VAM_testing', 1.0)
        else:
            self.set_matlab_model_value(
                'VAM_events_in.enable_VAM_testing', 0.0)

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

        model_mod_cmds = []
        model_mod_cmds.append(f'model="{output_dir}"')
        model_mod_cmds.append(
            'codepath=$(find "${model}" -name "wrapper_VAM.c" | head -n 1 | xargs -I{} dirname "{}")')

        model_mod_cmds.append('cat ${codepath}/wrapper_VAM_private.h | awk \'BEGIN{foundIf=0;}{if($0 ~ /ULONG_MAX/){foundIf=1; ' +
                              'print "/*" $0;} else { if(($0 ~ /endif/) && (foundIf==1)) { foundIf=0; print "endif*/";} else { ' +
                              'print $0;}}}\' >> ${codepath}/wrapper_VAM_private.h_commented')

        model_mod_cmds.append(
            'mv ${codepath}/wrapper_VAM_private.h_commented ${codepath}/wrapper_VAM_private.h')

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
                          input_struct="ExtU_wrapper_VAM_T", output_struct="ExtY_wrapper_VAM_T", write_file=True, write_interface=True)
        if not os.path.exists(os.path.join(output_dir, "datatypes.py")):
            return {"API Message": f"VAM datatypes file does not exist.", "success": False}
        if not os.path.exists(os.path.join(output_dir, "interface.json")):
            return {"API Message": f"VAM interface file does not exist.", "success": False}
        else:
            # check if interface is not empty
            interface_file = os.path.join(output_dir, "interface.json")
            interface = {}
            with open(file=interface_file, mode="r") as f:
                interface = json.load(f)

            if not interface:
                return {"API Message": f"VAM interface file is empty.", "success": False}
            else:
                if "inputs" not in interface or not interface["inputs"]:
                    return {"API Message": f"VAM interface 'inputs' are missing or empty.", "success": False}
                if "outputs" not in interface or not interface["outputs"]:
                    return {"API Message": f"VAM interface 'outputs' are missing or empty.", "success": False}

        # Extract default model data through scenario generator and dump content to file
        if scenario_zipfile:
            scenario_generator_data = self.get_scenario_generator_data(
                version=version)

            if not scenario_generator_data:
                return {"API Message": f"VAM scenario generator data is empty.", "success": False}

            with open(file=os.path.join(output_dir, "scenario_generator_data.json"), mode='w') as f:
                json.dump(scenario_generator_data, f, indent=2)

            # Create symlink for compatibility with VAM Dashboard
            os.symlink(os.path.join(output_dir, "scenario_generator_data.json"), os.path.join(
                output_dir, "default_input.json"))

        # Clean-up local directory: zip files and unzipped folders
        items = [d for d in glob(os.path.join(output_dir, '*'))]
        for item in items:
            if os.path.isdir(item):
                shutil.rmtree(item)
            elif item.endswith('.zip'):
                os.remove(item)

        # LCS: Move files to VAM Dashboard
        # NOTE: Needed, since VAM Dashboard does not query Model Registry API
        # NOTE: Model Wrapper does not differentiate between Mk5 / MK10, we assume everything is Mk10 here
        destination_dir = f'/shared/proj/fast/FDM_VAM_Dashboard/VAM/Mk10/{os.path.basename(output_dir)}'
        if os.path.exists(destination_dir):
            return {"API Message": f"File {code_zipfile} uploaded, extracted, compiled and datatypes generated. Warning: VAM Dashboard destination directory {destination_dir} already exists, will not overwrite!", "success": True}
        else:
            shutil.copytree(output_dir, destination_dir)

        return {"API Message": f"File {code_zipfile} uploaded, extracted, compiled and datatypes generated.", "success": True}
