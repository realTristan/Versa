import contextlib, os, platform, re, secrets, shutil, stat, string, subprocess, sys, time
from datetime import datetime
import psutil

GB = 1000000000


# // Run a function and return "Unknown" when the value isn't available on this computer
def value_or_unknown(func):
    try:
        return func()
    except Exception:
        return "Unknown"


# // Initialize COM for the current thread, WMI needs this outside of the main thread
@contextlib.contextmanager
def com_initialized():
    import pythoncom
    pythoncom.CoInitialize()
    try:
        yield
    finally:
        pythoncom.CoUninitialize()


# // Make the user's name safe to use in a file name
def safe_name(name: str):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("._")[:40] or "user"


# // Get the uuid from the output of "wmic csproduct get uuid"
def parse_uuid(output: str):
    match = re.search(r"\b[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}\b", output)
    return match.group(0).replace("-", "") if match else None


# // Run a command and return its output, or None if it couldn't be run.
# // wmic is no longer installed by default on newer versions of Windows 11
def run_command(*args: str):
    try:
        result = subprocess.run(
            args, capture_output=True, timeout=60,
            encoding="oem" if sys.platform == "win32" else "utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
    except (OSError, subprocess.SubprocessError):
        return None
    # // wmic ends its lines with \r\r\n
    output = result.stdout.replace("\r", "").strip()
    return output if result.returncode == 0 and output else None


class GlobalFunctions:
    def __init__(self, base_dir: str = "."):
        self.base_dir = base_dir

    # // Set the variables used by every file in this session and create the log folder
    def start_session(self, discord_user: str, hwid: str):
        self.discord_user = discord_user
        self.hwid = hwid
        while True:
            self.folder_id = f"{time.strftime('%Y.%m.%d')}_{self.generate_random_string(3)}"
            self.folder = os.path.join(self.base_dir, self.folder_id)
            try:
                os.mkdir(self.folder)
                break
            except FileExistsError:
                continue

    # // Function to return hash results string
    @staticmethod
    def hash_results(file: str, file_hash: str, entered_hash: str):
        entered_hash = entered_hash.strip()
        if not entered_hash:
            hash_status = file_status = "Not Compared (no hash entered)"
        elif file_hash.lower() == entered_hash.lower():
            hash_status, file_status = "Matching", "Not Edited"
        else:
            hash_status, file_status = "Different", "Edited"
        return f'Results:\n\nFile Name: {os.path.normpath(file)}\nFile Hash: {file_hash}\nEntered Hash: {entered_hash}\n\nHash Status: {hash_status}\nFile Status: {file_status}'

    # // Check if spoofer active
    @staticmethod
    def check_spoofer(hwid: str):
        return "HWID" if "00000000" in hwid else "None"

    # // Function to get the user's hwid
    @staticmethod
    def get_hwid():
        hwid = parse_uuid(run_command("wmic", "csproduct", "get", "uuid") or "")
        if hwid:
            return hwid

        # // Get the same value through WMI when wmic isn't installed
        try:
            import wmi
            with com_initialized():
                return parse_uuid(wmi.WMI().Win32_ComputerSystemProduct()[0].UUID) or "Unknown"
        except Exception:
            return "Unknown"

    # // Function to generate a random string
    @staticmethod
    def generate_random_string(length: int):
        return "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(length))

    # // Path of the program list with the provided file code
    def programs_file(self, file_id: str):
        return os.path.join(self.folder, f"programs_{safe_name(self.discord_user)}_{file_id}.txt")

    # // Generate a file code that isn't already used in this session
    def new_file_id(self):
        while True:
            file_id = self.generate_random_string(3)
            if not os.path.exists(self.programs_file(file_id)):
                return file_id

    # // Create a new zip file with logs in it
    def create_zip_file(self):
        zip_file = os.path.join(self.base_dir, f"{safe_name(self.discord_user)}_{self.folder_id}")
        return shutil.make_archive(zip_file, "zip", self.folder)

    # // Create the key / mouse logs file
    def create_logs_file(self):
        log_file = os.path.join(self.folder, f"{time.strftime('%Y.%m.%d')}_logs.txt")
        with open(log_file, "w", encoding="utf-8") as f:
            f.write(f"[Key / Mouse Logs]\n\nUser: {self.discord_user}\nUser ID: {self.hwid}\nFile Created: {time.ctime()}\n\n\n")
        return log_file

    # // Function to hash file data
    @staticmethod
    def hash_file_data(file: str, hasher):
        with open(file, "rb") as f:
            for byte_block in iter(lambda: f.read(65536), b""):
                hasher.update(byte_block)
        return hasher.hexdigest()

    # // The information at the top of every program list
    def file_header(self, file_id: str):
        return f"[VAC User/File Information]\n\nUser: {self.discord_user}\nUser ID: {self.hwid}\nFile Code: {file_id}\n\nCurrent Time: {time.ctime()} | {datetime.now()}\n\n\n"

    # // Mark a finished file as read only
    @staticmethod
    def lock_file(file: str):
        os.chmod(file, stat.S_IREAD)

    # // Creates a new program list and screenshot, returns the path of both
    def create_new_log_files(self, file_id: str):
        from PIL import ImageGrab

        # // Create the program list
        log_file = self.programs_file(file_id)
        with open(log_file, "w", encoding="utf-8") as f:
            f.write(self.file_header(file_id))
            for title, content in (
                ("Process List", run_command("wmic", "process", "list", "brief") or self.process_list()),
                ("Process Executable Path List", run_command("wmic", "process", "get", "Description,ProcessID,ExecutablePath") or self.process_paths()),
                ("Process Service List", run_command("wmic", "service", "list", "brief") or self.service_list()),
            ):
                f.write(f"[{title}]\n{'-' * (len(title) + 2)}\n\n{content}\n\n\n")
        self.lock_file(log_file)

        # // Create new Screenshot
        screenshot = os.path.join(self.folder, f"{time.strftime('%Y.%m.%d.%H.%M')}_{file_id}.png")
        ImageGrab.grab().save(screenshot)
        return log_file, screenshot

    # // Same lists as above for computers without wmic
    @staticmethod
    def process_list():
        return "\n".join(f"{proc.pid}  {value_or_unknown(proc.name)}" for proc in psutil.process_iter())

    @staticmethod
    def process_paths():
        return "\n".join(f"{proc.pid}  {value_or_unknown(proc.name)}  {value_or_unknown(proc.exe)}" for proc in psutil.process_iter())

    @staticmethod
    def service_list():
        return value_or_unknown(lambda: "\n".join(f"{s.name()}  {value_or_unknown(s.status)}" for s in psutil.win_service_iter()))

    # // Function to get the detailed specs
    def pc_specs(self):
        import wmi
        with com_initialized():
            c = value_or_unknown(wmi.WMI)
            os_name = value_or_unknown(lambda: c.Win32_OperatingSystem()[0].Name.split("|")[0])
            cpu = value_or_unknown(lambda: c.Win32_Processor()[0].Name)
            gpu = value_or_unknown(lambda: c.Win32_VideoController()[0].Name)
            c = None  # // Has to be released before COM is uninitialized
        ram = psutil.virtual_memory()
        freq = value_or_unknown(psutil.cpu_freq)
        per_cpu = psutil.cpu_percent(interval=1, percpu=True)
        return f'''[Computer Specs]
----------------
OS Name: {os_name}
Hardware ID: {self.hwid}
Operating System Version: {platform.version()}
CPU: {cpu}
Graphics Card: {gpu}
Total RAM Installed: {round(ram.total / GB, 2)}GB
Available RAM: {round(ram.available / GB, 2)}GB
Used RAM: {round(ram.used / GB, 2)}GB
RAM Usage: {ram.percent}%
Current CPU Utilization: {round(sum(per_cpu) / max(len(per_cpu), 1), 1)}
Current Per-CPU Utilization: {per_cpu}
Current CPU Frequency: {value_or_unknown(lambda: freq.current)}
Min CPU Frequency: {value_or_unknown(lambda: freq.min)}
Max CPU Frequency: {value_or_unknown(lambda: freq.max)}
Number of Physical Cores: {psutil.cpu_count(logical=False)}
Number of Logical Cores: {psutil.cpu_count(logical=True)}
Computer Network Name: {platform.node()}
Machine Type: {platform.machine()}
Processor Type: {platform.processor()}
Platform Type: {platform.platform()}


'''

    # // Details for a single process. Any of these can fail when the process
    # // has closed or when we aren't allowed to read it
    @staticmethod
    def process_details(count: int, proc):
        started = value_or_unknown(lambda: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(proc.create_time())))
        return (
            f"\nProcess {count}: {value_or_unknown(proc.name)}\nProcess ID: {proc.pid}\n"
            f"Process Status: {value_or_unknown(proc.status)}\nProcess Started: {started}\n"
            f"File Directory: {value_or_unknown(proc.cwd)}\nExecution Module: {value_or_unknown(proc.exe)}\n\n"
        )

    # // Create the detailed logs from the psutil library. This takes a few
    # // seconds, so don't call it from the UI thread
    def create_psutil_logs(self):
        log_file = self.programs_file(self.new_file_id())
        with open(log_file, "w", encoding="utf-8") as f:
            f.write(self.file_header(self.file_code(log_file)))
            f.write(self.pc_specs())
            f.write("[Running Programs]\n------------------\n")
            for count, proc in enumerate(psutil.process_iter()):
                f.write(self.process_details(count, proc))
        self.lock_file(log_file)
        return log_file

    # // Get the file code from the path of a program list
    @staticmethod
    def file_code(log_file: str):
        return os.path.splitext(log_file)[0].rsplit("_", 1)[1]
