import os
import time
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import linux as host
import penguin as p


class Linux(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        folders = [self.root / "user", self.root / "system"]
        for folder in folders:
            folder.mkdir()
        changes = patch.multiple(host,cache=self.root,autodirs=folders,desktops=["XFCE"])
        changes.start()
        self.addCleanup(changes.stop)

    def test_usage(self):
        self.assertEqual(host.utilization((100,25),(200,100)),25)
        self.assertEqual(host.utilization((100,25),(100,25)),0)
        self.assertEqual(host.size(1024),"1.0 KiB")

    def test_sensor(self):
        folder = self.root / "hwmon0"
        folder.mkdir()
        path = folder / "temp1_input"
        path.write_text("47500")
        (folder / "name").write_text("coretemp")
        (folder / "temp1_label").write_text("Package")
        with patch.object(Path,"glob",return_value=[path]):
            self.assertEqual(host.sensors(),[("coretemp  ·  Package",47.5)])

    def test_autostart(self):
        path = host.autodirs[1] / "test.desktop"
        text = "[Desktop Entry]\nName=Hello\nType=Application\nExec=example %U\nOnlyShowIn=XFCE;\n[Desktop Action Help]\nExec=other\n"
        path.write_text(text)
        host.toggle(path,False)
        local,info = list(host.entries(host.autodirs))[0]
        self.assertFalse(host.enabled(info))
        self.assertEqual(info["Exec"],"example %U")
        self.assertEqual(path.read_text(),text)
        self.assertIn("Exec=other",local.read_text())
        host.toggle(local,True)
        self.assertTrue(host.enabled(host.fields(local.read_text())))
        self.assertEqual(local.read_text().count("Hidden="),1)

    def test_add(self):
        path = self.root / "new.desktop"
        path.write_text("[Desktop Entry]\nName=Test\nType=Application\nExec=example\n")
        host.add_startup(path)
        self.assertTrue((host.autodirs[0]/path.name).exists())
        with self.assertRaises(ValueError):
            host.add_startup(path)

    def test_cache(self):
        folder = self.root / "thumbnails/large"
        folder.mkdir(parents=True)
        for name in ("old","changed","fresh"):
            path = folder/name
            path.write_text("test")
            if name != "fresh":
                os.utime(path,(1,1))
        (folder/"link").symlink_to(self.root)
        (folder/"alias").symlink_to(folder/"old")
        selected,errors = host.cached_files("Thumbnail previews",30)
        self.assertEqual(errors,0)
        self.assertEqual(len(selected),2)
        (folder/"changed").write_text("different")
        os.utime(folder/"changed",(1,1))
        (folder/"later").write_text("late")
        os.utime(folder/"later",(1,1))
        deleted,_ = host.cached_files("Thumbnail previews",30,selected)
        self.assertEqual(list(deleted),["thumbnails/large/old"])
        for name in ("changed","fresh","later"):
            self.assertTrue((folder/name).exists())

    def test_linked_folder(self):
        outside = self.root/"outside"
        outside.mkdir()
        (outside/"wheels").mkdir()
        f = outside/"wheels/safe"
        f.write_text("test")
        os.utime(f,(1,1))
        (self.root/"pip").symlink_to(outside)
        self.assertFalse(host.cached_files("pip wheels",7)[0])

    def test_names(self):
        for name in ("--all","*","x;id","a b"):
            with self.assertRaises(ValueError):
                host.remove_command(name,"apt")
        self.assertEqual(host.remove_command("libc6:amd64","apt"),["sudo","apt","remove","libc6:amd64"])

    def test_packages(self):
        for cmd,manager,out in [("pacman","pacman","foo 1.0"),("rpm","dnf","foo 1.0"),
                               ("dpkg-query","apt","config-files bar 1\ninstalled foo 1.0")]:
            with patch("shutil.which",side_effect=lambda name:name==cmd),patch.object(host,"run",return_value=out):
                self.assertEqual(host.packages(),([("foo","1.0",manager)],[]))
        with patch("shutil.which",side_effect=lambda name:name=="flatpak"),patch.object(host,"run",side_effect=["org.demo.App/x86_64/stable\t2.0",""]):
            self.assertEqual(host.packages()[0],[("org.demo.App/x86_64/stable","2.0","flatpak user")])

    def test_theme(self):
        with patch.object(host,"run") as call:
            host.setting("/Net/ThemeName","Example")
            call.assert_called_once_with("xfconf-query","-c","xsettings","-p","/Net/ThemeName","-n","-t","string","-s","Example")


class Desktop(unittest.TestCase):
    def wait(self):
        limit = time.monotonic()+5
        while any(page.jobs for page in self.w.pages):
            self.app.processEvents()
            time.sleep(.005)
            self.assertLess(time.monotonic(),limit)
        self.app.processEvents()

    def test_window(self):
        self.app = p.W.QApplication.instance() or p.application()
        with tempfile.TemporaryDirectory() as temp, patch.multiple(host,cache=Path(temp),desktops=["XFCE"]), patch.object(host,"setting",return_value="Adwaita"):
            self.w = p.Penguin()
            self.w.show()
            overview,apps,startup,cleanup,appearance = self.w.pages
            overview.toggle()
            self.wait()
            for i,b in enumerate(self.w.buttons):
                b.click()
                self.app.processEvents()
                self.assertEqual(self.w.stack.currentIndex(),i)
            self.w.select(1)
            with patch.object(host,"packages",return_value=([("foo","2","pacman"),("bar","1","apt")],[])):
                apps.mode.setCurrentIndex(1)
                self.wait()
                self.assertEqual(apps.grid.topLevelItemCount(),2)
                apps.search.setText("foo")
                self.assertEqual(apps.grid.topLevelItemCount(),1)
                apps.grid.setCurrentItem(apps.grid.topLevelItem(0))
                apps.copy.click()
                self.assertEqual(self.app.clipboard().text(),"sudo pacman -R foo")
            self.w.select(3)
            f = Path(temp)/"thumbnails/normal/a"
            f.parent.mkdir(parents=True)
            f.write_text("x")
            os.utime(f,(1,1))
            cleanup.scan.click()
            self.wait()
            self.assertEqual(cleanup.grid.topLevelItemCount(),len(host.buckets))
            self.assertFalse(cleanup.clean.isEnabled())
            cleanup.grid.topLevelItem(0).setCheckState(0,p.C.Qt.Checked)
            self.assertTrue(cleanup.clean.isEnabled())
            with patch.object(cleanup,"ask",return_value=False):
                cleanup.clean.click()
            self.assertTrue(f.exists())
            with patch.object(cleanup,"ask",return_value=True):
                cleanup.clean.click()
                self.wait()
            self.assertFalse(f.exists())
            self.w.close()
