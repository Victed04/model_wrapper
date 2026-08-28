import clang.cindex
import os
import re
import json
import subprocess

# Path to clang library
# NOTE: Make sure that the python package "clang" has the same version as clang installed on the system
# Local
# clang.cindex.Config.set_library_path(
#     '/usr/lib/llvm-14/lib/')
# Fasthub Server
# clang.cindex.Config.set_library_path(
#    '/opt/ohpc/pub/compiler/llvm/5.0.1/lib/')
# LCS
clang.cindex.Config.set_library_path(
    '/usr/lib64/')

# Mapping C types to ctypes types
c_to_ctypes_map = {
    'int': 'c_int',
    'int8_T': 'c_int8',
    'int16_T': 'c_int16',
    'int32_T': 'c_int32',
    'uint32_T': 'c_uint32',
    'uint8_T': 'c_uint8',
    'float': 'c_float',
    'double': 'c_double',
    'char': 'c_char',
    'char_T': 'c_char',
    'boolean_T': 'c_bool',
    'real_T': 'c_double',
    'real32_T': 'c_float'
}

ctypes_to_python_map = {
    'c_int': 'int',
    'c_int8': 'int',
    'c_int16': 'int',
    'c_int32': 'int',
    'c_uint32': 'int',
    'c_uint8': 'int',
    'c_float': 'float',
    'c_double': 'float',
    'c_char': 'str',
    'c_bool': 'bool',
    'real_T': 'float',
    'real32_T': 'float'
}


