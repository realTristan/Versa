import os
import sys


def get_base_dir():
    """The folder of the program. The data, images and logs are kept next to it"""
    is_packaged = getattr(sys, "frozen", False)

    if is_packaged:
        program_path = sys.executable
    else:
        program_path = os.path.dirname(__file__)

    return os.path.dirname(os.path.abspath(program_path))


BASE_DIR = get_base_dir()
DATA_FILE = os.path.join(BASE_DIR, "data", "data.json")

UNKNOWN = "Unknown"
DATE_FORMAT = "%Y.%m.%d"
DATE_TIME_FORMAT = "%Y.%m.%d.%H.%M"
