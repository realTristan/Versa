# Versa Anti Cheat ![Stars](https://img.shields.io/github/stars/realTristan/Versa?color=brightgreen) ![Watchers](https://img.shields.io/github/watchers/realTristan/Versa?label=Watchers)

# Warnings
- This was one of my first projects when learning Python. There are many security vulnerabilities which I am working out in my new anti-cheat: Reborn.
- I do not recommend using anything from this repository in competitive tournaments. 
- This is one of the first versions of Versa. This codebase is outdated from the actual released versions.
- Also check out Reborn which is made in Rust for WAY more security.

# About
Versa Anti Cheat is an advanced gaming anti cheat that makes your life easier by integrating discord webhooks into the program. 
   - The program logs key and mouse clicks, and warns the host about auto clickers: 25 clicks per second or more for 5 seconds, or 50 clicks with almost exactly the same time between them. It can't find an auto clicker that uses random delays.
   - It takes screenshots and lists all running programs on the user's computer and sends them to a discord channel of your choosing!
   
Versa Anti Cheat also comes with a discord bot to help create VAC Keys more efficiently!

BIG THANKS to Wanderson for the free to use ui components (https://www.youtube.com/channel/UCy1fv5dh3wQEem1nFAUBJzw)

![VAC5](https://user-images.githubusercontent.com/75189508/121789350-4274f100-cba3-11eb-8692-080de3d57df0.png)![VAC1](https://user-images.githubusercontent.com/75189508/121944647-dcae7380-cd20-11eb-952e-2584438fc987.png)
![VAC1 5](https://user-images.githubusercontent.com/75189508/121944649-dd470a00-cd20-11eb-9a62-72fc17fc2800.png)
![VAC2](https://user-images.githubusercontent.com/75189508/121789352-430d8780-cba3-11eb-8964-aaa8a6fbaccd.png)
![VAC3](https://user-images.githubusercontent.com/75189508/121789353-430d8780-cba3-11eb-83a6-cb1230daef59.png)
![image](https://user-images.githubusercontent.com/75189508/132435562-8e2726cc-7041-4632-9cdb-1002886757dd.png)

# Setup
## Program
The program only works on Windows and needs Python 3.11 or newer.
```
cd "Anti Cheat Program"
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python main.py
```
Enter your VAC key and Discord ID, then press Start. Nothing is tracked before you press Start or after you press Stop. While it's running, every key you press and the position of every click are written to the logs on your computer, so don't type any passwords. The logs are saved in a new folder next to main.py, together with a zip file of it.

If there's a VAC key, these are sent to its discord channel:
- A list of the running programs and a screenshot, at most a minute apart
- Your hardware ID, and information about your computer such as its name and graphics card
- A warning when it finds an auto clicker
- One last list of the running programs and the hash of the zip file after you press Stop, so that the host can check whether someone edited it

The key and mouse logs are never sent on their own. The host can ask for the zip file, which you can send with the Upload Logs button.

To build the .exe, run `python setup.py build`. It will be in the build folder.

## Discord Bot
1. Create a bot on the [discord developer portal](https://discord.com/developers/applications), and enable its Server Members and Message Content intents.
2. Invite it to your server with the Manage Roles, Manage Channels and Manage Webhooks permissions.
3. Install and start it:
```
cd "Anti Cheat Discord Bot"
pip install -r requirements.txt
copy .env.example .env
python main.py
```
Paste the bot token into .env before you run main.py. Don't share or commit that file.

Use `=key` to create a VAC key for yourself, or `=key @user` to create one for someone else (requires the Manage Webhooks permission). Everyone else can only create 3 keys a minute. A VAC key is a discord webhook URL in base64, so anyone who has it can send messages to that channel.

## Tests
From the root of the repository, with the requirements of both installed:
```
python -m unittest discover -s tests
```
On Linux, only PySide6, Pillow, psutil and requests are needed for the program's tests.

The code style is checked with [ruff](https://docs.astral.sh/ruff/), its settings are in pyproject.toml:
```
ruff check .
ruff format .
```

# License
MIT License

Copyright (c) 2022 Tristan Simpson

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
