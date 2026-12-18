import sys, math, subprocess, threading, html, logging
from pathlib import Path
import os, re, time, json
from datetime import datetime
import psutil, win32con, win32gui, win32process
import pythoncom
from win32com.propsys import propsys, pscon
from PySide6.QtCore import Qt, QRect, QRectF, QPoint, QPointF, QTimer, QObject, Signal, QFileInfo, QSize
from PySide6.QtGui import QPainter, QFont, QColor, QPen, QIcon, QPixmap, QFontMetrics
from PySide6.QtWidgets import (QApplication, QWidget, QFileIconProvider, QSystemTrayIcon,
                              QMenu, QToolTip)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from feeds import Store, Note, NAMES, UUID, Claude, gpt, antigravity
import alerts, base64
import agent_icons, win32api, struct
from desktop_feeds import hermes, HERMES_DB, HERMES_ID, zcode, Kimi, sidebar_title
from preferences import Preferences
from receipts import Receipts
from questions import Questions, PREFIX as QUESTION_PREFIX
from languages import APP_NAMES, language, translate

BASE=Path(__file__).resolve().parent
LOCAL=Path(os.environ['LOCALAPPDATA'])
DIR=LOCAL/'AgentInbox'
DATA=DIR/'inbox.sqlite'
PREF=DIR/'settings.json'
AGEXE=LOCAL/'Programs/antigravity/Antigravity.exe'
POWERSHELL=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
AUMIDS=['OpenAI.Codex_2p2nqsd0c76g0!App',None,'Claude_pzs8sxrjxfjjc!Claude']
COLORS=['#52ddba','#81baff','#ffa784','#baafff','#6eddf1','#f3c66d']
PROGS=Path(os.environ['ProgramFiles'])
DESKTOP_APPS={
    3: (PROGS/'ZCode/ZCode.exe',LOCAL/'Programs/ZCode/ZCode.exe'),
    4: (LOCAL/'Programs/kimi-desktop/Kimi.exe',PROGS/'Kimi/Kimi.exe'),
}

def installed(a):
    return next((p for p in DESKTOP_APPS[a] if p.is_file()),None)
FG='#f1f4fb'
SUB='#a6b1c4'
MUTED='#919fb6'
WIDTH=378
TOP=56
RH=54
HEAD=44

def paths():
    files=[None,AGEXE,None,installed(3),installed(4),None]
    for p in psutil.process_iter(['exe','name']):
        path=p.info['exe'] or ''
        if 'windowsapps' not in path.lower():continue
        if 'openai.codex_' in path.lower() and path.lower().endswith('chatgpt.exe'):files[0]=Path(path)
        if 'nousresearchinc.hermesagent_' in path.lower() and path.lower().endswith('hermes agent.exe'):files[5]=Path(path)
        if 'claude_' in path.lower() and path.lower().endswith('claude.exe'): files[2]=Path(path)
    # Keep the icon available even if the Store app hasn't started yet.
    if any(files[i] is None for i in (0,2,5)):
        import winreg
        packages={0:('OpenAI.Codex_','ChatGPT.exe'), 2:('Claude_','Claude.exe'),
                  5:('NousResearchInc.HermesAgent_','Hermes Agent.exe')}
        key=r'Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages'
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key) as root:
                for n in range(winreg.QueryInfoKey(root)[0]):
                    name=winreg.EnumKey(root,n)
                    for i,(prefix,exe) in packages.items():
                        if files[i] is not None or not name.startswith(prefix):continue
                        try:
                            with winreg.OpenKey(root,name) as package:
                                path=Path(winreg.QueryValueEx(package,'PackageRootFolder')[0])/'app'/exe
                                if path.is_file():files[i]=path
                        except OSError:continue
        except OSError:pass
    return files

