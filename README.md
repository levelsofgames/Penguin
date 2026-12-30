# Penguin

A small Linux desktop utility for the stuff I keep opening five different windows for.

![Penguin showing the last minute of CPU and memory usage, disk space, network speeds and a temperature sensor](preview.png)

The screenshot uses sample readings. The app reads your machine's own counters from `/proc` and `/sys`.

## Run it

On CachyOS or Arch with Python and PySide6 installed, run `python penguin.py` from this folder. The distro package for the bindings is `pyside6`.

For a separate environment, use Python 3.10+ with venv and pip. These commands also work in fish.

```sh
git clone https://github.com/levelsofgames/Penguin.git
cd Penguin
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python penguin.py
```

Run it as your normal desktop user. If you already have PySide2 with QtSvg, Penguin can use that too.

To add Penguin to your app menu, run `.venv/bin/python shortcut.py` or `python shortcut.py` if you're using system packages. Keep this folder in place. Run the same command with `--remove` to remove the shortcut.

## What's in 0.1

- **Overview** tracks CPU, memory, uptime, home drive space and network throughput. The warmest readable sensor is shown first. Open **All sensors** for individual readings. Network totals include virtual interfaces, so VPN traffic can count twice.
- **Applications** launches desktop entries through `gio`. Switch to **Packages** to search installed packages, copy a removal command or run it in a terminal. The package list includes libraries. Read the full transaction before agreeing to any removals, then refresh the list.
- **Startup** manages XDG login items. You can add a launcher from Applications. Disabling a system entry creates a personal copy in `$XDG_CONFIG_HOME/autostart` (usually `~/.config/autostart`). Remove that copy to follow system changes again. Services and saved desktop sessions are separate.
- **Cleanup** scans thumbnail caches, pip downloads, cached wheels and Mesa shaders. Pick an age, scan, then select the categories you want. Deletion is permanent. Close the relevant apps first. Skipped files can include links, files owned by other users and files changed since the scan.
- **Appearance** sets installed GTK, icon and pointer themes through `xfconf-query` on XFCE or `gsettings` on GNOME. Some apps ignore GTK themes. On other desktops the settings button tries to open the desktop's own tools.

Package backends target Arch and CachyOS (pacman), Debian and Ubuntu (dpkg and apt), Fedora (rpm and dnf), and Flatpak. Availability depends on the commands installed locally. This is an early release. Testing so far covers headless Qt on Linux and sample package and sensor data. Full desktop and distribution testing is still needed.

## Development

Run `python -m unittest -v` with the same interpreter you use for Penguin. The window test uses Qt's offscreen platform, and cleanup tests run in temporary directories.

If something breaks, include your distro, desktop, Python and Qt versions, and the steps to reproduce it in an [issue](https://github.com/levelsofgames/Penguin/issues). Remove personal paths and usernames from logs before posting.

[MIT license](LICENSE)
