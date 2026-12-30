import os
import sys
from pathlib import Path
from linux import data

if os.getuid()==0:
    sys.exit("Run this as your desktop user.")

target = data / "applications/io.github.levelsofgames.Penguin.desktop"
if sys.argv[1:] == ["--remove"]:
    target.unlink(missing_ok=True)
    sys.exit()

from ui import logo

def quote(value):
    text = str(value).replace("%","%%")
    for character in ('\\','"','`','$'):
        text = text.replace(character,'\\'+character)
    return '"' + text.replace('\\','\\\\') + '"'


script = Path(__file__).resolve().with_name("penguin.py")
target.parent.mkdir(parents=True,exist_ok=True)
target.write_text(f"""[Desktop Entry]
Type=Application
Name=Penguin
Exec={quote(sys.executable)} {quote(script)}
Icon={logo}
Terminal=false
Categories=System;Monitor;
""")
print(target)
