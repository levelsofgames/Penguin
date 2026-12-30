import os
import platform
import re
import shutil
import stat
import subprocess
import tempfile
import time
from pathlib import Path

home = Path.home()


def xdg(key, fallback):
    path = Path(os.getenv("XDG_" + key) or fallback)
    return path if path.is_absolute() else Path(fallback)


config = xdg("CONFIG_HOME", home / ".config")
cache = xdg("CACHE_HOME", home / ".cache")
data = xdg("DATA_HOME", home / ".local/share")
desktops = os.getenv("XDG_CURRENT_DESKTOP", "").upper().split(":")
desktop = os.getenv("XDG_CURRENT_DESKTOP") or os.getenv("DESKTOP_SESSION", "Linux")


def roots(key, default):
    return [Path(p) for p in (os.getenv("XDG_" + key) or default).split(":") if p.startswith("/")]


autodirs = [config / "autostart"] + [p / "autostart" for p in roots("CONFIG_DIRS", "/etc/xdg")]
datadirs = [data] + roots("DATA_DIRS", "/usr/local/share:/usr/share")


def run(*args):
    out = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=40,
                         env=dict(os.environ, LC_ALL="C"))
    if out.returncode:
        raise RuntimeError(out.stderr.strip()[:500] or f"{args[0]} exited with {out.returncode}")
    return out.stdout.strip()


def size(n):
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if n < 1024 or unit == "TiB":
            return f"{n:.0f} B" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def read(path):
    try:
        return Path(path).read_text(errors="replace").strip()
    except OSError:
        return ""


def distro():
    try:
        return platform.freedesktop_os_release().get("PRETTY_NAME", "Linux")
    except (AttributeError, OSError):
        return "Linux"


def cpu():
    ticks = list(map(int, read("/proc/stat").splitlines()[0].split()[1:9]))
    return sum(ticks), sum(ticks[3:5])


def utilization(old, new):
    total = new[0] - old[0]
    return max(0, min(100, 100 - 100 * (new[1] - old[1]) / total)) if total > 0 else 0


def memory():
    fields = {p[0]: int(p[1])*1024 for p in map(str.split, read("/proc/meminfo").splitlines()) if len(p) > 1}
    total = fields["MemTotal:"]
    return total - fields.get("MemAvailable:", fields["MemFree:"]), total


def network():
    rx = tx = 0
    for line in read("/proc/net/dev").splitlines()[2:]:
        name, _, line = line.rpartition(":")
        fields = line.split()
        if name.strip() != "lo" and len(fields) >= 9:
            rx += int(fields[0])
            tx += int(fields[8])
    return rx, tx


def sensors():
    values = []
    for path in sorted(Path("/sys/class/hwmon").glob("*/temp*_input")):
        name = read(path.parent / "name")
        label = read(path.with_name(path.name.replace("_input", "_label"))) or path.stem.split("_")[0]
        values.append((name + "  ·  " + label, read(path)))
    if not values:
        for path in Path("/sys/class/thermal").glob("thermal_zone*"):
            values.append((read(path / "type"), read(path / "temp")))
    return [(name, int(n)/1000) for name, n in values if n.lstrip("-").isdigit() and -40000 <= int(n) <= 180000]


def packages():
    rows, errors = [], []
    commands = [
        ("pacman", ["pacman", "-Q"]),
        ("apt", ["dpkg-query", "-W", "-f=${db:Status-Status} ${binary:Package} ${Version}\\n"]),
        ("dnf", ["rpm", "-qa", "--qf", "%{NAME}.%{ARCH} %{VERSION}-%{RELEASE}\\n"])
    ]
    for manager, cmd in commands:
        if not shutil.which(cmd[0]):
            continue
        try:
            for line in run(*cmd).splitlines():
                if manager == "apt":
                    if not line.startswith("installed "):
                        continue
                    line = line[10:]
                fields = line.split()
                if len(fields) >= 2:
                    rows.append((fields[0], fields[1], manager))
            if rows:
                break
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as e:
            errors.append(str(e))
    if shutil.which("flatpak"):
        for scope in ("user", "system"):
            try:
                for line in run("flatpak", "list", "--app", "--"+scope, "--columns=ref,version").splitlines():
                    ref, _, version = line.partition("\t")
                    if "/" in ref:
                        rows.append((ref, version, "flatpak " + scope))
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as e:
                errors.append(str(e))
    return sorted(rows, key=lambda row: row[0].lower()), errors


def remove_command(name, manager):
    if not re.fullmatch(r"[a-zA-Z0-9_@+][a-zA-Z0-9._+@:/~-]*", name):
        raise ValueError("This package name is unsupported.")
    cmd = {"pacman": ["sudo", "pacman", "-R"], "apt": ["sudo", "apt", "remove"],
           "dnf": ["sudo", "dnf", "remove"], "flatpak user": ["flatpak", "uninstall", "--user"],
           "flatpak system": ["flatpak", "uninstall", "--system"]}[manager]
    return cmd + [name]


def terminal(cmd):
    for program, flag in [("xfce4-terminal", "-x"), ("kgx", "--"), ("gnome-terminal", "--"),
                          ("konsole", "-e"), ("x-terminal-emulator", "-e"), ("kitty", "--"), ("xterm", "-e")]:
        if shutil.which(program):
            subprocess.Popen([program, flag, *cmd])
            return
    raise RuntimeError("No compatible terminal found. Copy the command instead.")