def snapshot_icon(source):
    """Keep real pixels, not a lazy shell icon tied to a versioned EXE path."""
    if source.isNull():return QIcon()
    for size in (48,32,16):
        pix=source.pixmap(QSize(size,size),1.0)
        if pix.isNull():continue
        sample=pix.toImage().scaled(16,16,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
        if not any(sample.pixelColor(x,y).alpha()>16 for y in range(16) for x in range(16)):
            continue
        owned=pix.copy()
        owned.setDevicePixelRatio(1.0)
        return QIcon(owned)
    return QIcon()


def saved_icon(path):
    return snapshot_icon(QIcon(str(path))) if path.is_file() else QIcon()

def valid_icon(path):
    return not saved_icon(path).isNull()

def foreground(a):
    if a==5:
        os.startfile(r'shell:AppsFolder\NousResearchInc.HermesAgent_sznbd6dv1j3v4!HermesBundled')
        return
    found=[]
    def enum(h,unused):
        if not win32gui.IsWindowVisible(h) or not win32gui.GetWindowText(h): return True
        try:
            p=psutil.Process(win32process.GetWindowThreadProcessId(h)[1])
            if p.name().lower()==['chatgpt.exe','antigravity.exe','claude.exe','zcode.exe','kimi.exe'][a]:
                if a==1 and Path(p.exe())!=AGEXE: return True
                if a in DESKTOP_APPS and Path(p.exe()) not in DESKTOP_APPS[a]: return True
                x,y,r,b=win32gui.GetWindowRect(h)
                found.append(((r-x)*(b-y),h))
        except (psutil.Error,OSError): pass
        return True
    win32gui.EnumWindows(enum,None)
    if found:
        h=max(found)[1]
        if win32gui.IsIconic(h):win32gui.ShowWindow(h,9)
        try:win32gui.SetForegroundWindow(h)
        except Exception: win32gui.FlashWindow(h,True)
    elif a in DESKTOP_APPS:
        executable=installed(a)
        if not executable: raise FileNotFoundError()
        os.startfile(str(executable))
    elif a==1:os.startfile(str(AGEXE))
    else:os.startfile('shell:AppsFolder\\'+AUMIDS[a])

def uri_for(n):
    if n.app==5 and re.fullmatch(HERMES_ID,n.target):return 'hermes://open/'+n.target
    if n.app==0 and re.fullmatch(UUID,n.target):return 'codex://threads/'+n.target
    if n.app==2 and re.fullmatch('local_'+UUID,n.target):return 'claude://claude.ai/epitaxy/'+n.target

class Monitor(QObject):
    scanned=Signal(int,bool,str)
    result=Signal(str)
    def run(self):
        start=time.time()
        db=Store(DATA)
        receipts=Receipts()
        questions=Questions()
        sources=[gpt,antigravity,Claude().scan,zcode,Kimi().scan,hermes]
        previous=[None]*len(NAMES)
        while not self.stop.is_set():
            for a,source in enumerate(sources):
                changed=False
                error=''
                try:
                    changed=db.collect(a,source,start)
                    if self.sync_reads:
                        changed=receipts.sync(db,a) or changed
                except Exception as e:
                    error=type(e).__name__
                    if error!=previous[a]:logging.warning('Source %s: %s',a,error)
                if a==0:
                    try:
                        changed=questions.poll(db,self.sync_reads) or changed
                    except Exception as e:
                        logging.warning('GPT question check: %s',type(e).__name__)
                if changed or error!=previous[a]:self.scanned.emit(a,changed,error)
                previous[a]=error
            self.stop.wait(2.5)
        db.c.close()

    def jump(self,n):
        try:
            uri=uri_for(n)
            if uri:
                try:
                    os.startfile(uri)
                    return
                except OSError:pass
            foreground(n.app)
            if not n.target:return
            if n.app in DESKTOP_APPS:
                title=sidebar_title(n)
                if title:
                    r=subprocess.run([str(POWERSHELL),'-NoProfile','-NonInteractive','-File',
                        str(BASE/'sidebar.ps1'),'-App',NAMES[n.app]],timeout=10,
                        input=base64.b64encode(title.encode('utf8'))+b'\n',
                        creationflags=subprocess.CREATE_NO_WINDOW)
                    if r.returncode==0:return
            if n.app==1 and re.fullmatch(UUID,n.target):
                r=subprocess.run([str(POWERSHELL),'-NoProfile','-NonInteractive','-File',
                    str(BASE/'antigravity.ps1'),'-Id',n.target],timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
                if r.returncode==0:return
            self.result.emit('已尝试打开应用，请按标题查找对话')
        except Exception:
            self.result.emit('未能定位对话，可右键复制标题')

def color(value,alpha=1):
    c=QColor(value)
    c.setAlphaF(max(0,min(1,alpha)))
    return c

def font(size,heavy=False):
    f=QFont('Microsoft YaHei UI')
    f.setPixelSize(size)
    if heavy:f.setWeight(QFont.Weight.DemiBold)
    return f

def tray_icon(num):
    pix=QPixmap(64,64)
    pix.fill(Qt.transparent)
    p=QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor('#192333'))
    p.drawRoundedRect(1,1,62,62,16,16)
    for i in range(3):
        p.setBrush(QColor(COLORS[i]))
        p.drawRoundedRect(13,15+i*13,38-i*6,7,3.5,3.5)
    if num:
        p.setBrush(QColor('#ff746f'))
        p.drawEllipse(42,0,22,22)
    p.end()
    return QIcon(pix)

def maintain_topmost(hwnd):
    """A player entering fullscreen can move above an already topmost tool."""
    try:
        if not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd):
            return
        style=win32gui.GetWindowLong(hwnd,win32con.GWL_EXSTYLE)
        if style & win32con.WS_EX_TOPMOST:
            # Sample inside the painted panel, away from its transparent corners.
            x,y,r,b=win32gui.GetWindowRect(hwnd)
            for point in [((x+r)//2,(y+b)//2),((x+r)//2,y+20),((x+r)//2,b-20)]:
                hit=win32gui.WindowFromPoint(point)
                if not hit or hit==hwnd:continue
                root=win32gui.GetAncestor(hit,win32con.GA_ROOT)
                if not root or win32process.GetWindowThreadProcessId(root)[1]==os.getpid():continue
                if win32gui.GetClassName(root) in ('#32768','tooltips_class32','Shell_TrayWnd',
                                                   'Shell_SecondaryTrayWnd','Progman','WorkerW'):continue
                if root==win32gui.GetForegroundWindow() or (
                        win32gui.GetWindowLong(root,win32con.GWL_EXSTYLE) & win32con.WS_EX_TOPMOST):
                    break
            else:
                return
        flags=(win32con.SWP_NOACTIVATE|win32con.SWP_NOMOVE|win32con.SWP_NOSIZE|
               win32con.SWP_NOOWNERZORDER)
        win32gui.SetWindowPos(hwnd,win32con.HWND_TOPMOST,0,0,0,0,flags)
    except win32gui.error:
        pass  # The covering window can disappear between calls.


def hermes_taskbar_icon(hwnd, path, restore=False):
    """Explorer groups Store apps by identity, independently of WM_SETICON."""
    store=propsys.SHGetPropertyStoreForWindow(hwnd,propsys.IID_IPropertyStore)
    command=r'"{}" shell:AppsFolder\NousResearchInc.HermesAgent_sznbd6dv1j3v4!HermesBundled'.format(
        Path(os.environ['SystemRoot'])/'explorer.exe')
    # Set the ID last so the shell sees the relaunch metadata when it regroups.
    values=[
        (pscon.PKEY_AppUserModel_RelaunchIconResource,str(path)+',0'),
        (pscon.PKEY_AppUserModel_RelaunchCommand,command),
        (pscon.PKEY_AppUserModel_RelaunchDisplayNameResource,'Hermes Agent'),
        (pscon.PKEY_AppUserModel_ID,'AgentInbox.Hermes.CustomIcon'),
    ]
    current=[store.GetValue(key).GetValue() for key,_ in values]
    empty=propsys.PROPVARIANTType(None,pythoncom.VT_EMPTY)
    if restore:
        if current[-1]==values[-1][1]:
            for (key,value),actual in reversed(list(zip(values,current))):
                if actual==value:store.SetValue(key,empty)
        return
    # Do not replace another program's explicit window identity or relaunch data.
    if any(v is not None for v in current) or store.GetValue(pscon.PKEY_AppUserModel_PreventPinning).GetValue():
        return
    written=[]
    try:
        for key,value in values:
            store.SetValue(key,propsys.PROPVARIANTType(value))
            written.append(key)
    except pythoncom.com_error:
        for key in reversed(written):store.SetValue(key,empty)
        raise


class HermesWindowIcon:
    """Use an optional local icon on Hermes windows without modifying the package."""
    def __init__(self, path):
        self.path=path
        self.handles={kind:win32gui.LoadImage(0,str(path),win32con.IMAGE_ICON,size,size,
                                             win32con.LR_LOADFROMFILE)
                      for kind,size in ((win32con.ICON_SMALL,16),(win32con.ICON_BIG,48))}
        self.original={}
    def sync(self, restore=False):
        live={}
        def visit(hwnd,_):
            try:
                if win32gui.GetClassName(hwnd)!='Chrome_WidgetWin_1':return True
                pid=win32process.GetWindowThreadProcessId(hwnd)[1]
                if not restore and not win32gui.IsWindowVisible(hwnd):
                    if (pid,hwnd) in self.original:live[pid,hwnd]=self.original[pid,hwnd]
                    return True
                if restore and (pid,hwnd) not in self.original:return True
                exe=psutil.Process(pid).exe().lower()
                if '\\windowsapps\\nousresearchinc.hermesagent_' not in exe or not exe.endswith('\\app\\hermes agent.exe'):
                    return True
                old=live[pid,hwnd]=self.original.get((pid,hwnd),{})
                for kind,icon in self.handles.items():
                    current=win32gui.SendMessageTimeout(hwnd,win32con.WM_GETICON,kind,0,
                                                        win32con.SMTO_ABORTIFHUNG,150)[1]
                    if restore:
                        if current!=icon or kind not in old:continue
                        icon=old[kind]
                    elif current==icon:continue
                    else:old[kind]=current
                    win32gui.SendMessageTimeout(hwnd,win32con.WM_SETICON,kind,icon,
                                                win32con.SMTO_ABORTIFHUNG,150)
                if not win32gui.GetWindow(hwnd,win32con.GW_OWNER):
                    hermes_taskbar_icon(hwnd,self.path,restore)
            except (OSError,psutil.Error,win32gui.error,pythoncom.com_error):
                pass
            return True
        win32gui.EnumWindows(visit,None)
        self.original=live


class Panel(QWidget):
    def __init__(self,db,watch):
        # Use a Windows tool window so only the tray icon represents the panel.
        super().__init__(None,Qt.FramelessWindowHint|Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.db=db
        self.watch=watch
        self.started=time.time()
        self.player=alerts.Player(watch.result.emit)
        self.prefs={}
        if PREF.exists():
            try:self.prefs=json.loads(PREF.read_text('utf8'))
            except Exception:pass
        self.language=language(self.prefs.get('language'))
        self.sound,self.tones,self.volume=alerts.read_options(self.prefs)
        self.watch.sync_reads=self.prefs.get('sync_reads',True) is not False
        shown=self.prefs.get('visible',NAMES)
        prior=self.prefs.get('tones')
        if (isinstance(shown,list) and shown and isinstance(prior,list) and len(prior)==5
                and HERMES_DB.is_file() and 'Hermes' not in shown):
            shown=shown+['Hermes']
        self.visible_ids=[a for a,name in enumerate(NAMES) if not isinstance(shown,list) or name in shown]
        self.pinned=self.prefs.get('pinned',True)
        self.compact=self.prefs.get('compact',False)
        self.rows=self.prefs.get('rows',3)
        self.setWindowFlag(Qt.WindowStaysOnTopHint,self.pinned)
        self.items=[db.items(a) for a in range(len(NAMES))]
        self.errors=['连接中']*len(NAMES)
        self.offsets=[0]*len(NAMES)
        self.hits=[]
        self.hover=self.pressed=self.drag=None
        self.status=''
        self.clock=QTimer(self)
        self.clock.timeout.connect(self.update)
        self.pin_check=QTimer(self)
        self.pin_check.timeout.connect(self.check_pin)
        self.fade=QTimer(self)
        self.fade.setSingleShot(True)
        self.fade.timeout.connect(lambda:self.notice(''))
        self.icons=[QIcon() for _ in NAMES]
        self.icon_retry=QTimer(self)
        self.icon_retry.timeout.connect(self.load_missing_icons)
        self.load_missing_icons()
        self.tray=QSystemTrayIcon(self)
        self.setWindowIcon(tray_icon(0))
        self.tray.activated.connect(self.tray_clicked)
        self.menu=QMenu()
        self.show_action=self.menu.addAction('',self.restore)
        self.settings_action=self.menu.addAction('',self.preferences)
        self.quit_action=self.menu.addAction('',QApplication.quit)
        self.retranslate()
        self.tray.setContextMenu(self.menu)
        self.refresh()
        self.tray.show()
        self.resize_panel()
        screen=QApplication.primaryScreen().availableGeometry()
        pos=QPoint(*self.prefs.get('pos',[screen.right()-self.width()-20,screen.bottom()-self.height()-20]))
        if not QApplication.screenAt(pos+QPoint(40,20)):pos=screen.topLeft()+QPoint(40,40)
        self.move(pos)
        self.resize_panel()
        bounds=self.screen().availableGeometry()
        self.move(max(bounds.left(), min(pos.x(),bounds.right()-self.width()+1)),
                  max(bounds.top(), min(pos.y(),bounds.bottom()-self.height()+1)))
        watch.scanned.connect(self.scanned)
        watch.result.connect(self.notice)
    def load_missing_icons(self):
        files=None
        for i,icon in enumerate(self.icons):
            if not icon.isNull():continue
            target=DIR/'icons'/agent_icons.FILES[i]
            self.icons[i]=saved_icon(target)
            if not self.icons[i].isNull():continue
            legacy=DIR/'Hermes.ico'
            if i==5 and valid_icon(legacy):
                self.icons[i]=saved_icon(legacy)
                if not target.exists():
                    try:agent_icons.save_missing(target,legacy.read_bytes(),valid_icon)
                    except OSError:pass
                continue
            if files is None:files=paths()
            path=files[i]
            if not path or not path.is_file():continue
            if not target.exists():
                try:
                    agent_icons.save_missing(target,agent_icons.extract(path),valid_icon,i==5)
                    self.icons[i]=saved_icon(target)
                except (OSError,win32api.error,IndexError,ValueError,struct.error):
                    logging.debug('Icon extraction unavailable for %s',target.name,exc_info=True)
            if self.icons[i].isNull():
                self.icons[i]=snapshot_icon(QFileIconProvider().icon(QFileInfo(str(path))))
        if any(icon.isNull() for icon in self.icons):
            self.icon_retry.start(30000)
        else:
            self.icon_retry.stop()
        self.update()
    def t(self,source,**values):
        return translate(self.language,source,**values)
    def title_for(self,n):
        return n.title or self.t('{app} 对话',app=NAMES[n.app])
    def retranslate(self):
        self.setWindowTitle(APP_NAMES[self.language])
        QApplication.setApplicationName(self.windowTitle())
        self.show_action.setText(self.t('显示Agent通知'))
        self.settings_action.setText(self.t('提醒设置')+'…')
        self.quit_action.setText(self.t('退出'))
        self.hover=None
        self.setToolTip('')
        QToolTip.hideText()
        self.refresh()
    def preferences(self):
        dialog=Preferences(self)
        dialog.exec()
        dialog.deleteLater()
    def save(self):
        tmp=PREF.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(pos=[self.x(),self.y()],compact=self.compact,
              pinned=self.pinned,rows=self.rows,sound=self.sound,tones=self.tones,
              visible=[NAMES[i] for i in self.visible_ids],volume=self.volume,
              sync_reads=self.watch.sync_reads,language=self.language)),encoding='utf8')
        for attempt in range(4):
            try:
                tmp.replace(PREF)
                break
            except PermissionError:
                if attempt == 3: raise
                time.sleep(.025)
    def resize_panel(self):
        count=len(self.visible_ids)
        available=self.screen().availableGeometry().height()-TOP-57
        capacity=(available//max(count,1)-HEAD-6)//RH
        self.display_rows=max(1,min(capacity,self.rows))
        self.block=HEAD+self.display_rows*RH+6
        self.setFixedSize(WIDTH,112 if self.compact or not count else TOP+count*self.block+37)
    def layout_change(self,rows,persist=True):
        old=self.height()
        self.compact=not rows
        if rows:self.rows=rows
        self.resize_panel()
        bound=self.screen().availableGeometry()
        self.move(self.x(),max(bound.top(),min(bound.bottom()-self.height(),self.y()+old-self.height())))
        self.offsets=[0]*len(NAMES)
        if persist:self.save()
        self.update()
    def refresh(self):
        self.counts=[sum(int(n.unread) for n in col) for col in self.items]
        num=sum(self.counts[a] for a in self.visible_ids)
        self.tray.setIcon(tray_icon(num))
        self.tray.setToolTip(self.windowTitle()+' · '+(self.t('{n} 条未读',n=num) if num else self.t('没有未读')))
        self.clock.start(55 if num and self.isVisible() else 15000)
        self.update()
    def scanned(self,a,changed,error):
        self.errors[a]=error
        if changed:
            after=self.db.items(a)
            if self.sound and a in self.visible_ids and alerts.fresh_reply(self.items[a],after,self.started):
                self.player.play(self.tones[a],self.volume)
            if after and (not self.items[a] or self.items[a][0].key!=after[0].key):
                self.offsets[a]=0
            self.items[a]=after
        self.refresh()
    def notice(self,text):
        self.status=text
        if text:self.fade.start(6500)
        self.update()
    def tray_clicked(self,why):
        if why in (QSystemTrayIcon.Trigger,QSystemTrayIcon.DoubleClick):self.restore()
    def restore(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.refresh()
    def closeEvent(self,event):
        event.ignore()
        self.hide()
        self.clock.start(15000)
    def check_pin(self):
        if (self.pinned and self.isVisible() and not self.isMinimized()
                and not QApplication.activePopupWidget() and not QApplication.activeModalWidget()):
            maintain_topmost(int(self.winId()))
    def hideEvent(self,event):
        self.pin_check.stop()
    def showEvent(self,event):
        self.refresh()
        if self.pinned:self.pin_check.start(1000)
    def mark(self,a,key=None):
        self.db.read(a,key)
        self.items[a]=self.db.items(a)
        self.refresh()
    def activate_item(self,a,n,whole=False):
        if n:self.mark(a,None if whole else n.key)
        else:n=Note(a,'','','','',0)
        threading.Thread(target=self.watch.jump,args=(n,),daemon=True).start()


    def paintEvent(self,event):
        p=QPainter(self)
        try:self.paint(p)
        finally:p.end()
    def paint(self,p):
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        self.hits=[]
        def box(x,y,w,h,c,r=8,alpha=1):
            p.setPen(Qt.NoPen)
            p.setBrush(color(c,alpha))
            p.drawRoundedRect(QRectF(x,y,w,h),r,r)
        def label(x,y,w,h,s,c=FG,size=13,b=False,align=Qt.AlignLeft,alpha=1):
            f=font(size,b)
            p.setFont(f)
            p.setPen(color(c,alpha))
            p.drawText(QRect(x,y,w,h),align|Qt.AlignVCenter,QFontMetrics(f).elidedText(s,Qt.ElideRight,w))
        def hit(x,y,w,h,what,tip=''):
            self.hits.append((QRect(x,y,w,h),what,tip))
            return what==self.hover
        def line(x,y,xx,yy,c=SUB):
            p.setPen(QPen(color(c),1.55,Qt.SolidLine,Qt.RoundCap))
            p.drawLine(QPointF(x,y),QPointF(xx,yy))
        w,h=self.width(),self.height()
        box(0,0,w,h,'#394557',17)
        box(1,1,w-2,h-2,'#111823',16)
        for i,c in enumerate(COLORS[:3]):box(19,19+7*i,21-i*4,4,c,2)
        t=self.t
        title=t('Agent通知')
        title_size=15 if self.language=='de' else 17
        title_w=QFontMetrics(font(title_size,True)).horizontalAdvance(title)+2
        label(49,8,title_w,38,title,FG,title_size,True)
        total=sum(self.counts[a] for a in self.visible_ids)
        if total:
            left=49+title_w+8
            badge=t('{n} 未读',n=total)
            size=12 if QFontMetrics(font(12,True)).horizontalAdvance(badge)<=235-left else 11
            if QFontMetrics(font(size,True)).horizontalAdvance(badge)>235-left:
                badge=str(total)
            label(left,10,235-left,36,badge,COLORS[0],size,True)
        for i,(key,tip) in enumerate([('pin','取消置顶' if self.pinned else '置顶'),('fold','展开' if self.compact else '折叠'),('more','显示设置与退出'),('hide','隐藏到系统托盘')]):
            x=250+i*31
            tooltip=t(tip)
            if key=='hide':
                tooltip+='\n'+t('从 ∧ 拖出图标即可常显。重新打开程序也能找回面板。')
            if hit(x-13,12,28,31,key,tooltip):box(x-13,12,28,31,'#2c394b')
            if i==0:
                c=COLORS[0] if self.pinned else SUB
                for a,b,d,e in [(-4,-6,4,-6),(-3,-6,-3,0),(3,-6,3,0),(-3,0,-6,3),(3,0,6,3),(-6,3,6,3),(0,3,0,8)]:
                    line(x+a,27+b,x+d,27+e,c)
            elif i==1:
                d=3 if self.compact else -3
                line(x-5,27-d,x,27+d)
                line(x,27+d,x+5,27-d)
            elif i==2:
                for dx in [-5,0,5]:box(x+dx-1,26,3,3,SUB,1.5)
            else:
                line(x-5,22,x+5,32)
                line(x-5,32,x+5,22)
        blink=(math.sin(time.monotonic()*3.7)+1)/2
        count=len(self.visible_ids)
        if not count:
            hot=hit(12,52,w-24,46,'settings',t('选择要显示的应用'))
            box(12,52,w-24,46,'#283749' if hot else '#1b2432')
            label(15,52,w-30,46,t('所有应用已隐藏  ·  点击选择要显示的应用'),COLORS[0],13,True,Qt.AlignCenter)
            return
        # 360 divides evenly for all one-to-six app layouts at the current width.
        pitch=(w-18)//count
        left=(w-(pitch*count-6))//2
        for slot,a in enumerate(self.visible_ids):
            items=self.items[a]
            c=COLORS[a]
            unread=self.counts[a]
            x=left+slot*pitch if self.compact else 10
            y=TOP+slot*self.block if not self.compact else TOP-4
            width=pitch-6 if self.compact else w-20
            height=48 if self.compact else HEAD
            tip=NAMES[a]+' · '+(t('{n} 条未读',n=unread)+' · ' if unread else '')+t('打开最新通知并将本组标为已读')
            hot=hit(x,y,width,height,('agent',a),tip)
            box(x,y,width,height if self.compact else self.block-6,'#1b2432',11)
            if hot:box(x,y,width,height,'#283749',10)
            if unread:box(x,y,width,height,c,10,.045+.095*blink)
            size=34 if self.compact else 26
            # Kimi's artwork occupies about 80% of its transparent icon canvas.
            if a==4 and not self.icons[a].isNull():size=42 if self.compact else 32
            ix=x+(width-size)//2 if self.compact else x+24-size//2
            iy=y+(height-size)//2
            p.setOpacity(.45+.55*blink if unread else 1)
            if not self.icons[a].isNull():
                if a==0:box(ix,iy,size,size,'#f5f8fa',size*.30)
                self.icons[a].paint(p,QRect(ix,iy,size,size))
            else:
                box(ix,iy,size,size,c,9)
                for j in range(3):box(ix+size/2-8+j*6,iy+size/2-2,4,4,'#122031',2)
            p.setOpacity(1)
            if self.compact:
                if unread:
                    box(x+width-13,y+3,11,11,'#111823',5.5)
                    box(x+width-11,y+5,7,7,c,3.5)
                continue
            label(x+47,y,180,HEAD,NAMES[a],FG,15,True)
            if self.errors[a]:
                label(w-155,y,126,HEAD,t('连接中' if self.errors[a]=='连接中' else '读取异常'),'#ffae80',12,False,Qt.AlignRight)
            elif unread:
                badge=t('{n} 未读',n=unread)
                bw=max(69,QFontMetrics(font(12,True)).horizontalAdvance(badge)+20)
                box(w-26-bw,y+11,bw,22,c,11,.12+.12*blink)
                label(w-26-bw,y+11,bw,22,badge,c,12,True,Qt.AlignCenter)
            elif items:
                label(w-152,y,124,HEAD,t('已读   ·   {n} 条',n=len(items)),MUTED,11,False,Qt.AlignRight)
            else:label(w-98,y,68,HEAD,t('监听中'),c,11,False,Qt.AlignRight)
            if not items:
                label(20,y+HEAD,w-40,self.display_rows*RH,t('等待下一条回答' if not self.errors[a] else '等待连接本地记录'),MUTED,13,False,Qt.AlignCenter)
            off=self.offsets[a]
            if len(items)>self.display_rows:
                area=self.display_rows*RH-12
                thumb=max(12,area*self.display_rows/len(items))
                box(w-15,y+HEAD+6+(area-thumb)*off/(len(items)-self.display_rows),2,thumb,'#53617a',1)
            for j,n in enumerate(items[off:off+self.display_rows]):
                yy=y+HEAD+j*RH
                dt=datetime.fromtimestamp(n.at)
                older='%d.%m. %H:%M' if self.language=='de' else '%m/%d %H:%M'
                date=dt.strftime('%H:%M' if dt.date()==datetime.now().date() else older)
                title=self.title_for(n)
                if a==0 and n.key.startswith(QUESTION_PREFIX):
                    title=t('请选择')+' · '+title
                body=n.body or t('已完成回答')
                tip=html.escape(title)+'<br>'+html.escape(body)+'<br>'+dt.strftime('%Y-%m-%d %H:%M')+' · '+t('右键显示操作')
                selected=hit(16,yy,w-32,RH,('row',a,n.key),'<div style="width:300px">'+tip+'</div>')
                if n.unread:box(16,yy,w-32,RH-2,c,7,.045+.13*blink)
                elif j or not selected:box(26,yy,w-53,1,'#2b3545',0)
                if selected:box(16,yy,w-32,RH-2,'#e2edff',7,.075)
                if n.unread:box(23,yy+12,6,6,c,3,.45+.55*blink)
                alpha=.68+.32*blink if n.unread else 1
                label(35,yy+3,260 if len(date)==5 else 225,23,title,c if n.unread else '#e2e8f2',13,True,alpha=alpha)
                label(w-113,yy+4,83,21,date,MUTED,11,False,Qt.AlignRight)
                label(35,yy+24,w-65,22,body,FG if n.unread else SUB,12,alpha=alpha)
        if not self.compact:
            online=sum(not self.errors[i] for i in self.visible_ids)
            box(19,h-22,7,7,'#51d8ad' if online==count else '#ffad7c',3.5)
            label(34,h-32,w-45,27,t(self.status) if self.status else t('本地监听')+'  '+str(online)+'/'+str(count),SUB,11)
            if not self.status:label(123,h-32,w-142,27,t('滚动查看历史   ·   右键操作'),MUTED,11,False,Qt.AlignRight)
    def at(self,pos):
        return next(((key,tip) for rect,key,tip in self.hits if rect.contains(pos)),(None,''))
    def wheelEvent(self,e):
        if self.compact:return
        slot=(e.position().toPoint().y()-TOP)//self.block
        if slot not in range(len(self.visible_ids)):return
        a=self.visible_ids[slot]
        d=e.angleDelta().y() or e.pixelDelta().y()
        self.offsets[a]=max(0,min(len(self.items[a])-self.display_rows,self.offsets[a]+(-1 if d>0 else 1)))
        QToolTip.hideText()
        self.hover=None
        self.update()
    def leaveEvent(self,e):
        self.hover=None
        self.update()
    def mouseMoveEvent(self,e):
        if self.drag is not None:
            self.move(e.globalPosition().toPoint()-self.drag)
            return
        key,tip=self.at(e.position().toPoint())
        if key!=self.hover:
            self.hover=key
            self.setCursor(Qt.PointingHandCursor if key else Qt.ArrowCursor)
            self.setToolTip(tip)
            self.update()
    def mousePressEvent(self,e):
        key,_=self.at(e.position().toPoint())
        if e.button()==Qt.RightButton:
            self.popup(key,e.globalPosition().toPoint())
        elif e.button()==Qt.LeftButton:
            self.pressed=key
            if not key:self.drag=e.globalPosition().toPoint()-self.pos()
    def mouseReleaseEvent(self,e):
        if e.button()!=Qt.LeftButton:return
        if self.drag is not None:
            self.drag=None
            self.save()
        key,_=self.at(e.position().toPoint())
        pressed=self.pressed
        self.pressed=None
        if not key or key!=pressed:return
        if key=='hide':self.close()
        elif key=='fold':self.layout_change(self.rows if self.compact else 0)
        elif key=='pin':
            self.pinned=not self.pinned
            self.setWindowFlag(Qt.WindowStaysOnTopHint,self.pinned)
            self.show()
            self.save()
        elif key=='settings':self.preferences()
        elif key=='more':self.popup(key,e.globalPosition().toPoint())
        else:
            a=key[1]
            items=self.items[a]
            if key[0]=='row':
                n=next((r for r in items if r.key==key[2]),None)
                if n:self.activate_item(a,n)
            else:self.activate_item(a,next((r for r in items if r.unread),items[0] if items else None),True)
    def popup(self,key,point):
        menu=QMenu(self)
        if isinstance(key,tuple):
            a=key[1]
            if key[0]=='row':
                n=next((r for r in self.items[a] if r.key==key[2]),None)
                if n:
                    menu.addAction(self.t('仅标为已读'),lambda:self.mark(a,n.key))
                    menu.addAction(self.t('复制对话标题'),lambda:QApplication.clipboard().setText(self.title_for(n)))
                    if a==2 and re.fullmatch(UUID,n.target):
                        menu.addAction(self.t('复制终端恢复命令'),lambda:QApplication.clipboard().setText('claude --resume '+n.target))
            menu.addAction(self.t('{app} 全部已读',app=NAMES[a]),lambda:self.mark(a))
            menu.addSeparator()
        menu.addAction(self.t('提醒设置')+'…',self.preferences)
        menu.addSeparator()
        for count in (1,2,3,5):
            act=menu.addAction(self.t('每组显示 1 条' if count==1 else '每组显示 {n} 条',n=count))
            act.setCheckable(True)
            act.setChecked(count==self.rows and not self.compact)
            act.triggered.connect(lambda checked=False,k=count:self.layout_change(k))
        menu.addSeparator()
        menu.addAction(self.t('隐藏到系统托盘'),self.close)
        menu.addAction(self.t('退出Agent通知'),QApplication.quit)
        menu.exec(point)
        menu.deleteLater()


def main():
    DIR.mkdir(exist_ok=True)
    logging.basicConfig(filename=DIR/'events.log',level=logging.WARNING,format='%(asctime)s %(message)s')
    def report(t,v,tb):logging.error('UI error',exc_info=(t,v,tb))
    sys.excepthook=report
    app=QApplication(sys.argv)
    app.setApplicationName('Agent Inbox')
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet("""
    QMenu,QToolTip {background:#1c2737;color:#edf1fb;border:1px solid #38495e;padding:6px;font:13px 'Microsoft YaHei UI'}
    QMenu::item {padding:7px 22px}
    QMenu::item:selected {background:#354765;border-radius:4px}
    QMenu::separator {height:1px;background:#38495e;margin:4px}
    """)
    name='AgentInbox-v1-'+os.environ['USERNAME']
    client=QLocalSocket()
    client.connectToServer(name)
    if client.waitForConnected(400):
        client.disconnectFromServer()
        return
    server=QLocalServer()
    server.setSocketOptions(QLocalServer.UserAccessOption)
    if not server.listen(name):return
    db=Store(DATA)
    watcher=Monitor()
    watcher.stop=threading.Event()
    panel=Panel(db,watcher)
    try:icon_path=agent_icons.custom_hermes(DIR,valid_icon)
    except OSError:icon_path=None
    if icon_path:
        try:
            hermes_icon=HermesWindowIcon(icon_path)
            hermes_icon.sync()
            icon_timer=QTimer(panel)
            icon_timer.timeout.connect(hermes_icon.sync)
            icon_timer.start(2500)
            app.aboutToQuit.connect(lambda:hermes_icon.sync(restore=True))
        except (OSError,win32gui.error):
            logging.warning('Cannot load custom Hermes icon')
    def bring_back():
        conn=server.nextPendingConnection()
        if conn:conn.deleteLater()
        panel.restore()
    server.newConnection.connect(bring_back)
    panel.show()
    thread=threading.Thread(target=watcher.run,daemon=True)
    thread.start()
    app.exec()
    watcher.stop.set()
    thread.join(1.5)
    panel.save()
    panel.tray.hide()
    db.c.close()
    server.close()

if __name__=='__main__':main()
