# Versa Anti Cheat ![Stars](https://img.shields.io/github/stars/realTristan/Versa?color=brightgreen) ![Watchers](https://img.shields.io/github/watchers/realTristan/Versa?label=Watchers)

# Warnings
- This was one of my first Python projects, and it has security problems that I fixed by starting over: [Reborn](https://github.com/realTristan/Reborn) is the new version, written in Rust. Use that one instead.
- Don't use Versa for a competitive tournament.
- This is one of the first versions, so it's older than the ones that were released.

# About
Versa is an anti cheat for online tournaments that sends its reports to a discord channel.
- It logs key presses and mouse clicks, and warns the host about auto clickers: 25 clicks per second or more for 5 seconds, or 50 clicks with almost exactly the same time between them. It can't find a slower one that uses random delays.
- It takes screenshots and lists the programs that are running.
- It comes with a discord bot that creates the VAC keys for the players.

BIG THANKS to Wanderson for the free to use ui components (https://www.youtube.com/channel/UCy1fv5dh3wQEem1nFAUBJzw)

![The home screen](.github/home.webp)
![The anti cheat screen, where you enter your key and press Start](.github/anti-cheat.webp)
![The settings, with the VAC key generator and the file hash checker](.github/settings.webp)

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

The key and mouse logs are never sent on their own. The host can ask for the zip file, which you can send with the Upload Logs button. Discord only takes small files (about 10 MB), and the zip has every screenshot in it, so send a bigger one to the host another way.

### Give it to your players
There's no download, so build it yourself. Run `python setup.py build` on Windows, zip the folder that it creates in `build`, and send it to your players. The bot only sends them their VAC key.

## Discord Bot
1. Create a bot on the [discord developer portal](https://discord.com/developers/applications), and enable its Server Members and Message Content intents.
2. Invite it to your server with the Manage Roles, Manage Channels and Manage Webhooks permissions.
3. Install and start it:
```
cd "Anti Cheat Discord Bot"
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python main.py
```
On macOS and Linux, use `python3 -m venv venv`, `source venv/bin/activate` and `cp .env.example .env` instead.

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
