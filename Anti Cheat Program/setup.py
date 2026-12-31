from cx_Freeze import setup, Executable

# ADD FILES
files = ['icon.ico','data/', 'images/','themes/']

# MODULES THAT CX FREEZE CAN'T FIND ON ITS OWN
includes = ['wmi', 'pythoncom', 'pynput.keyboard._win32', 'pynput.mouse._win32']

# TARGET
target = Executable(
    script="main.py",
    base="gui",
    icon="icon.ico"
)


# SETUP CX FREEZE
setup(
    name = "Versa Anti Cheat",
    version = "1.0",
    description = "Advanced Gaming Anti Cheat",
    author = "Versa Programs",
    options = {'build_exe': {'include_files': files, 'includes': includes}},
    executables = [target]
    
)