def extract_datatypes(base_directory: str, base_file: str, input_struct: str, output_struct: str, write_file: bool = True, write_interface: bool = False) -> str:
    """
    Function for parsing the "target_structs" in "base_file" recursively and creating a python ctypes
    datatypes.py file.
    """

    target_structs = [input_struct, output_struct]

    # Dictionary to store a mapping of "struct_name": "filename" for all structs in
    # all header files
    all_structs_in_directory = {}

    def find_file(file: str, directory: str) -> str:
        for root, _, files in os.walk(directory):
            if file in files:
                return os.path.join(root, file)
        raise FileNotFoundError(f"Could not find {file} in {directory}.")

    def extract_specific_structs_from_header(header_path: str, target_structs: list):
        index = clang.cindex.Index.create()
        tu = index.parse(header_path)
        extracted_structs = {}

        for node in tu.cursor.get_children():
            if node.kind == clang.cindex.CursorKind.TYPEDEF_DECL and node.spelling in target_structs:
                underlying_type = node.underlying_typedef_type.get_declaration()

                if underlying_type.kind == clang.cindex.CursorKind.STRUCT_DECL:
                    struct_name = node.spelling
                    fields = []
                    for field in underlying_type.get_children():
                        if field.kind == clang.cindex.CursorKind.FIELD_DECL:
                            fields.append(
                                (field.spelling, field.type.spelling))
                    extracted_structs[struct_name] = fields

        return extracted_structs

    def extract_all_structs_from_directory(directory: str):
        """
        Extracts all struct names from all header files in the given directory and maps them to their respective filenames.
        We do this to speed up the recursive "resolve_nested_structs" function.
        """

        def extract_all_struct_names_from_header(header_path: str):
            index = clang.cindex.Index.create()
            tu = index.parse(header_path)
            struct_names = []

            for node in tu.cursor.get_children():
                if node.kind == clang.cindex.CursorKind.TYPEDEF_DECL:
                    underlying_type = node.underlying_typedef_type.get_declaration()

                    if underlying_type.kind == clang.cindex.CursorKind.STRUCT_DECL:
                        struct_name = node.spelling
                        struct_names.append(struct_name)

            return struct_names

        for filename in os.listdir(directory):
            if filename.endswith('.h'):
                struct_names = extract_all_struct_names_from_header(
                    os.path.join(directory, filename))
                for struct_name in struct_names:
                    all_structs_in_directory[struct_name] = filename

    def find_struct_in_other_headers(struct_name: str):
        filename = all_structs_in_directory.get(struct_name)
        if filename:
            return extract_specific_structs_from_header(os.path.join(directory, filename), [struct_name])
        return {}

    def resolve_nested_structs(struct_name: str, all_structs: dict, directory: str, is_root: bool = True):
        fields = all_structs.get(struct_name, [])
        resolved_fields = []

        for field_name, c_type in fields:
            if c_type in all_structs:
                if is_root:
                    resolved_fields.append((field_name, c_type))
                else:
                    resolved_fields.extend(resolve_nested_structs(
                        c_type, all_structs, directory, False))
            else:
                external_struct = find_struct_in_other_headers(
                    c_type)
                if external_struct:
                    all_structs.update(external_struct)
                    # Add the external struct reference
                    resolved_fields.append((field_name, c_type))
                    # Ensure the external struct content gets added
                    resolve_nested_structs(
                        c_type, all_structs, directory, False)
                else:
                    resolved_fields.append((field_name, c_type))

        return resolved_fields

    def order_structs(all_structs: dict):
        ordered = []
        added = set()

        def add_struct(s: str):
            fields = all_structs.get(s, [])
            for _, c_type in fields:
                if c_type in all_structs and c_type not in added:
                    add_struct(c_type)
            if s not in added:
                ordered.append(s)
                added.add(s)

        for struct in all_structs:
            if struct not in added:
                add_struct(struct)

        return {k: all_structs[k] for k in ordered}

    def get_leaves(ordered_structs: dict, start_point: str, sub_location: str = ""):
        def get_type(info: str):

            match = re.match(r"([a-zA-Z_]\w*)\s*\[(\d+)\]", info)
            if match:
                base_type, size = match.groups()
                return base_type, int(size)
            return info, 1

        out = {}

        def is_leaf(node_info):
            ctype, size = get_type(node_info[1])
            # if node_info[1] == 'flap_internal_aero_ic_bus':
            #     print(node_info)
            return ctype in c_to_ctypes_map
            # for c_type in c_to_ctypes_map.keys():
            #     if c_type in node_info[1]:
            #         if node_info[1] == 'flap_internal_aero_ic_bus':
            #             print(c_type)
            #         return True
            # return False
        if start_point in ordered_structs:
            for node_info in ordered_structs[start_point]:
                if is_leaf(node_info):
                    if sub_location:
                        out[f"{sub_location}.{node_info[0]}"] = node_info[1]
                    else:
                        out[node_info[0]] = node_info[1]
                else:
                    if sub_location:
                        out.update(get_leaves(ordered_structs,
                                              node_info[1], sub_location=f"{sub_location}.{node_info[0]}"))
                    else:
                        out.update(get_leaves(ordered_structs,
                                              node_info[1], sub_location=node_info[0]))
        else:
            print(f'{start_point} not in ordered_structs')
        return out

    def generate_ctypes_code(all_structs: dict, target_structs: list):
        def extract_array_info(c_type: str):
            """ Extract array type and size. Returns (base_type, size) or (c_type, None) if not an array. """
            match = re.match(r"([a-zA-Z_]\w*)\s*\[(\d+)\]", c_type)
            if match:
                base_type, size = match.groups()
                return base_type, int(size)
            return c_type, None

        def extract_solver_step_size():
            """Function for extracting the solver step size from the base C file."""
            c_file = base_file.replace('.h', '.c')
            c_file = find_file(file=c_file, directory=base_directory)
            command = ["grep", "stepSize0 =", os.path.join(directory, c_file)]
            result = subprocess.run(command, capture_output=True, text=True)

            if result.returncode == 0:
                match = re.search(r"= ([\d.]+);", result.stdout)
                return float(match.group(1))
            else:
                print(
                    f'Could not parse solverStepSize0 in {c_file}, error: {result.stderr}')
                return None
                # raise ValueError(
                #     f'Could not parse solverStepSize0 in {c_file}, error: {result.stderr}')

        code = "from ctypes import *\n\n"
        solver_step_size = extract_solver_step_size()
        if solver_step_size is not None:
            code += f"solver_step_size = {solver_step_size}\n"
        code += """
def structure_to_dict(struct):
    out = {}
    for field, _ in struct._fields_:
        f = getattr(struct, field)
        if isinstance(f, Structure):
            out[field] = f.to_dict()
        elif isinstance(f, Array):
            out[field] = list(f)
        else:
            out[field] = f
    return out

def structure_to_flat_dict(struct, parent_key=''):
    items = []
    for field_name, field_type in struct._fields_:
        new_key = f"{parent_key}.{field_name}" if parent_key else field_name
        if issubclass(field_type, Structure):
            items.extend(structure_to_flat_dict(getattr(struct, field_name), new_key).items())
        else:
            f = getattr(struct, field_name)
            if isinstance(f, Array):
                items.append((new_key, list(f)))
            else:
                items.append((new_key, f))
                
    return dict(items)
        """
        code += "\n\n"

        for struct_name, fields in all_structs.items():
            ctypes_fields = []

            for field_name, c_type in fields:
                base_type, size = extract_array_info(c_type)

                if base_type in c_to_ctypes_map:
                    ctypes_base_type = c_to_ctypes_map[base_type]
                elif base_type in all_structs:
                    ctypes_base_type = base_type
                else:
                    raise ValueError(f"Unsupported C base type: {base_type}")

                # Check if it's an array and handle accordingly
                if size is not None:
                    ctypes_type = f"{ctypes_base_type} * {size}"
                else:
                    ctypes_type = ctypes_base_type

                ctypes_fields.append(f"('{field_name}', {ctypes_type})")

            code += f"class {struct_name}(Structure):\n"
            code += "    _fields_ = [\n"
            for field in ctypes_fields:
                code += f"        {field},\n"
            code += "    ]\n"
            code += """
    def to_dict(self, method: str="default"):
        if method == "flat":
            return structure_to_flat_dict(self)
        else:
            return structure_to_dict(self)
            """
            code += "\n"

            if struct_name in target_structs:
                code += """
    def set(self, variable, value, index=None):
        # Recursively access field names, hierarchy levels defined by "." in variable name
        field_names = variable.split('.')
        current_class = self
        for name in field_names[:-1]:
            current_class = getattr(current_class, name)

        # Handle arrays
        if index is not None:
            getattr(current_class, field_names[-1])[index] =  value
        else:
            setattr(current_class, field_names[-1], value)
                """
                code += "\n"

                code += """
    def get(self, variable):
        # Recursively access field names, hierarchy levels defined by "." in variable name
        field_names = variable.split('.')
        current_class = self
        for name in field_names[:-1]:
            current_class = getattr(current_class, name)

        field_value = getattr(current_class, field_names[-1])

        # Always return a list
        if isinstance(field_value, Array):
            return list(getattr(current_class, field_names[-1]))
        else:
            return [field_value]
                """
                code += "\n"

        return code

    def format_default_interface(leaves: dict, mode: str == 'input') -> dict:
        out = {}

        def get_type(info: str):
            match = re.match(r"([a-zA-Z_]\w*)\s*\[(\d+)\]", info)
            if match:
                base_type, size = match.groups()
                return base_type, int(size)
            return info, 1

        def guess_gui_element(ptype, size):
            if ptype == 'str':
                return 'dropdown'
            elif ptype in ['int', 'float']:
                return 'field'
            elif ptype == 'bool' and size == 1:
                return 'toggle'
            elif ptype == 'bool' and size > 1:
                return 'field'
            return None

        for name, info in leaves.items():
            ctype, size = get_type(info)
            assert ctype in c_to_ctypes_map and c_to_ctypes_map[
                ctype] in ctypes_to_python_map, f'Conversion for {ctype} not known: {name} / {info}'

            out[name] = {
                # "name": name.split('.')[-1],
                "name": name,
                "type": ctypes_to_python_map[c_to_ctypes_map[ctype]],
                "length": size,
                "conversion": "None",
            }

            if mode == 'input':
                ftype = guess_gui_element(
                    ctypes_to_python_map[c_to_ctypes_map[ctype]], size)
                gui_set = {"type": ftype}
                if ftype is not None:
                    gui_set['default'] = None
                    gui_set['sweep'] = ftype == 'field'
                out[name]['gui_settings'] = gui_set
            else:
                out[name]['gui_settings'] = {"enable": True}

        return out

    # Parsing happens here
    # (1) Locate base file in root directory
    directory = os.path.dirname(
        find_file(file=base_file, directory=base_directory))

    # (2) Parse all header files once and save mapping
    extract_all_structs_from_directory(directory)

    # (3) Extract target structs from base header file
    all_structs = extract_specific_structs_from_header(
        os.path.join(directory, base_file), target_structs)

    # (4) Resolve nested structs
    for struct in target_structs:
        all_structs[struct] = resolve_nested_structs(
            struct, all_structs, directory, is_root=True)

    # (5) Order structs
    ordered_structs = order_structs(all_structs)

    if write_interface:
        # Prefilling default interface
        input_leaves = get_leaves(ordered_structs, input_struct)
        output_leaves = get_leaves(ordered_structs, output_struct)
        default_interface = {"inputs": format_default_interface(
            input_leaves, 'input'), "outputs": format_default_interface(output_leaves, 'output')}
        with open(os.path.join(base_directory, 'interface.json'), 'w') as f:
            json.dump(default_interface, f, ensure_ascii=False, indent=4)

    # (6) Generate ctypes python code
    ctypes_code = generate_ctypes_code(ordered_structs, target_structs)

    # (7) Save to file
    if write_file:
        with open(os.path.join(base_directory, "datatypes.py"), 'w') as f:
            f.write(ctypes_code)

    return ctypes_code


if __name__ == '__main__':
    # Example execution
    ctypes_code = extract_datatypes(base_directory=os.path.join(os.path.dirname(__file__), os.pardir, 'models', 'vam', 'model_src_4_0_0_TAG'),
                                    base_file="wrapper_VAM.h", input_struct="ExtU_wrapper_VAM_T", output_struct="ExtY_wrapper_VAM_T", write_file=True,
                                    write_interface=True)
