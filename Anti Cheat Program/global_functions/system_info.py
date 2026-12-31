import platform
import time

import psutil

from .config import UNKNOWN
from .windows import com_initialized, parse_uuid, run_command

BYTES_PER_GB = 1_000_000_000
CPU_SAMPLE_SECONDS = 1
SPOOFED_HWID = "00000000"


def value_or_unknown(function):
    """Run a function, and return "Unknown" if the value isn't available on this computer"""
    try:
        return function()
    except Exception:
        return UNKNOWN


def format_section(title: str, content: str):
    heading = f"[{title}]"
    underline = "-" * len(heading)

    return f"{heading}\n{underline}\n\n{content}\n\n\n"


# HARDWARE ID
# ///////////////////////////////////////////////////////////////
def get_hwid_from_wmi():
    import wmi

    with com_initialized():
        product = wmi.WMI().Win32_ComputerSystemProduct()[0]
        return parse_uuid(product.UUID)


def get_hwid():
    output = run_command("wmic", "csproduct", "get", "uuid")
    hwid = parse_uuid(output or "")

    if hwid is not None:
        return hwid

    # Get the same value through WMI when wmic isn't installed
    return value_or_unknown(get_hwid_from_wmi) or UNKNOWN


def check_spoofer(hwid: str):
    """Some spoofers fill the ID with zeros, but some manufacturers do too"""
    if SPOOFED_HWID in hwid:
        return "Maybe, the HWID has a lot of zeros. This is also normal for some motherboards"

    return "None"


# PROGRAM LISTS
# ///////////////////////////////////////////////////////////////
def list_processes():
    lines = []

    for process in psutil.process_iter():
        name = value_or_unknown(process.name)
        lines.append(f"{process.pid}  {name}")

    return "\n".join(lines)


def list_process_paths():
    lines = []

    for process in psutil.process_iter():
        name = value_or_unknown(process.name)
        path = value_or_unknown(process.exe)
        lines.append(f"{process.pid}  {name}  {path}")

    return "\n".join(lines)


def list_services():
    lines = []

    for service in psutil.win_service_iter():
        status = value_or_unknown(service.status)
        lines.append(f"{service.name()}  {status}")

    return "\n".join(lines)


def get_program_lists():
    """The running programs from wmic, or the same lists from psutil if it isn't installed"""
    processes = run_command("wmic", "process", "list", "brief")
    if processes is None:
        processes = list_processes()

    paths = run_command("wmic", "process", "get", "Description,ProcessID,ExecutablePath")
    if paths is None:
        paths = list_process_paths()

    services = run_command("wmic", "service", "list", "brief")
    if services is None:
        services = value_or_unknown(list_services)

    sections = [
        format_section("Process List", processes),
        format_section("Process Executable Path List", paths),
        format_section("Process Service List", services),
    ]
    return "".join(sections)


# COMPUTER SPECS
# ///////////////////////////////////////////////////////////////
def get_wmi_specs():
    import wmi

    with com_initialized():
        client = value_or_unknown(wmi.WMI)

        specs = {
            "OS Name": value_or_unknown(
                lambda: client.Win32_OperatingSystem()[0].Name.split("|")[0]
            ),
            "CPU": value_or_unknown(lambda: client.Win32_Processor()[0].Name),
            "Graphics Card": value_or_unknown(lambda: client.Win32_VideoController()[0].Name),
        }

        # The client has to be released before COM is uninitialized
        client = None

    return specs


def get_ram_specs():
    ram = psutil.virtual_memory()

    def to_gb(size: int):
        return f"{round(size / BYTES_PER_GB, 2)}GB"

    return {
        "Total RAM Installed": to_gb(ram.total),
        "Available RAM": to_gb(ram.available),
        "Used RAM": to_gb(ram.used),
        "RAM Usage": f"{ram.percent}%",
    }


def get_cpu_specs():
    per_cpu = psutil.cpu_percent(interval=CPU_SAMPLE_SECONDS, percpu=True)
    average = sum(per_cpu) / max(len(per_cpu), 1)
    frequency = value_or_unknown(psutil.cpu_freq)

    return {
        "Current CPU Utilization": round(average, 1),
        "Current Per-CPU Utilization": per_cpu,
        "Current CPU Frequency": value_or_unknown(lambda: frequency.current),
        "Min CPU Frequency": value_or_unknown(lambda: frequency.min),
        "Max CPU Frequency": value_or_unknown(lambda: frequency.max),
        "Number of Physical Cores": psutil.cpu_count(logical=False),
        "Number of Logical Cores": psutil.cpu_count(logical=True),
    }


def get_platform_specs():
    return {
        "Operating System Version": platform.version(),
        "Computer Network Name": platform.node(),
        "Machine Type": platform.machine(),
        "Processor Type": platform.processor(),
        "Platform Type": platform.platform(),
    }


def get_computer_specs(hwid: str):
    specs = {
        "Hardware ID": hwid,
        **get_wmi_specs(),
        **get_ram_specs(),
        **get_cpu_specs(),
        **get_platform_specs(),
    }

    lines = []
    for name, value in specs.items():
        lines.append(f"{name}: {value}")

    return format_section("Computer Specs", "\n".join(lines))


# PROCESS DETAILS
# ///////////////////////////////////////////////////////////////
def get_start_time(process):
    started = time.localtime(process.create_time())
    return time.strftime("%Y-%m-%d %H:%M:%S", started)


def format_process(number: int, process):
    """
    Details for a single process. Any of these can fail when the
    process has closed or when we aren't allowed to read it.
    """
    lines = [
        f"Process {number}: {value_or_unknown(process.name)}",
        f"Process ID: {process.pid}",
        f"Process Status: {value_or_unknown(process.status)}",
        f"Process Started: {value_or_unknown(lambda: get_start_time(process))}",
        f"File Directory: {value_or_unknown(process.cwd)}",
        f"Execution Module: {value_or_unknown(process.exe)}",
    ]
    return "\n".join(lines)


def get_process_details():
    processes = []

    for number, process in enumerate(psutil.process_iter()):
        processes.append(format_process(number, process))

    return format_section("Running Programs", "\n\n\n".join(processes))
