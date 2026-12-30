import os
import platform
import shlex
import shutil
import subprocess
import sys
import time
import linux as host
from ui import C,G,W,Page,Chart,box,row,panel,label,button,table,entry,icon,logo,style,mint,blue,paths


class Overview(Page):
    def __init__(self):
        super().__init__("Overview", f"{host.distro()}    /    {host.desktop}    /    {platform.release()}")
        self.uptime = label()
        self.top.layout().addWidget(self.uptime)
        self.cpu, self.ram = label("…","value"), label("…","value")
        self.ram_info = label()
        self.chart = Chart()
        self.pause = button("Pause", self.toggle)
        cpu = label("●  CPU", "strong")
        ram = label("●  Memory", "strong")
        cpu.setStyleSheet("color:"+mint)
        ram.setStyleSheet("color:"+blue)
        graph = panel(row(cpu, self.cpu, label("    "), ram, self.ram, self.ram_info, None, self.pause),
                      self.chart, row(label("60 seconds ago"), None, label("Now")))
        self.add(graph, 2)
        self.disk = label("","value")
        self.free = label()
        self.bar = W.QProgressBar()
        self.bar.setTextVisible(False)
        disk = panel(label("Home drive","strong"), self.disk, self.bar, self.free)
        self.rx = label("","value")
        self.tx = label()
        net = panel(label("Network","strong"), self.rx, self.tx, label("All interfaces except loopback"))
        self.add(row((disk,1),(net,1)))
        self.temp = label("", "strong")
        self.temp_info = label("",wrap=True)
        self.more = button("All sensors", self.show_sensors)
        self.add(panel(row(label("Temperature","strong"), None, self.temp, self.more), self.temp_info))
        self.prev, self.net, self.start = host.cpu(), host.network(), time.monotonic()
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.temps = []
        self.last_read = 0
        self.tick()

    def toggle(self):
        if self.timer.isActive():
            self.timer.stop()
            self.pause.setText("Resume")
        else:
            self.chart.points.clear()
            self.timer.start()
            self.pause.setText("Pause")
            self.tick()

    def tick(self):
        ticks = host.cpu()
        percent = host.utilization(self.prev,ticks)
        self.prev = ticks
        used, total = host.memory()
        self.cpu.setText(f"{percent:.0f}%")
        self.ram.setText(f"{100*used/total:.0f}%")
        self.ram_info.setText(f"{host.size(used)} / {host.size(total)}")
        self.chart.push(percent, 100*used/total)
        now, net = time.monotonic(), host.network()
        rx, tx = [host.size(max(0,a-b)/max(.01, now-self.start)) for a,b in zip(net,self.net)]
        self.net, self.start = net, now
        self.rx.setText("↓ " + rx + "/s")
        self.tx.setText("↑ " + tx + "/s")
        t,u,f = shutil.disk_usage(host.home)
        self.disk.setText(host.size(f) + " free")
        self.bar.setValue(round(100*u/t) if t else 0)
        self.free.setText(f"{host.size(u)} used of {host.size(t)}")
        minutes = int(float(host.read("/proc/uptime").split()[0]))//60
        self.uptime.setText(f"Up {minutes//60}h {minutes%60:02}m")
        if not self.jobs and (len(self.chart.points) == 1 or time.monotonic() - self.last_read >= 3):
            self.last_read = time.monotonic()
            self.background(host.sensors,self.thermal)

    def thermal(self, values):
        self.temps = values
        self.more.setVisible(bool(values))
        if values:
            name,temp = max(values,key=lambda v:v[1])
            self.temp.setText(f"{temp:.1f} °C")
            self.temp_info.setText("Warmest sensor    /    "+name)
        else:
            self.temp.setText("Unavailable")
            self.temp_info.setText("No readable temperature sensors in /sys.")

    def show_sensors(self):
        dlg = W.QDialog(self)
        dlg.setWindowTitle("Temperatures")
        dlg.resize(480,380)
        grid = table("Sensor","Reading")
        W.QVBoxLayout(dlg).addWidget(grid)
        for name,value in self.temps:
            entry(grid,[name,f"{value:.1f} °C"],None)
        dlg.exec() if hasattr(dlg,"exec") else dlg.exec_()