def fields(text):
    section = False
    result = {}
    for line in text.splitlines():
        if line.startswith("["):
            section = line.strip() == "[Desktop Entry]"
        elif section and "=" in line:
            key, value = line.split("=", 1)
            result[key.strip()] = value.strip()
    return result


def entries(folders):
    seen = set()
    for folder in folders:
        for path in sorted(folder.glob("*.desktop")):
            if path.name in seen or not path.is_file():
                continue
            seen.add(path.name)
            info = fields(read(path))
            if info.get("Type") != "Application" or not info.get("Exec"):
                continue
            only = info.get("OnlyShowIn", "").upper().strip(";").split(";")
            exclude = info.get("NotShowIn", "").upper().strip(";").split(";")
            if any(desktops) and ((any(only) and not set(only).intersection(desktops)) or
                                  (set(exclude) - {""}).intersection(desktops)):
                continue
            yield path, info


def enabled(info):
    return info.get("Hidden", "").lower() != "true" and info.get("X-GNOME-Autostart-enabled", "").lower() != "false"


def write_entry(name, text):
    folder = autodirs[0]
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / name
    with tempfile.NamedTemporaryFile(mode="w", dir=folder, delete=False) as f:
        try:
            f.write(text)
            f.close()
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def toggle(path, on):
    text = path.read_text()
    if not fields(text).get("Exec"):
        raise ValueError("Entry changed. Refresh first.")
    lines, main = [], False
    for line in text.splitlines():
        if line.startswith("["):
            main = line.strip() == "[Desktop Entry]"
            lines.append(line)
            if main:
                lines += ["Hidden=" + str(not on).lower(), "X-GNOME-Autostart-enabled=" + str(on).lower()]
        elif not main or line.partition("=")[0].strip() not in ("Hidden", "X-GNOME-Autostart-enabled"):
            lines.append(line)
    write_entry(path.name, "\n".join(lines)+"\n")


def add_startup(path):
    text = path.read_text()
    info = fields(text)
    if path.suffix != ".desktop" or not info.get("Exec") or info.get("Type") != "Application" or not enabled(info):
        raise ValueError("Choose an enabled application launcher (.desktop).")
    if any((folder / path.name).exists() for folder in autodirs):
        raise ValueError("An entry with that filename already exists.")
    write_entry(path.name, text)


buckets = {
    "Thumbnail previews": ("thumbnails/normal", "thumbnails/large", "thumbnails/x-large", "thumbnails/xx-large"),
    "Failed previews": ("thumbnails/fail",),
    "pip downloads": ("pip/http", "pip/http-v2"),
    "pip wheels": ("pip/wheels",),
    "Mesa shader cache": ("mesa_shader_cache",)
}


def cached_files(group, days, selected=None):
    cutoff = time.time() - days*86400
    if cache == Path("/") or not cache.is_absolute():
        raise ValueError("Invalid cache directory.")
    result, skipped = {}, 0
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    for sub in buckets[group]:
        fd = None
        try:
            fd = os.open(cache, flags)
            for part in sub.split("/"):
                child = os.open(part, flags, dir_fd=fd)
                os.close(fd)
                fd = child
            device = os.fstat(fd).st_dev
            for root, dirs, names, base in os.fwalk(".", dir_fd=fd, follow_symlinks=False):
                for folder in dirs.copy():
                    if os.stat(folder, dir_fd=base, follow_symlinks=False).st_dev != device:
                        dirs.remove(folder)
                for name in names:
                    try:
                        s = os.stat(name, dir_fd=base, follow_symlinks=False)
                        if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_mtime >= cutoff or s.st_uid != os.getuid():
                            continue
                        key = str(Path(sub) / root / name)
                        stamp = (s.st_dev, s.st_ino, s.st_mtime_ns, s.st_size)
                        if selected is not None:
                            if selected.get(key) != stamp:
                                continue
                            os.unlink(name, dir_fd=base)
                        result[key] = stamp
                    except OSError:
                        skipped += 1
        except FileNotFoundError:
            pass
        except OSError:
            skipped += 1
        finally:
            if fd is not None:
                os.close(fd)
    return result, skipped


def themes(folder, marker):
    locations = [home / ("."+folder)] + [d / folder for d in datadirs]
    return sorted({p.parent.name for location in locations for p in location.glob("*/"+marker)}, key=str.lower)


def appearance():
    if "XFCE" in desktops:
        return {"GTK theme": ("/Net/ThemeName", "themes", "gtk-3.0"),
                "Icons": ("/Net/IconThemeName", "icons", "index.theme"),
                "Pointer": ("/Gtk/CursorThemeName", "icons", "cursors")}
    if "GNOME" in desktops:
        return {"GTK theme": ("gtk-theme", "themes", "gtk-3.0"),
                "Icons": ("icon-theme", "icons", "index.theme"),
                "Pointer": ("cursor-theme", "icons", "cursors")}
    return {}


def setting(key, value=None):
    if "XFCE" in desktops:
        cmd = ["xfconf-query", "-c", "xsettings", "-p", key]
        if value is not None:
            cmd += ["-n", "-t", "string", "-s", value]
        return run(*cmd)
    if "GNOME" in desktops:
        schema = "org.gnome.desktop.interface"
        if value is None:
            return run("gsettings", "get", schema, key).strip("'")
        return run("gsettings", "set", schema, key, repr(value))
    raise RuntimeError("Unsupported desktop")
