import re
import argparse


def increment_version(version):
    parts = version.split('.')
    major, minor, patch_suffix = int(parts[0]), int(parts[1]), parts[2]

    # Match and separate the patch number and suffix
    patch_match = re.match(r"(\d+)(.*)", patch_suffix)
    patch = int(patch_match.group(1))

    if patch < 9:
        patch += 1
    else:
        patch = 0
        if minor < 9:
            minor += 1
        else:
            minor = 0
            major += 1

    return f"{major}.{minor}.{patch}"


def main(current_version=None):
    setup_file = 'setup.py'

    with open(setup_file, 'r') as file:
        setup_contents = file.read()

    version_match = re.search(
        r"version\s*=\s*['\"]([^'\"]+)['\"]", setup_contents)

    if not current_version:
        current_version = version_match.group(1)
    new_version = increment_version(current_version)

    new_setup_contents = re.sub(
        r"(version\s*=\s*['\"])([^'\"]+)(['\"])", f"version='{new_version}'", setup_contents)

    with open(setup_file, 'w') as file:
        file.write(new_setup_contents)

    print(f"Version incremented from {current_version} to {new_version}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        prog="increment_version",
        description="Increment Model Wrapper version string in setup.py"
    )
    parser.add_argument("-c", "--current_version", dest="current_version", required=False, type=str,
                        help="Specifies the current version string to be used as a base.")

    args = parser.parse_args()

    main(current_version=args.current_version if "current_version" in args else None)