class Applications(Page):
    def __init__(self):
        super().__init__("Applications","Open a desktop app or manage installed packages.")
        self.mode = W.QComboBox()
        self.mode.addItems(["Desktop apps","Packages"])
        self.search = W.QLineEdit()
        self.search.setPlaceholderText("Search by name…")
        self.search.setClearButtonEnabled(True)
        self.refresh = button("Refresh",self.load)
        self.add(row((self.search,1),self.mode,self.refresh))
        self.grid = table("Application","Source")
        self.add(self.grid,1)
        self.count = label()
        self.open = button("Launch", self.launch, "primary")
        self.startup = button("Add to startup",self.auto)
        self.copy = button("Copy removal command",lambda:self.remove(True))
        self.remove_btn = button("Review removal",lambda:self.remove(False),"danger")
        self.add(row(self.count,None,self.copy,self.remove_btn,self.startup,self.open))
        self.grid.itemSelectionChanged.connect(self.selection)
        self.grid.itemDoubleClicked.connect(lambda *_: self.launch() if not self.mode.currentIndex() else None)
        self.mode.currentIndexChanged.connect(self.load)
        self.search.textChanged.connect(self.filter)
        self.rows = []
        self.load()

    def load(self):
        self.grid.clear()
        pkg = bool(self.mode.currentIndex())
        self.rows = []
        self.grid.setColumnCount(3 if pkg else 2)
        self.grid.setHeaderLabels(["Package","Version","Source"] if pkg else ["Application","Launcher"])
        self.grid.setColumnWidth(1,180 if pkg else 230)
        if pkg:
            self.grid.setColumnWidth(2,135)
        self.selection()
        self.count.setText("Loading…")
        if pkg:
            self.note.setText("Includes system libraries. Check the full transaction in your terminal before confirming.")
            self.background(host.packages,self.loaded,[self.refresh,self.mode])
        else:
            self.note.setText("Select an app to launch it or have it start when you sign in.")
            folders = [p/"applications" for p in host.datadirs]
            self.rows = sorted([(info.get("Name",p.stem),p.name,p) for p,info in host.entries(folders)
                                if host.enabled(info) and info.get("NoDisplay","").lower() != "true"],key=lambda r:r[0].lower())
            self.filter()

    def loaded(self,result):
        self.rows, errors = result
        if errors:
            self.note.setText("Could not read all packages. "+errors[0][:150])
        elif not self.rows:
            self.note.setText("No installed packages found via pacman, dpkg, rpm or Flatpak.")
        self.filter()

    def filter(self):
        self.grid.clear()
        query = self.search.text().strip().casefold()
        pkg = self.mode.currentIndex()
        for r in self.rows:
            fields = list(r if pkg else r[:2])
            if query not in " ".join(fields).casefold():
                continue
            item = entry(self.grid,fields,r)
            if not pkg:
                item.setIcon(0,G.QIcon.fromTheme(host.fields(host.read(r[2])).get("Icon","")))
        self.count.setText(f"{self.grid.topLevelItemCount():,} entries")
        self.selection()

    def selection(self):
        for b in (self.open,self.startup,self.copy,self.remove_btn):
            b.setVisible(bool(self.mode.currentIndex()) == (b in (self.copy,self.remove_btn)))
            b.setEnabled(bool(self.grid.selectedItems()))

    def launch(self):
        item = self.grid.currentItem()
        if item and not self.mode.currentIndex():
            path = item.payload[2]
            self.background(lambda: host.run("gio","launch",str(path)),lambda _:None)

    def auto(self):
        name, _, path = self.grid.currentItem().payload
        if self.ask("Startup", f"Run {name} when you sign in?\n\n{path}", "Add to startup"):
            try:
                host.add_startup(path)
                self.note.setText(f"{name} added. Use Startup to turn it off.")
            except Exception as e:
                self.error(e)

    def remove(self,copy):
        name,_,source = self.grid.currentItem().payload
        try:
            cmd = host.remove_command(name,source)
            if copy:
                W.QApplication.clipboard().setText(shlex.join(cmd))
                self.count.setText("Command copied")
            elif self.ask("Review removal",shlex.join(cmd)+"\n\nOther packages may also be removed. Check the list before accepting. Refresh this page afterwards.","Run in terminal"):
                host.terminal(cmd)
        except Exception as e:
            self.error(e)


class Startup(Page):
    def __init__(self):
        super().__init__("Startup","Changes apply to your next sign-in. System entries use a personal override.")
        self.top.layout().addWidget(button("Refresh",self.load))
        self.grid = table("Login item","Location","Status")
        self.add(self.grid,1)
        self.detail = label("",wrap=True)
        self.action = button("Enable",self.toggle,"primary")
        self.add(row((self.detail,1),self.action))
        self.grid.itemSelectionChanged.connect(self.selection)
        self.load()

    def load(self):
        self.grid.clear()
        for path,info in host.entries(host.autodirs):
            local = path.parent == host.autodirs[0]
            enabled = host.enabled(info)
            item = entry(self.grid,[info.get("Name",path.stem),"Personal" if local else "System",
                                    "Enabled" if enabled else "Disabled"],(path,info))
            item.setForeground(2,G.QColor(mint if enabled else "#909ba9"))
        self.selection()

    def selection(self):
        selection = self.grid.selectedItems()
        self.action.setEnabled(bool(selection))
        if selection:
            path, info = selection[0].payload
            self.detail.setText(path.name+"\n"+info["Exec"][:85])
            self.detail.setToolTip(str(path)+"\n"+info["Exec"])
            self.action.setText("Disable" if host.enabled(info) else "Enable")
        else:
            self.detail.setText("Add a desktop app from Applications." if not self.grid.topLevelItemCount() else "Choose a login item.")

    def toggle(self):
        path,info = self.grid.currentItem().payload
        action = self.action.text()
        if self.ask("Startup", f"{action} {info.get('Name',path.stem)} at sign-in?\n\n{info['Exec']}",action):
            try:
                host.toggle(path,not host.enabled(info))
                self.load()
            except Exception as e:
                self.error(e)


class Cleanup(Page):
    def __init__(self):
        super().__init__("Cleanup",f"Only selected caches under {host.cache} are affected. Close apps that use them first.")
        self.age = W.QComboBox()
        self.age.addItems(["7 days","30 days","90 days"])
        self.age.setCurrentIndex(1)
        self.scan = button("Scan",self.preview,"primary")
        self.add(row(label("Last modified over","strong"), self.age,label("ago"),None,self.scan))
        self.grid = table("Cache","Files","Size")
        self.add(self.grid,1)
        self.note2 = label("Run a scan to see what can be removed.",wrap=True)
        self.clean = button("Delete selected",self.delete,"danger")
        self.add(row((self.note2,1),self.clean))
        self.age.currentIndexChanged.connect(self.reset)
        self.grid.itemChanged.connect(self.update_totals)
        self.reset()

    def reset(self):
        self.grid.clear()
        self.clean.setEnabled(False)
        self.note2.setText("Run a scan to see what can be removed.")

    def preview(self):
        self.reset()
        days = int(self.age.currentText().split()[0])
        self.note2.setText("Scanning…")
        self.background(lambda:{g:host.cached_files(g,days) for g in host.buckets},self.show_scan,[self.scan,self.age])

    def show_scan(self,results):
        self.skipped = 0
        for group,(files,errors) in results.items():
            n = sum(v[-1] for v in files.values())
            item = entry(self.grid,[group,str(len(files)),host.size(n)],(group,files,n))
            item.setToolTip(0,"\n".join(host.buckets[group]))
            item.setCheckState(0,C.Qt.Unchecked)
            item.setDisabled(not files)
            self.skipped += errors
        self.update_totals()

    def checked(self):
        items = [self.grid.topLevelItem(i) for i in range(self.grid.topLevelItemCount())]
        return [i.payload for i in items if i.checkState(0)==C.Qt.Checked]

    def update_totals(self):
        selected = self.checked()
        self.clean.setEnabled(bool(selected))
        amount = host.size(sum(n for _,_,n in selected))
        self.note2.setText(f"{amount} selected   ·   {self.skipped} skipped during scan")

    def delete(self):
        chosen = self.checked()
        days = int(self.age.currentText().split()[0])
        count = sum(len(f) for _,f,_ in chosen)
        summary = "\n".join(g+"   "+host.size(n) for g,_,n in chosen)
        if not self.ask("Clear cache",f"Permanently delete {count} files older than {days} days?\n\n{summary}\n\nApps may need to download or rebuild them.","Delete"):
            return
        self.reset()
        self.note2.setText("Removing selected files…")
        def clean():
            return sum(len(host.cached_files(g,days,f)[0]) for g,f,_ in chosen)
        def done(n):
            self.note2.setText(f"Deleted {n} files. Skipped {count-n} changed or inaccessible files.")
        self.background(clean,done,[self.scan,self.age])


class Appearance(Page):
    def __init__(self):
        super().__init__("Appearance",f"Installed themes for {host.desktop}. Some apps need to be reopened to show changes.")
        self.controls = {}
        for title,(key,folder,marker) in host.appearance().items():
            options = W.QComboBox()
            options.setMinimumWidth(255)
            options.addItems(host.themes(folder,marker))
            try:
                current = host.setting(key)
            except Exception:
                current = ""
            if options.findText(current)<0:
                options.insertItem(0,current or "Keep current")
            options.setCurrentText(current or "Keep current")
            self.controls[key] = (title,options,options.currentText())
            self.add(panel(row(label(title,"strong"),None,options)))
        self.apply = button("Apply changes",self.save,"primary")
        if self.controls:
            self.add(row(None,self.apply))
        else:
            self.note.setText("Direct theme controls are available on XFCE and GNOME.")
        self.add(panel(row(label("Desktop settings","strong"),None,button("Open settings", self.settings))))
        self.layout_main.addStretch()

    def save(self):
        changes = [(k,t,o.currentText()) for k,(t,o,orig) in self.controls.items()
                   if o.currentText()!=orig and o.currentText()!="Keep current"]
        if not changes:
            self.note.setText("No changes to apply.")
            return
        if self.ask("Apply changes","\n".join(t+" → "+v for _,t,v in changes),"Apply"):
            for key,title,value in changes:
                try:
                    host.setting(key,value)
                    options = self.controls[key][1]
                    self.controls[key] = (title,options,value)
                    if options.itemText(0)=="Keep current":
                        options.removeItem(0)
                except Exception as e:
                    self.error(e)
                    return
            self.note.setText("Saved. Some apps need to be reopened to show changes.")

    def settings(self):
        choices = {"XFCE":"xfce4-appearance-settings","KDE":"systemsettings","GNOME":"gnome-control-center",
                   "CINNAMON":"cinnamon-settings","X-CINNAMON":"cinnamon-settings","MATE":"mate-appearance-properties",
                   "LXQT":"lxqt-config-appearance"}
        for d in host.desktops:
            if d in choices and shutil.which(choices[d]):
                subprocess.Popen([choices[d]])
                return
        self.error("Couldn’t find the settings app for this desktop.")


class Penguin(W.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Penguin")
        self.setWindowIcon(G.QIcon(logo))
        self.resize(1020,710)
        self.setMinimumSize(820,610)
        nav = box(name="bar",padding=14,gap=5)
        nav.setFixedWidth(202)
        sidebar = nav.layout()
        brand = label()
        brand.setPixmap(G.QIcon(logo).pixmap(45,45))
        sidebar.addSpacing(9)
        sidebar.addWidget(row(brand,label("Penguin","brand"),None))
        sidebar.addSpacing(27)
        self.stack = W.QStackedWidget()
        self.buttons = []
        self.pages = [Overview(),Applications(),Startup(),Cleanup(),Appearance()]
        for i,name in enumerate(paths):
            if i in (0,3):
                sidebar.addWidget(label("   "+("SYSTEM" if i==0 else "TOOLS"),"section"))
                sidebar.addSpacing(3)
            b = button("  "+name,lambda i=i:self.select(i),"nav")
            b.setIconSize(C.QSize(19,19))
            b.setCheckable(True)
            sidebar.addWidget(b)
            if i==2:
                sidebar.addSpacing(20)
            self.buttons.append(b)
            self.stack.addWidget(self.pages[i])
        sidebar.addStretch()
        sidebar.addWidget(label("   Penguin  0.1.0"))
        sidebar.addSpacing(4)
        content = box(padding=26)
        content.layout().addWidget(self.stack)
        root = row(nav,(content,1))
        root.layout().setSpacing(0)
        self.setCentralWidget(root)
        self.select(0)

    def select(self,i):
        for index,b in enumerate(self.buttons):
            b.setChecked(i==index)
            b.setIcon(icon(list(paths)[index],i==index))
        if i==2:
            self.pages[i].load()
        self.stack.setCurrentIndex(i)

    def closeEvent(self,event):
        if any(page.jobs for page in self.pages):
            event.ignore()
            self.pages[0].timer.stop()
            self.setEnabled(False)
            C.QTimer.singleShot(100,self.close)
        else:
            event.accept()


def application():
    app = W.QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("Penguin")
    font = G.QFont("Inter")
    font.setStyleHint(G.QFont.SansSerif)
    app.setFont(font)
    app.setStyleSheet(style)
    return app


if __name__=="__main__":
    if os.getuid()==0:
        sys.exit("Run Penguin as your desktop user.")
    app = application()
    window = Penguin()
    window.show()
    sys.exit(app.exec() if hasattr(app,"exec") else app.exec_())
