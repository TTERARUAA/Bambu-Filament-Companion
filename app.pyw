import ctypes,json,locale,os,sys,threading,time,tkinter as tk,winreg
from datetime import datetime
from tkinter import ttk,messagebox,filedialog,font as tkfont
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'vendor'))
from PIL import Image,ImageDraw,ImageTk
import pystray
import observer as o
import writer
import telemetry
import wheel
import inventory_export as inventory
from ui_helpers import spool_swatch_color
from i18n import LANGUAGES, translate
from version import APP_VERSION

TITLE='Bambu Filament Companion'
THEME='dark'
PALETTES={
 'dark':{'#1a1a1a':'#1a1a1a','#222222':'#222222','#151515':'#151515','#363636':'#363636','#eeeeee':'#eeeeee','#aaaaaa':'#aaaaaa','#2cad00':'#2cad00','#34c400':'#34c400','#ed7417':'#ed7417','#303030':'#303030','#303033':'#303033','#bbbbbb':'#bbbbbb','#c5c5c5':'#c5c5c5','#272727':'#272727','#283428':'#283428','#292929':'#292929','#32532b':'#32532b','#343434':'#343434','#383838':'#383838','#3b3b3b':'#3b3b3b','#414141':'#414141','#505050':'#505050','#525252':'#525252','#696969':'#696969','#777777':'#777777','#ffffff':'#ffffff'},
 'light':{'#1a1a1a':'#f3f5f6','#222222':'#ffffff','#151515':'#ffffff','#363636':'#d9dddf','#eeeeee':'#202426','#aaaaaa':'#697276','#2cad00':'#2cad00','#34c400':'#279b00','#ed7417':'#d96b16','#303030':'#e9edef','#303033':'#f3f5f6','#bbbbbb':'#596367','#c5c5c5':'#596367','#272727':'#e7ebed','#283428':'#e2f2dd','#292929':'#ffffff','#32532b':'#d8efcf','#343434':'#d9dddf','#383838':'#e2e7e9','#3b3b3b':'#dce1e3','#414141':'#d7dddf','#505050':'#b8c0c3','#525252':'#aab3b7','#696969':'#98a2a6','#777777':'#777777','#ffffff':'#ffffff'}
}
def set_palette(theme):
 global THEME,BG,PANEL,ROW,LINE,TEXT,MUTED,GREEN,HOVER,WARN
 THEME=theme if theme in PALETTES else system_theme() if theme=='auto' else 'dark';p=PALETTES[THEME]
 BG=p['#1a1a1a'];PANEL=p['#222222'];ROW=p['#151515'];LINE=p['#363636'];TEXT=p['#eeeeee'];MUTED=p['#aaaaaa'];GREEN=p['#2cad00'];HOVER=p['#34c400'];WARN=p['#ed7417']
def color(value):return PALETTES[THEME].get(value,value)
def system_theme():
 try:
  with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
   return 'light' if winreg.QueryValueEx(key,'AppsUseLightTheme')[0] else 'dark'
 except (OSError,ValueError):return 'dark'
def initial_language():
 try:
  value=(locale.getlocale()[0] or '').lower()
  return next((code for code in LANGUAGES if value.startswith(code)),'ru')
 except (ValueError,TypeError):return 'ru'
set_palette('dark')
FONT='HarmonyOS Sans SC'

def rounded(c,x0,y0,x1,y1,r,fill):
 return c.create_polygon(x0+r,y0,x1-r,y0,x1,y0,x1,y0+r,x1,y1-r,x1,y1,x1-r,y1,x0+r,y1,x0,y1,x0,y1-r,x0,y0+r,x0,y0,fill=fill,outline='',smooth=True,splinesteps=16)

def round_image(width,height,radius,fill,bg=None):
 scale=4;im=Image.new('RGBA',(width*scale,height*scale),(0,0,0,0));draw=ImageDraw.Draw(im)
 draw.rounded_rectangle((0,0,width*scale-1,height*scale-1),radius=radius*scale,fill=fill)
 return ImageTk.PhotoImage(im.resize((width,height),Image.Resampling.LANCZOS))

def toggle_image(on):
 scale=4;im=Image.new('RGBA',(46*scale,26*scale),(0,0,0,0));draw=ImageDraw.Draw(im)
 draw.rounded_rectangle((0,0,46*scale-1,26*scale-1),radius=13*scale,fill=GREEN if on else color('#525252'))
 x=25 if on else 4;draw.ellipse((x*scale,4*scale,(x+17)*scale,(21)*scale),fill=color('#ffffff'))
 return ImageTk.PhotoImage(im.resize((46,26),Image.Resampling.LANCZOS))

class RoundButton(tk.Canvas):
 def __init__(self,parent,text,command,primary=False):
  self.primary=primary;self.base=GREEN if primary else color('#303030');self.hover=HOVER if primary else color('#414141');self.command=command;self.text=text
  width=tkfont.Font(family=FONT,size=10).measure(text)+30
  super().__init__(parent,width=width,height=36,bg=parent.cget('bg'),highlightthickness=0,bd=0,cursor='hand2',takefocus=1)
  self.paint(self.base);self.bind('<Enter>',lambda e:self.paint(self.hover));self.bind('<Leave>',lambda e:self.paint(self.base));self.bind('<Button-1>',lambda e:command());self.bind('<Return>',lambda e:command());self.bind('<space>',lambda e:command())
 def set_text(self,text):
  self.text=text;self.configure(width=tkfont.Font(family=FONT,size=10).measure(text)+30);self.paint(self.base)
 def paint(self,color):
  self.delete('all');w=int(self.cget('width'));self.image=round_image(w,36,11,color);self.create_image(0,0,image=self.image,anchor='nw');self.create_text(w//2,18,text=self.text,fill='white' if self.primary else TEXT,font=(FONT,10))
class App:
 def __init__(self,hidden=False):
  self.db=o.connect();stored_lang=o.meta(self.db,'language','');self.needs_language=not bool(stored_lang);self.lang=stored_lang or initial_language();self.theme_mode=o.meta(self.db,'theme_mode',o.meta(self.db,'theme','auto'));self.theme_mode=self.theme_mode if self.theme_mode in ('auto','dark','light') else 'auto';set_palette(self.theme_mode)
  self.preview=bool(os.environ.get('BFC_PREVIEW'))
  self.root=tk.Tk();self.root.title(TITLE+' [Preview]' if self.preview else TITLE);self.root.geometry('1050x700');self.root.minsize(780,550);self.root.configure(bg=BG)
  if self.preview:self.root.withdraw()
  if os.environ.get('BFC_PREVIEW_GEOMETRY'):self.root.geometry(os.environ['BFC_PREVIEW_GEOMETRY'])
  self.root.update_idletasks();self.root.after(150,self.dark_titlebar);self.root.bind('<FocusIn>',self.refresh_titlebar,add='+');self.root.bind('<Map>',lambda e:self.root.after(120,self.dark_titlebar),add='+')
  self.items={};self.selected=None;self.busy=False;self.op_busy=False;self.quitting=False;self.view=os.environ.get('BFC_PREVIEW_VIEW','spools') if os.environ.get('BFC_PREVIEW') else 'spools';self.row_widgets=[];self.geometry_timer=None
  self.inventory_startup_pending=True
  if self.needs_language:self.choose_first_language()
  geometry=o.meta(self.db,'window_geometry')
  if geometry and not os.environ.get('BFC_PREVIEW_GEOMETRY'):
   try:self.root.geometry(geometry)
   except tk.TclError:pass
  self.root.bind('<Configure>',self.remember_geometry,add='+')
  self.search=tk.StringVar();self.material=tk.StringVar(value='Все материалы');self.search.trace_add('write',lambda *_:self.render_spools())
  self.wheel=wheel.WheelRouter(self.root);self.setup_style();self.build()
  icon=Image.new('RGBA',(64,64),(0,0,0,0));d=ImageDraw.Draw(icon);d.ellipse((3,3,61,61),fill=GREEN);d.ellipse((18,18,46,46),fill=BG);d.ellipse((27,27,37,37),fill=GREEN)
  self.tray=pystray.Icon('BambuFilamentCompanion',icon,TITLE,pystray.Menu(pystray.MenuItem(self.t('Открыть'),self.tray_open,default=True),pystray.MenuItem(self.t('Выход'),self.tray_quit)))
  self.tray.run_detached();self.root.protocol('WM_DELETE_WINDOW',self.hide);self.render()
  self.telemetry_stop=threading.Event()
  if not os.environ.get('BFC_PREVIEW'):threading.Thread(target=telemetry.run,args=(self.telemetry_stop,),daemon=True).start()
  if hidden and not self.needs_language:self.root.withdraw()
  if not os.environ.get('BFC_PREVIEW'):
   self.root.after(400,self.sync);self.root.after(120000,self.periodic)
  self.root.after(30000,self.watch_system_theme)
 def remember_geometry(self,event):
  if event.widget is not self.root or self.root.state()!='normal':return
  if self.geometry_timer:self.root.after_cancel(self.geometry_timer)
  self.geometry_timer=self.root.after(1000,self.save_geometry)
 def save_geometry(self):
  self.geometry_timer=None
  if self.root.state()=='normal':
   with self.db:o.put(self.db,'window_geometry',self.root.geometry())
 def dark_titlebar(self):
  try:
   user=ctypes.windll.user32;dwm=ctypes.windll.dwmapi
   user.GetParent.argtypes=[ctypes.c_void_p];user.GetParent.restype=ctypes.c_void_p
   user.SetWindowPos.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_uint];user.SetWindowPos.restype=ctypes.c_int
   user.SendMessageW.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_void_p,ctypes.c_void_p];user.SendMessageW.restype=ctypes.c_void_p
   user.RedrawWindow.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_uint];user.RedrawWindow.restype=ctypes.c_int
   dwm.DwmSetWindowAttribute.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_void_p,ctypes.c_uint];dwm.DwmSetWindowAttribute.restype=ctypes.c_long
   child=self.root.winfo_id();hwnd=user.GetAncestor(child,2) or user.GetParent(child) or child;value=ctypes.c_int(1 if THEME=='dark' else 0);attributes=(20,19)
   for attribute in attributes:
    if dwm.DwmSetWindowAttribute(hwnd,attribute,ctypes.byref(value),ctypes.sizeof(value))==0:break
   user.SetWindowPos(hwnd,None,0,0,0,0,0x0020|0x0002|0x0001|0x0004|0x0010)
   active=int(user.GetForegroundWindow()==hwnd);user.SendMessageW(hwnd,0x0086,active,0);user.RedrawWindow(hwnd,None,None,0x0400|0x0001|0x0100)
  except Exception:pass
 def refresh_titlebar(self,event):
  if event.widget is self.root:self.root.after(80,self.dark_titlebar)
 def setup_style(self):
  s=ttk.Style();s.theme_use('clam');s.configure('Treeview',background=ROW,fieldbackground=ROW,foreground=TEXT,rowheight=38,borderwidth=0,font=(FONT,10));s.map('Treeview',background=[('selected',color('#32532b'))],foreground=[('selected',color('#ffffff'))]);s.configure('Treeview.Heading',background=PANEL,foreground=TEXT,relief='flat',font=(FONT,9,'bold'));self.style_combobox(s);s.configure('Vertical.TScrollbar',background=color('#505050'),troughcolor=ROW,arrowcolor=ROW,borderwidth=0,arrowsize=0,width=7);s.map('Vertical.TScrollbar',background=[('active',color('#696969'))])
 def style_combobox(self,style):
  border=color('#3b3b3b');field=color('#303030')
  style.configure('TCombobox',fieldbackground=field,background=field,foreground=TEXT,arrowcolor=TEXT,bordercolor=border,lightcolor=border,darkcolor=border,focuscolor=border,relief='flat',borderwidth=1,padding=(7,4))
  style.map('TCombobox',fieldbackground=[('readonly',field),('disabled',BG)],foreground=[('readonly',TEXT),('disabled',MUTED)],bordercolor=[('focus',border),('active',border)],lightcolor=[('focus',border)],darkcolor=[('focus',border)])
 def t(self,text):return translate(self.lang,text)
 def tf(self,text,**values):
  result=self.t(text).format(**values)
  return result.replace(' g',' г') if self.lang=='ru' else result
 def label(self,p,text='',fg=None,bg=None,font=None,**kw):return tk.Label(p,text=self.t(text),fg=TEXT if fg is None else fg,bg=BG if bg is None else bg,font=font or (FONT,10),**kw)
 def button(self,p,text,fn,primary=False,**kw):
  return RoundButton(p,self.t(text),fn,primary)
 def showinfo(self,title,message,*args,**kwargs):return messagebox.showinfo(self.t(title),self.t(message),*args,parent=self.root,**kwargs)
 def showwarning(self,title,message,*args,**kwargs):return messagebox.showwarning(self.t(title),self.t(message),*args,parent=self.root,**kwargs)
 def askyesno(self,title,message,*args,**kwargs):return messagebox.askyesno(self.t(title),self.t(message),*args,parent=self.root,**kwargs)
 def askyesnocancel(self,title,message,*args,**kwargs):return messagebox.askyesnocancel(self.t(title),self.t(message),*args,parent=self.root,**kwargs)
 def choose_first_language(self):
  self.root.minsize(500,390);self.root.geometry('560x420');self.root.update_idletasks();x=(self.root.winfo_screenwidth()-560)//2;y=(self.root.winfo_screenheight()-420)//2;self.root.geometry(f'560x420+{x}+{y}')
  style=ttk.Style(self.root);style.theme_use('clam');self.style_combobox(style)
  panel=tk.Frame(self.root,bg=PANEL,highlightbackground=LINE,highlightthickness=1);panel.place(relx=.5,rely=.5,anchor='center',width=480,height=350)
  brand=tk.Frame(panel,bg=PANEL);brand.pack(fill='x',padx=26,pady=(24,0))
  mark=tk.Canvas(brand,width=28,height=28,bg=PANEL,highlightthickness=0);mark.pack(side='left',padx=(0,10));mark.create_oval(3,3,25,25,fill=GREEN,outline='');mark.create_oval(9,9,19,19,fill=PANEL,outline='')
  tk.Label(brand,text=TITLE,bg=PANEL,fg=TEXT,font=(FONT,11,'bold'),anchor='w').pack(side='left')
  title=tk.Label(panel,text=self.t('Выберите язык интерфейса'),bg=PANEL,fg=TEXT,font=(FONT,16,'bold'),anchor='w');title.pack(fill='x',padx=26,pady=(21,4))
  subtitle=tk.Label(panel,text=self.t('Можно изменить в настройках позже'),bg=PANEL,fg=MUTED,font=(FONT,10),anchor='w');subtitle.pack(fill='x',padx=26,pady=(0,18))
  choice=tk.StringVar(value=LANGUAGES.get(self.lang,LANGUAGES['ru']));box=ttk.Combobox(panel,textvariable=choice,state='readonly',values=list(LANGUAGES.values()),width=24);box.pack(fill='x',padx=26)
  theme_label=tk.Label(panel,text=self.t('Тема'),bg=PANEL,fg=MUTED,font=(FONT,9),anchor='w');theme_label.pack(fill='x',padx=26,pady=(18,6))
  theme_choice=tk.StringVar(value=self.theme_mode);theme_row=tk.Frame(panel,bg=PANEL);theme_row.pack(anchor='w',padx=26)
  theme_buttons=[]
  continue_button=None
  def update_start_language(*_):
   code=next((code for code,name in LANGUAGES.items() if name==choice.get()),'ru')
   title.configure(text=translate(code,'Выберите язык интерфейса'));subtitle.configure(text=translate(code,'Можно изменить в настройках позже'));theme_label.configure(text=translate(code,'Тема'))
   for button,source,mode in theme_buttons:button.set_text(translate(code,source))
   if continue_button:continue_button.set_text(translate(code,'Продолжить'))
  def select_start_theme(mode):
   theme_choice.set(mode)
   for button,_,button_mode in theme_buttons:button.primary=button_mode==mode;button.base=GREEN if button.primary else color('#303030');button.hover=HOVER if button.primary else color('#414141');button.paint(button.base)
  for label,mode in (('Автоматическая','auto'),('Тёмная','dark'),('Светлая','light')):
   button=self.button(theme_row,label,lambda m=mode:select_start_theme(m),self.theme_mode==mode);button.pack(side='left',padx=(0,8));theme_buttons.append((button,label,mode))
  for button,source,mode in theme_buttons:button.set_text(translate(self.lang,source))
  done=tk.IntVar(value=0)
  def finish():
   if done.get():return
   self.lang=next((code for code,name in LANGUAGES.items() if name==choice.get()),'ru')
   self.theme_mode=theme_choice.get();set_palette(self.theme_mode)
   with self.db:o.put(self.db,'language',self.lang);o.put(self.db,'theme_mode',self.theme_mode)
   done.set(1)
  footer=tk.Frame(panel,bg=PANEL);footer.pack(side='bottom',fill='x',padx=26,pady=(14,20));continue_button=self.button(footer,'Продолжить',finish,True);continue_button.pack(side='right');box.bind('<<ComboboxSelected>>',update_start_language);update_start_language()
  self.root.bind('<Return>',lambda e:finish());box.focus_set();self.root.wait_variable(done);self.root.unbind('<Return>')
  panel.destroy();self.root.geometry('1050x700');self.root.minsize(780,550);self.root.configure(bg=BG);self.root.update_idletasks()
 def open_settings(self):
  self.switch('settings')
 def apply_preferences(self):
  language=next((code for code,name in LANGUAGES.items() if name==self.language_choice.get()),self.lang)
  theme=self.theme_choice.get() if isinstance(self.theme_choice,tk.Variable) else self.theme_choice
  with self.db:o.put(self.db,'language',language);o.put(self.db,'theme_mode',theme)
  self.lang=language;self.theme_mode=theme;set_palette(theme);self.root.configure(bg=BG)
  for child in self.root.winfo_children():child.destroy()
  self.wheel.targets.clear();self.wheel.remainders.clear();self.setup_style();self.build();self.render();self.root.after(100,self.dark_titlebar)
 def watch_system_theme(self):
  if self.quitting:return
  if self.theme_mode=='auto' and system_theme()!=THEME:self.apply_preferences()
  self.root.after(30000,self.watch_system_theme)
 def build(self):
  top=tk.Frame(self.root,bg=color('#303033'),height=54);top.pack(fill='x');top.pack_propagate(False)
  self.label(top,'Bambu Filament Companion',bg=color('#303033'),font=(FONT,14,'bold')).pack(side='left',padx=20)
  self.status=tk.StringVar(value=self.t('Синхронизация…'));tk.Label(top,textvariable=self.status,fg=color('#c5c5c5'),bg=color('#303033'),font=(FONT,9)).pack(side='right',padx=20)
  body=tk.Frame(self.root,bg=BG);body.pack(fill='both',expand=True)
  side=tk.Frame(body,bg=PANEL,width=188);side.pack(side='left',fill='y');side.pack_propagate(False)
  self.label(side,'Филамент',bg=PANEL,font=(FONT,12,'bold'),anchor='w').pack(fill='x',padx=20,pady=(24,13))
  self.nav={}
  for key,name in [('spools','Катушки'),('jobs','Задания и расход'),('logs','Журнал'),('account','Аккаунт'),('settings','Настройки')]:
   b=tk.Button(side,text=self.t(name),anchor='w',command=lambda k=key:self.switch(k),font=(FONT,10),bd=0,relief='flat',fg=TEXT,activeforeground='white',activebackground=color('#414141'),padx=12,pady=9,cursor='hand2');b.pack(fill='x',padx=10,pady=2);self.nav[key]=b
  self.ext=tk.StringVar(value=self.t('Катушка не выбрана'));self.label(side,'Текущая EXT',fg=MUTED,bg=PANEL,font=(FONT,9),anchor='w').pack(fill='x',padx=20,pady=(30,5));tk.Label(side,textvariable=self.ext,fg=TEXT,bg=PANEL,font=(FONT,10),wraplength=145,justify='left',anchor='w').pack(fill='x',padx=20)
  self.partial_label=tk.StringVar(value=self.t('Прерванные: выключено'));self.partial_button=tk.Label(side,textvariable=self.partial_label,bg=color('#303030'),fg=TEXT,font=(FONT,9),anchor='w',padx=10,pady=8,cursor='hand2',wraplength=145,justify='left');self.partial_button.pack(fill='x',padx=10,pady=(18,0));self.partial_button.bind('<Button-1>',lambda e:self.partial_menu())
  tk.Label(side,text=f"{self.t('Версия')} {APP_VERSION}",bg=PANEL,fg=MUTED,font=(FONT,8),anchor='w').pack(side='bottom',fill='x',padx=20,pady=(8,12))
  self.shell=tk.Frame(body,bg=BG);self.shell.pack(side='left',fill='both',expand=True,padx=22,pady=18)
  self.title=self.label(self.shell,'Катушки',font=(FONT,16,'bold'),anchor='w');self.title.pack(fill='x')
  self.subtitle=tk.StringVar();tk.Label(self.shell,textvariable=self.subtitle,bg=BG,fg=MUTED,font=(FONT,9),anchor='w').pack(fill='x',pady=(3,12))
  self.content=tk.Frame(self.shell,bg=BG)
  self.pages={k:tk.Frame(self.content,bg=BG) for k in ('spools','jobs','logs','account','settings')}
  self.build_spools();self.build_jobs();self.build_logs();self.build_account();self.build_settings()
  foot=tk.Frame(self.shell,bg=BG);foot.pack(side='bottom',fill='x',pady=(12,0))
  self.content.pack(fill='both',expand=True)
  self.auto_var=tk.IntVar(value=0);self.togglebox=tk.Frame(foot,bg=BG,cursor='hand2',takefocus=1);self.togglebox.pack(side='left')
  self.togglecanvas=tk.Canvas(self.togglebox,width=46,height=26,bg=BG,highlightthickness=0);self.togglecanvas.pack(side='left')
  self.auto_text=tk.StringVar(value=self.t('Автоучёт выключен'));self.autolabel=tk.Label(self.togglebox,textvariable=self.auto_text,bg=BG,fg=TEXT,font=(FONT,10),padx=8);self.autolabel.pack(side='left')
  for widget in (self.togglebox,self.togglecanvas,self.autolabel):widget.bind('<Button-1>',lambda e:self.toggle_auto())
  self.togglebox.bind('<Return>',lambda e:self.toggle_auto());self.togglebox.bind('<space>',lambda e:self.toggle_auto())
  self.foot=tk.StringVar(value=self.t('Режим наблюдения'));tk.Label(foot,textvariable=self.foot,bg=BG,fg=MUTED,font=(FONT,9),anchor='e').pack(side='right')
  self.switch(self.view if self.view in self.pages else 'spools')
 def build_settings(self):
  p=self.pages['settings'];self.label(p,'Настройки интерфейса',font=(FONT,14,'bold'),anchor='w').pack(fill='x',pady=(4,10))
  self.label(p,'Язык интерфейса',fg=MUTED,anchor='w').pack(fill='x',pady=(0,6))
  self.language_choice=tk.StringVar(value=LANGUAGES.get(self.lang,'Русский'));combo=ttk.Combobox(p,textvariable=self.language_choice,state='readonly',values=list(LANGUAGES.values()),width=24);combo.pack(anchor='w');combo.bind('<<ComboboxSelected>>',lambda e:self.apply_preferences())
  self.label(p,'Язык будет применён сразу',fg=MUTED,anchor='w').pack(fill='x',pady=(5,10))
  self.label(p,'Тема',fg=MUTED,anchor='w').pack(fill='x',pady=(0,6))
  self.theme_choice=tk.StringVar(value=self.theme_mode);row=tk.Frame(p,bg=BG);row.pack(anchor='w')
  for label,mode in (('Автоматическая','auto'),('Тёмная','dark'),('Светлая','light')):self.button(row,label,lambda m=mode:self.choose_theme(m),self.theme_mode==mode).pack(side='left',padx=(0,8))
  self.label(p,'Автоматическая тема следует оформлению Windows.',fg=MUTED,anchor='w').pack(fill='x',pady=(6,0))
  self.label(p,'Настройки сохраняются на этом компьютере.',fg=MUTED,anchor='w').pack(fill='x',pady=(10,0))
  self.label(p,'Экспорт библиотеки',font=(FONT,11,'bold'),anchor='w').pack(fill='x',pady=(18,5))
  self.label(p,'Локальные файлы для таблиц и внешних приложений.',fg=MUTED,anchor='w').pack(fill='x',pady=(0,8))
  enabled=o.meta(self.db,'inventory_export_enabled','1')=='1'
  self.inventory_export_enabled=tk.IntVar(value=int(enabled))
  export_row=tk.Frame(p,bg=BG);export_row.pack(fill='x',pady=(0,10))
  self.inventory_export_toggle=tk.Canvas(export_row,width=46,height=26,bg=BG,highlightthickness=0,cursor='hand2');self.inventory_export_toggle.pack(side='left')
  self.inventory_export_toggle.image=toggle_image(enabled);self.inventory_export_toggle.create_image(0,0,image=self.inventory_export_toggle.image,anchor='nw')
  self.inventory_export_toggle.bind('<Button-1>',lambda e:self.toggle_inventory_export())
  self.inventory_export_toggle_text=tk.Label(export_row,text=self.t('Автоэкспорт включён' if enabled else 'Автоэкспорт выключен'),bg=BG,fg=TEXT,font=(FONT,10),cursor='hand2');self.inventory_export_toggle_text.pack(side='left',padx=8)
  self.inventory_export_toggle_text.bind('<Button-1>',lambda e:self.toggle_inventory_export())
  interval=o.meta(self.db,'inventory_export_interval','30')
  if interval not in ('15','30','60'):interval='30'
  interval_row=tk.Frame(p,bg=BG);interval_row.pack(fill='x',pady=(0,8))
  self.label(interval_row,'Интервал обновления, минут',fg=MUTED,anchor='w').pack(side='left',padx=(0,10))
  self.inventory_interval=tk.StringVar(value=interval)
  interval_box=ttk.Combobox(interval_row,textvariable=self.inventory_interval,state='readonly',values=('15','30','60'),width=6)
  interval_box.pack(side='left');interval_box.bind('<<ComboboxSelected>>',self.save_inventory_interval)
  folder=Path(o.meta(self.db,'inventory_export_folder') or str(inventory.default_export_dir()))
  self.inventory_folder=tk.StringVar(value=str(folder))
  folder_row=tk.Frame(p,bg=BG);folder_row.pack(fill='x',pady=(0,8))
  self.label(folder_row,'Папка',fg=MUTED,anchor='w').pack(side='left',padx=(0,10))
  folder_entry=tk.Entry(folder_row,textvariable=self.inventory_folder,bg=color('#303030'),fg=TEXT,insertbackground=TEXT,relief='flat',font=(FONT,9),state='readonly',readonlybackground=color('#303030'),width=46)
  folder_entry.pack(side='left',fill='x',expand=True,padx=(0,8))
  self.button(folder_row,'Выбрать папку',self.choose_inventory_folder).pack(side='left')
  actions=tk.Frame(p,bg=BG);actions.pack(fill='x',pady=(0,6))
  self.button(actions,'Обновить сейчас',lambda:self.sync(force_export=True,manual_export=True),True).pack(side='left')
  self.button(actions,'Открыть папку',self.open_inventory_folder).pack(side='left',padx=8)
  self.inventory_status=tk.StringVar(value=self.inventory_status_text())
  tk.Label(p,textvariable=self.inventory_status,bg=BG,fg=MUTED,font=(FONT,9),anchor='w',justify='left',wraplength=690).pack(fill='x',pady=(0,6))
  self.label(p,'Файлы содержат только локальную библиотеку катушек; идентификаторы и история заданий не экспортируются.',fg=MUTED,font=(FONT,9),anchor='w',wraplength=690,justify='left').pack(fill='x')
 def inventory_status_text(self):
  state=o.meta(self.db,'inventory_export_status','never')
  when=o.meta(self.db,'inventory_export_last_sync','')
  if state=='disabled':return self.t('Автоэкспорт выключен')
  if state=='fresh':return self.t('Данные актуальны')+(' · '+when.replace('T',' ')[:16]+' UTC' if when else '')
  if state=='stale':return self.t('Данные устарели; сохранена последняя успешная библиотека')+(' · '+when.replace('T',' ')[:16]+' UTC' if when else '')
  if state=='error':return self.t('Экспорт не выполнен; предыдущие файлы сохранены')
  return self.t('Экспорт ещё не выполнялся')
 def refresh_inventory_status(self):
  if hasattr(self,'inventory_status'):self.inventory_status.set(self.inventory_status_text())
 def toggle_inventory_export(self):
  enabled=not bool(self.inventory_export_enabled.get());self.inventory_export_enabled.set(int(enabled))
  with self.db:o.put(self.db,'inventory_export_enabled','1' if enabled else '0');o.put(self.db,'inventory_export_status','never' if enabled else 'disabled')
  self.inventory_export_toggle.image=toggle_image(enabled);self.inventory_export_toggle.delete('all');self.inventory_export_toggle.create_image(0,0,image=self.inventory_export_toggle.image,anchor='nw')
  self.inventory_export_toggle_text.configure(text=self.t('Автоэкспорт включён' if enabled else 'Автоэкспорт выключен'));self.refresh_inventory_status()
  if enabled:self.sync(force_export=True,allow_auto_write=False)
 def save_inventory_interval(self,event=None):
  value=self.inventory_interval.get()
  if value in ('15','30','60'):
   with self.db:o.put(self.db,'inventory_export_interval',value)
 def choose_inventory_folder(self):
  path=filedialog.askdirectory(title=self.t('Папка экспорта библиотеки'),initialdir=self.inventory_folder.get(),mustexist=False,parent=self.root)
  if not path:return
  self.inventory_folder.set(path)
  with self.db:o.put(self.db,'inventory_export_folder',path)
  self.sync(force_export=True,allow_auto_write=False)
 def open_inventory_folder(self):
  path=Path(self.inventory_folder.get());path.mkdir(parents=True,exist_ok=True);os.startfile(str(path))
 def choose_theme(self,theme):
  self.theme_choice.set(theme);self.apply_preferences()
 def build_spools(self):
  p=self.pages['spools'];bar=tk.Frame(p,bg=BG);bar.pack(fill='x',pady=(0,12))
  self.label(bar,'Поиск',fg=MUTED,font=(FONT,9)).pack(side='left',padx=(0,8))
  searchbox=tk.Canvas(bar,bg=BG,width=220,height=36,highlightthickness=0,bd=0);searchbox.pack(side='left',padx=(0,10));searchbox.image=round_image(220,36,10,color('#303030'));searchbox.create_image(0,0,image=searchbox.image,anchor='nw')
  field=tk.Entry(searchbox,textvariable=self.search,bg=color('#303030'),fg=TEXT,insertbackground=TEXT,relief='flat',font=(FONT,10),highlightthickness=0,bd=0);searchbox.create_window(110,18,window=field,width=198,height=24)
  self.filterbutton=RoundButton(bar,self.t('Все материалы')+'  ▾',self.open_filter);self.filterbutton.pack(side='left');self.filter_values=['Все материалы']
  self.button(bar,'Обновить',self.sync).pack(side='right')
  header=tk.Frame(p,bg=color('#272727'),height=36);header.pack(fill='x');header.pack_propagate(False)
  self.label(header,'Филамент',bg=color('#272727'),font=(FONT,9,'bold'),anchor='w').pack(side='left',padx=16,fill='x',expand=True)
  self.label(header,'Остаток',bg=color('#272727'),font=(FONT,9,'bold'),width=20,anchor='w').pack(side='right')
  box=tk.Frame(p,bg=ROW,highlightbackground=LINE,highlightthickness=1)
  self.canvas=tk.Canvas(box,bg=ROW,highlightthickness=0,yscrollincrement=12);v=ttk.Scrollbar(box,orient='vertical',command=self.canvas.yview);self.canvas.configure(yscrollcommand=v.set);v.pack(side='right',fill='y');self.canvas.pack(side='left',fill='both',expand=True)
  self.list=tk.Frame(self.canvas,bg=ROW);self.win=self.canvas.create_window((0,0),window=self.list,anchor='nw');self.list.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')));self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfigure(self.win,width=e.width));self.wheel.register(self.canvas)
  bottom=tk.Frame(p,bg=BG);bottom.pack(side='bottom',fill='x',pady=(12,0));self.button(bottom,'Выбрать для EXT',self.choose,True).pack(side='left');self.label(bottom,'Выберите катушку до начала печати',fg=MUTED,font=(FONT,9)).pack(side='left',padx=14)
  box.pack(fill='both',expand=True)
 def table(self,p,cols,widths):
  t=ttk.Treeview(p,columns=[x[0] for x in cols],show='headings',selectmode='browse');v=ttk.Scrollbar(p,orient='vertical',command=t.yview);t.configure(yscrollcommand=v.set)
  self.wheel.register(t)
  for (key,title),w in zip(cols,widths):t.heading(key,text=self.t(title));t.column(key,width=w,minwidth=70,stretch=True)
  v.pack(side='right',fill='y');t.pack(side='left',fill='both',expand=True);return t
 def build_jobs(self):
  p=self.pages['jobs'];actions=tk.Frame(p,bg=BG);actions.pack(fill='x',pady=(0,12))
  self.button(actions,'Проверить списание',self.review,True).pack(side='left',padx=(0,8));self.button(actions,'Указать катушку',self.assign).pack(side='left',padx=(0,8));self.button(actions,'Подтвердить сверку',self.check_first).pack(side='left',padx=(0,8));self.button(actions,'Ошибка',self.resolve).pack(side='left')
  bottom=tk.Frame(p,bg=BG);bottom.pack(side='bottom',fill='x',pady=(10,0));self.button(bottom,'Исправить расход',self.correct).pack(side='left');self.button(bottom,'Указать G-code',self.attach_gcode).pack(side='left',padx=8);self.label(bottom,'Двойной щелчок — подробности',fg=MUTED,font=(FONT,9),anchor='w').pack(side='left',padx=4)
  frame=tk.Frame(p,bg=BG);frame.pack(fill='both',expand=True);self.jobs=self.table(frame,[('name','Задание'),('state','Состояние'),('spool','Катушка'),('grams','Расход'),('balance','Остаток')],[240,175,130,75,125])
  self.jobs.bind('<Double-1>',lambda e:self.job_details())
 def build_logs(self):
  self.logs=self.table(self.pages['logs'],[('time','Время UTC'),('level','Уровень'),('msg','Событие')],[170,90,520])
 def build_account(self):
  p=self.pages['account'];self.account_state=tk.StringVar(value='Проверка подключения…');tk.Label(p,textvariable=self.account_state,bg=BG,fg=TEXT,font=(FONT,11,'bold'),anchor='w').pack(fill='x',pady=(4,12))
  self.label(p,'Companion использует вход Bambu Studio. Для входа, повторной\nавторизации и кодов подтверждения откройте Bambu Studio.',fg=MUTED,justify='left',anchor='w').pack(fill='x',pady=(0,12))
  self.button(p,'Открыть Bambu Studio',self.open_studio).pack(anchor='w')
  self.label(p,'Самостоятельный вход в Bambu Cloud пока не поддерживается.',fg=MUTED,justify='left',anchor='w').pack(fill='x',pady=(8,0))
  self.label(p,'Принтеры из облачной истории',font=(FONT,11,'bold'),anchor='w').pack(fill='x',pady=(25,8))
  self.device_choice=tk.StringVar();self.device_button=RoundButton(p,self.t('Выберите принтер  ▾'),self.open_device_menu);self.device_button.pack(anchor='w');self.device_map={}
  self.button(p,'Выбрать принтер',self.choose_device).pack(anchor='w',pady=(10,0))
  self.label(p,'Список строится по доступной истории и привязкам; он может быть неполным.',fg=MUTED,anchor='w').pack(fill='x',pady=(8,0))
 def open_studio(self):
  paths=[Path(os.environ.get('PROGRAMFILES',''))/'Bambu Studio'/'bambu-studio.exe',Path(os.environ.get('LOCALAPPDATA',''))/'Programs'/'Bambu Studio'/'bambu-studio.exe']
  p=next((p for p in paths if p.is_file()),None)
  if not p:self.showinfo(TITLE,'Откройте Bambu Studio через её ярлык.');return
  os.startfile(str(p))
 def open_device_menu(self):
  menu=tk.Menu(self.root,tearoff=False,bg=color('#292929'),fg=TEXT,activebackground=color('#3b3b3b'),activeforeground=TEXT,bd=0,font=(FONT,10))
  for label in self.device_map:menu.add_command(label=label,command=lambda v=label:self.pick_device(v))
  if not self.device_map:menu.add_command(label=self.t('Принтеры не найдены'),state='disabled')
  menu.tk_popup(self.device_button.winfo_rootx(),self.device_button.winfo_rooty()+38)
 def pick_device(self,label):
  self.device_choice.set(label);self.device_button.text=self.t(label)+'  ▾';self.device_button.configure(width=tkfont.Font(family=FONT,size=10).measure(self.device_button.text)+30);self.device_button.paint(self.device_button.base)
 def choose_device(self):
  device=self.device_map.get(self.device_choice.get())
  if not device:self.showinfo(TITLE,'Выберите принтер из списка.');return
  if device==o.meta(self.db,'selected_device_id'):return
  try:o.choose_device(self.db,device);self.render();self.sync();self.showinfo(TITLE,'Принтер выбран. Канал прогресса переподключится автоматически.')
  except Exception as e:self.showwarning('Принтер',str(e))
 def switch(self,k):
  self.view=k
  for key,p in self.pages.items():p.pack_forget();self.nav[key].configure(bg=color('#383838') if key==k else PANEL)
  self.pages[k].pack(fill='both',expand=True)
  self.title.config(text=self.t({'spools':'Катушки','jobs':'Задания и расход','logs':'Журнал','account':'Аккаунт Bambu Lab','settings':'Настройки'}[k]))
  self.subtitle.set(self.t({'spools':'Облачный Filament Manager · физические катушки','jobs':'Новые задания и операции после включения наблюдения','logs':'Синхронизация и состояние приложения','account':'Подключение и принтер Companion','settings':'Настройки интерфейса'}[k]))
 def open_filter(self):
  menu=tk.Menu(self.root,tearoff=False,bg=color('#292929'),fg=TEXT,activebackground=color('#3b3b3b'),activeforeground=TEXT,bd=0,font=(FONT,10))
  for value in self.filter_values:menu.add_command(label=self.t(value),command=lambda v=value:self.apply_filter(v))
  menu.tk_popup(self.filterbutton.winfo_rootx(),self.filterbutton.winfo_rooty()+38)
 def apply_filter(self,value):
  self.material.set(value);self.filterbutton.text=self.t(value)+'  ▾';self.filterbutton.paint(self.filterbutton.base);self.render_spools()
 def render_spools(self):
  if not hasattr(self,'list'):return
  for w in self.list.winfo_children():w.destroy()
  q=self.search.get().casefold().strip();mat=self.material.get()
  entries=[]
  for sid,s in self.items.items():
   label=' '.join(str(s.get(k) or '') for k in ('filamentVendor','filamentName','filamentType','note','color'))
   if q and q not in label.casefold() and q not in sid:continue
   if mat!='Все материалы' and s.get('filamentType')!=mat:continue
   entries.append((sid,s))
  entries.sort(key=lambda a:((a[1].get('filamentVendor') or ''),(a[1].get('filamentName') or ''),(a[1].get('note') or '')))
  for sid,s in entries:
   active=sid==self.selected; bg=color('#283428') if active else ROW
   row=tk.Frame(self.list,bg=bg,height=75,highlightbackground=LINE,highlightthickness=1);row.pack(fill='x');row.pack_propagate(False)
   swatch_color=spool_swatch_color(s.get('color'))
   sw=tk.Canvas(row,bg=bg,width=40,height=40,highlightthickness=0);sw.pack(side='left',padx=(16,12))
   try:sw.image=round_image(40,40,11,swatch_color)
   except (ValueError,tk.TclError):sw.image=round_image(40,40,11,color('#777777'))
   sw.create_image(0,0,image=sw.image,anchor='nw')
   details=tk.Frame(row,bg=bg);details.pack(side='left',fill='both',expand=True,pady=10)
   name=' '.join(str(x) for x in (s.get('filamentVendor'),s.get('filamentName') or s.get('filamentType')) if x)
   self.label(details,name or 'Неизвестный материал',bg=bg,anchor='w',font=(FONT,10,'bold')).pack(fill='x')
   self.label(details,(s.get('note') or self.t('Без примечания'))+'  ·  '+str(s.get('color') or ''),bg=bg,fg=MUTED,anchor='w',font=(FONT,9)).pack(fill='x')
   right=tk.Frame(row,bg=bg,width=160);right.pack(side='right',fill='y',padx=(10,16),pady=13);right.pack_propagate(False)
   weight=s.get('netWeight');total=s.get('totalNetWeight');self.label(right,f'{weight if weight is not None else "—"} г / {total if total is not None else "—"} г',bg=bg,anchor='w',font=(FONT,10)).pack(fill='x')
   progress=tk.Canvas(right,width=145,height=9,bg=bg,highlightthickness=0);progress.pack(anchor='w',pady=5);progress.track=round_image(145,9,5,color('#343434'));progress.create_image(0,0,image=progress.track,anchor='nw')
   try:
    ratio=max(0,min(1,float(weight)/float(total)));progress.fill=round_image(max(1,int(145*ratio)),9,5,GREEN if ratio>.2 else WARN);progress.create_image(0,0,image=progress.fill,anchor='nw')
   except (TypeError,ValueError,ZeroDivisionError):pass
   def bind_all(w):
    w.bind('<Button-1>',lambda e,x=sid:self.select_row(x))
    for child in w.winfo_children():bind_all(child)
   bind_all(row)
  if not entries:self.label(self.list,'Катушки не найдены',fg=MUTED,bg=ROW).pack(pady=35)
 def select_row(self,sid):self.selected=sid;self.render_spools()
 def render(self):
  self.items={x['id']:json.loads(x['payload']) for x in self.db.execute('SELECT id,payload FROM spools')}
  self.filter_values=['Все материалы']+sorted({s.get('filamentType') for s in self.items.values() if s.get('filamentType')})
  self.render_spools();r=self.db.execute('SELECT spool_id FROM selections ORDER BY seq DESC LIMIT 1').fetchone()
  s=self.items.get(r[0]) if r else None
  if o.meta(self.db,'studio_guard_enabled')=='1' and o.meta(self.db,'studio_guard_state')!='clean':
   self.ext.set(self.t('Выбор Studio изменился\nВыберите катушку вручную'))
  elif o.meta(self.db,'ext_sync_enabled')!='1' and o.meta(self.db,'ext_status')=='conflict':
   self.ext.set(self.t('Катушка в облаке отличается\nВыберите катушку вручную'))
  elif o.meta(self.db,'ext_sync_enabled')=='1':
   state=o.meta(self.db,'ext_status');label=self.t({'confirmed':'Облако подтверждено','manual':'Выбрана вручную','offline':'Нет связи: не подтверждена','ambiguous':'Неоднозначная привязка','unbound':'Внешняя катушка отвязана'}.get(state,'Ожидание синхронизации'))
   if state in ('confirmed','manual') and s:self.ext.set((s.get('note') or s.get('filamentName') or 'Катушка')+'\n'+str(s.get('netWeight','?'))+' г\n'+label)
   else:self.ext.set(label)
  else:self.ext.set(((s.get('note') or s.get('filamentName') or 'Катушка')+'\n'+str(s.get('netWeight','?'))+' г\n' if s else '')+self.t('Автовыбор выключен'))
  cloud=o.meta(self.db,'cloud');last=o.meta(self.db,'last_sync');self.status.set(self.t('Облако подключено' if cloud=='ok' else 'Нет связи с облаком' if cloud=='error' else 'Подключение…')+('  ·  '+last[11:16]+' UTC' if last else ''))
  self.account_state.set(self.t('Облачная сессия подключена' if cloud=='ok' else 'Нет подтверждённого подключения к облаку'))
  ids={r[0] for r in self.db.execute("SELECT DISTINCT device_id FROM jobs WHERE device_id!=''")};ids.update(str(v.get('devId')) for v in self.items.values() if v.get('devId'))
  self.device_map={}
  for n,device in enumerate(sorted(ids),1):
   names=[v.get('deviceName') for v in self.items.values() if str(v.get('devId') or '')==device and v.get('deviceName')];self.device_map[(names[0] if names else 'Принтер из истории')+f' · {n}']=device
  chosen=o.meta(self.db,'selected_device_id') or (next(iter(ids)) if len(ids)==1 else '')
  self.pick_device(next((label for label,did in self.device_map.items() if did==chosen),self.t('Выберите принтер')))
  auto=o.meta(self.db,'auto_enabled')=='1';self.auto_var.set(1 if auto else 0);self.auto_text.set(self.t('Автоучёт включён' if auto else 'Автоучёт выключен'));self.togglecanvas.delete('all');self.toggleimage=toggle_image(auto);self.togglecanvas.create_image(0,0,image=self.toggleimage,anchor='nw')
  self.foot.set(self.t('Первая запись не проверена' if o.meta(self.db,'first_verified')!='1' else ('Прогресс принтера подключён' if o.meta(self.db,'telemetry_status')=='connected' else 'Прогресс принтера недоступен')))
  self.partial_label.set(self.t({'off':'Прерванные: выключено','manual':'Прерванные: вручную','auto':'Прерванные: автоматически'}.get(o.meta(self.db,'partial_mode','off'),'Прерванные: выключено')))
  for t in (self.jobs,self.logs):
   for i in t.get_children():t.delete(i)
  names={k:self.t(v) for k,v in {'running':'Печать','proposed':'Ожидает подтверждения','review':'Нужна сверка','failed':'Отмена / ошибка','uncertain':'Результат неизвестен','applied':'Списано','reviewed_no_retry':'Проверено вручную','partial_auto':'Оценка · авто','partial_review':'Оценка · подтвердить'}.items()}
  for x in self.db.execute('SELECT * FROM jobs ORDER BY updated DESC LIMIT 200'):
   spool=self.items.get(x['spool_id'],{});estimate=self.db.execute('SELECT grams FROM estimates WHERE job_id=?',(x['id'],)).fetchone();usage=('≈ '+f'{estimate[0]:.2f} г' if estimate else (f"{x['grams']:.2f} г" if x['grams'] else '—'));write=self.db.execute('SELECT old_weight,new_weight FROM writes WHERE job_id=?',(x['id'],)).fetchone();balance=(f'{write[0]:g} → {write[1]:g} г' if write else '—');self.jobs.insert('','end',iid=x['id'],values=(x['title'],names.get(x['state'],x['state']),spool.get('note') or ('Выбрана' if x['spool_id'] else 'Не выбрана'),usage,balance))
  for x in self.db.execute('SELECT * FROM events ORDER BY id DESC LIMIT 200'):self.logs.insert('','end',values=(x['at'][:19].replace('T',' '),x['severity'],x['message']))
  self.update_tray()
 def update_tray(self):
  if not hasattr(self,'tray'):return
  opts=[]
  def action_for(sid):
   def action(icon,item):self.root.after(0,lambda:self.select_from_tray(sid))
   return action
  for sid,s in self.items.items():
   name=(s.get('note') or s.get('filamentName') or 'Катушка')+' · '+str(s.get('netWeight','?'))+' г'
   opts.append(pystray.MenuItem(name,action_for(sid)))
  self.tray.menu=pystray.Menu(pystray.MenuItem(self.t('Открыть'),self.tray_open,default=True),pystray.MenuItem(self.t('Выбрать EXT'),pystray.Menu(*opts)) if opts else pystray.MenuItem(self.t('Катушки загружаются'),None,enabled=False),pystray.MenuItem(self.t('Выход'),self.tray_quit));self.tray.update_menu()
 def select_from_tray(self,sid):self.selected=sid;self.root.after(0,self.choose)
 def choose(self):
  if not self.selected or self.selected not in self.items:self.showinfo(TITLE,'Выберите строку физической катушки.');return
  s=self.items[self.selected];n=s.get('note') or s.get('filamentName') or ''
  prompt=self.tf('Выбрать «{name}» для следующих заданий?\nОстаток: {weight} g\n\nПривязка уже начатых заданий сохранится.',name=n,weight=s.get('netWeight','?'))
  if self.askyesno('Выбор EXT',prompt):
   o.select_spool(self.db,self.selected);self.render()
 def selected_job(self):
  rows=self.jobs.selection()
  if not rows:self.showinfo(TITLE,'Выберите задание в списке.');return None
  return rows[0]
 def job_details(self):
  job=self.selected_job()
  if not job:return
  j=self.db.execute('SELECT * FROM jobs WHERE id=?',(job,)).fetchone();e=self.db.execute('SELECT * FROM estimates WHERE job_id=?',(job,)).fetchone();w=self.db.execute('SELECT * FROM writes WHERE job_id=?',(job,)).fetchone()
  s=self.items.get(j['spool_id'],{});unit=self.t('г');lines=[self.t('Задание')+': '+(j['title'] or '—'),self.t('Состояние')+': '+j['state'],self.t('Катушка')+': '+(s.get('note') or s.get('filamentName') or self.t('не определена')),self.t('Плановый расход')+': '+(f"{j['grams']:.2f} {unit}" if j['grams'] is not None else self.t('неизвестен'))]
  if j['status']==3:lines.append(self.t('Причина: отмена или ошибка (облако не уточнило)'))
  if e:
   lines.extend([f"{self.t('Примерный расход')}: {e['grams']:.2f} {unit}",self.t('Метод')+': '+e['detail'],self.t('Достоверность')+': '+e['confidence'],f"{self.t('Слой')}: {e['layer'] if e['layer'] is not None else '—'} / {e['total_layers'] if e['total_layers'] is not None else '—'}",f"{self.t('Прогресс')}: {str(e['percent'])+' %' if e['percent'] is not None else self.t('неизвестен')}"])
  if w:lines.append(f"{self.t('Остаток')}: {w['old_weight']:g} → {w['new_weight']:g} {unit}; {w['state']}")
  profile=self.db.execute('SELECT sha256,total,diameter,density,source FROM gcode_profiles WHERE job_id=?',(job,)).fetchone()
  if profile:lines.append(f"G-code SHA-256: {profile['sha256'][:16]}…; {profile['total']:.2f} {unit}; {self.t('диаметр')} {profile['diameter']:g} {self.t('мм')}; {self.t('плотность')} {profile['density']:g} {self.t('г/см³')}"+(self.t(' (без подготовки)') if profile['source']=='user_confirmed_model_only' else ''))
  for c in self.db.execute('SELECT * FROM corrections WHERE job_id=? ORDER BY rowid',(job,)):
   lines.append(f"{self.t('Корректировка')}: {c['previous_grams']:.2f} → {c['target_grams']:.2f} {unit}; {self.t('Остаток').lower()} {c['old_weight']:g} → {c['new_weight']:g} {unit}; {c['state']}")
  lines.append(j['detail'] or '')
  self.showinfo('Сведения о задании','\n'.join(lines))
 def background(self,fn,done):
  if self.op_busy:self.showinfo(TITLE,'Дождитесь завершения операции.');return
  self.op_busy=True
  def work():
   d=None
   try:d=o.connect();result=fn(d);err=None
   except Exception as e:result=None;err=str(e)
   finally:
    if d:d.close()
   try:self.root.after(0,lambda:finish(result,err))
   except RuntimeError:pass
  def finish(result,err):
   self.op_busy=False;self.render()
   if err:self.showwarning('Сверка',err)
   else:done(result)
  threading.Thread(target=work,daemon=True).start()
 def partial_menu(self):
  menu=tk.Menu(self.root,tearoff=False,bg=color('#292929'),fg=TEXT,activebackground=color('#3b3b3b'),activeforeground=TEXT,bd=0,font=(FONT,10))
  for label,mode in (('Автоматически, если данных достаточно','auto'),('После подтверждения','manual'),('Выключено','off')):
   menu.add_command(label=self.t(label),command=lambda m=mode:self.set_partial_mode(m))
  menu.tk_popup(self.partial_button.winfo_rootx(),self.partial_button.winfo_rooty()+self.partial_button.winfo_height())
 def set_partial_mode(self,mode):
  with self.db:
   if mode=='auto' and o.meta(self.db,'partial_mode','off')!='auto':o.put(self.db,'partial_auto_since',time.time())
   o.put(self.db,'partial_mode',mode);o.event(self.db,'INFO','Режим прерванных печатей изменён: '+mode)
  self.render()
  if not os.environ.get('BFC_PREVIEW'):self.sync()
 def assign(self):
  job=self.selected_job()
  if not job:return
  if not self.selected or self.selected not in self.items:
   self.showinfo(TITLE,'Сначала выберите строку катушки на вкладке «Катушки», затем вернитесь к заданию.');return
  s=self.items[self.selected];name=s.get('note') or s.get('filamentName') or ''
  if self.askyesno('Ручная сверка',self.tf('Катушка “{name}” действительно использовалась для выбранного задания? Остаток не изменится.',name=name)):
   try:o.assign_for_review(self.db,job,self.selected);self.render()
   except Exception as e:self.showwarning('Сверка',str(e))
 def correct(self):
  job=self.selected_job()
  if not job:return
  dialog=tk.Toplevel(self.root);dialog.title(self.t('Исправить расход'));dialog.configure(bg=PANEL);dialog.transient(self.root);dialog.resizable(False,False)
  frame=tk.Frame(dialog,bg=PANEL,padx=24,pady=20);frame.pack(fill='both',expand=True)
  self.label(frame,'Правильный расход, г',bg=PANEL,font=(FONT,12,'bold'),anchor='w').pack(fill='x')
  self.label(frame,'Остаток изменится только на разницу.\nПеред записью проверьте данные.',bg=PANEL,fg=MUTED,justify='left',anchor='w').pack(fill='x',pady=(8,12))
  value=tk.StringVar();entry=tk.Entry(frame,textvariable=value,bg=color('#303030'),fg=TEXT,insertbackground=TEXT,relief='flat',font=(FONT,12),width=24);entry.pack(ipady=7,fill='x');entry.focus_set()
  def prepare():
   target=value.get();dialog.destroy()
   def ready(plan):
    prompt=self.tf('Задание: {title}\nРасход: {previous:.2f} → {target:.2f} g\nОстаток: {old} → {new} g\n\nЗаписать изменение в Bambu Cloud?\nНе меняйте остаток в других приложениях во время записи.',**plan)
    if self.askyesno('Подтверждение корректировки',prompt):
     self.background(lambda d:writer.correction_submit(d,plan,writer.Cloud()),lambda _: (self.sync(force_export=True),self.showinfo('Готово','Корректировка сохранена и проверена.')))
   self.background(lambda d:writer.correction_preview(d,job,target,writer.Cloud()),ready)
  buttons=tk.Frame(frame,bg=PANEL);buttons.pack(fill='x',pady=(16,0));self.button(buttons,'Проверить',prepare,True).pack(side='left');self.button(buttons,'Отмена',dialog.destroy).pack(side='left',padx=8);dialog.bind('<Return>',lambda e:prepare());dialog.bind('<Escape>',lambda e:dialog.destroy())
 def attach_gcode(self):
  job=self.selected_job()
  if not job:return
  row=self.db.execute('SELECT state,title FROM jobs WHERE id=?',(job,)).fetchone()
  if not row or row['state']!='running':self.showinfo(TITLE,'Выберите активное задание, обнаруженное Companion.');return
  path=filedialog.askopenfilename(title=self.t('Выберите G-code активной печати'),filetypes=[(self.t('G-code / 3MF'),'*.gcode *.3mf'),(self.t('Все файлы'),'*.*')],parent=self.root)
  if not path:return
  prompt=self.tf('Вы подтверждаете, что выбран именно тот нарезанный файл, который отправлен для задания “{title}”?\n\nСовпадение имени недостаточно. После отмены оценка потребует ручного подтверждения.',title=row['title'])
  if not self.askyesno('Подтверждение файла',prompt):return
  self.background(lambda d:o.attach_gcode(d,job,path,True),lambda _:self.showinfo('G-code','Карта расхода сохранена. При отмене проверьте предложенную оценку.'))
 def review(self):
  job=self.selected_job()
  if not job:return
  def ready(plan):
   s=self.items.get(plan['spool_id'],{});n=s.get('note') or s.get('filamentName') or 'Катушка'
   prompt=self.tf('Задание: {title}\nКатушка: {spool}\n{usage_label}: {grams:.2f} g\nМетод: {method}\nОстаток: {old} → {new} g\n\nЗаписать новый остаток в Bambu Cloud?\n\nПри параллельном изменении в Studio или Handy возможен конфликт. Не меняйте остаток во время записи.',title=plan['title'],spool=n,usage_label=self.t('Примерный расход' if plan['partial'] else 'Оценка слайсера'),grams=plan['grams'],method=plan['method'],old=plan['old'],new=plan['new'])
   if self.askyesno('Подтверждение списания',prompt):
    self.background(lambda d:writer.submit(d,plan,writer.Cloud()),lambda result:(self.sync(force_export=True),self.showinfo('Готово',('Дробный расход сохранён локально; целый остаток пока не изменился.' if result['old']==result['new'] else 'Облако вернуло новый остаток. Проверьте его в Bambu Studio и Handy.'))))
  self.background(lambda d:writer.preview(d,job,writer.Cloud()),ready)
 def check_first(self):
  job=self.selected_job()
  if job and self.askyesno('Подтверждение сверки','Вы проверили, что новый остаток совпадает в Bambu Studio и Bambu Handy?'):
   try:writer.confirm_first_check(self.db,job);self.render()
   except Exception as e:self.showwarning('Сверка',str(e))
 def resolve(self):
  job=self.selected_job()
  if not job:return
  answer=self.askyesnocancel('Неясная операция','Проверьте остаток в Bambu Studio и Handy.\n\nДа — остаток соответствует значению после списания.\nНет — остаток остался прежним.\nОтмена — проверить позже.\n\nАвтоматической повторной отправки не будет.')
  if answer is not None:
   fn=writer.correction_review if self.db.execute("SELECT 1 FROM corrections WHERE job_id=? AND state='uncertain'",(job,)).fetchone() else writer.review_uncertain
   self.background(lambda d:fn(d,job,writer.Cloud(),answer),lambda _:self.showinfo('Сверка','Операция закрыта; повторная отправка заблокирована.'))
 def toggle_auto(self):
  enabled=not bool(self.auto_var.get())
  if enabled and o.meta(self.db,'first_verified')!='1':
   self.showinfo('Автоматический учёт','Сначала подтвердите первое списание и проверьте остаток в Bambu Studio и Handy.');return
  if enabled and not self.askyesno('Автоматический учёт','Включить списание новых завершённых заданий?\n\nВо время записи не меняйте остаток этой катушки в Studio или Handy: облако не поддерживает защиту от одновременного изменения.'):
   return
  try:writer.set_auto(self.db,enabled)
  except Exception as e:self.showwarning('Автоматический учёт',str(e))
  self.render()
 def _export_inventory(self,db,force=False,manual=False):
  enabled=o.meta(db,'inventory_export_enabled','1')=='1'
  folder=o.meta(db,'inventory_export_folder') or str(inventory.default_export_dir())
  if not enabled and not manual:
   interval=int(o.meta(db,'inventory_export_interval','30') or '30')
   if interval not in (15,30,60):interval=30
   previous=o.meta(db,'inventory_export_generated_at')
   try:expired=not previous or (time.time()-datetime.fromisoformat(previous.replace('Z','+00:00')).timestamp())>=interval*60
   except (TypeError,ValueError,OverflowError):expired=True
   if expired or o.meta(db,'cloud')!='ok':
    try:inventory.mark_stale(folder)
    except Exception:pass
   with db:o.put(db,'inventory_export_status','disabled')
   return False
  if o.meta(db,'cloud')!='ok' or not o.meta(db,'last_sync'):
   exists=inventory.mark_stale(folder)
   with db:o.put(db,'inventory_export_status','stale' if exists else 'error')
   return False
  interval=int(o.meta(db,'inventory_export_interval','30') or '30')
  if interval not in (15,30,60):interval=30
  previous=o.meta(db,'inventory_export_generated_at')
  if previous and not force:
   try:
    elapsed=(time.time()-datetime.fromisoformat(previous.replace('Z','+00:00')).timestamp())/60
    if elapsed<interval:return False
   except (TypeError,ValueError,OverflowError):pass
  try:
   rows=[json.loads(r['payload']) for r in db.execute('SELECT payload FROM spools ORDER BY rowid')]
   result=inventory.export_snapshot(rows,o.meta(db,'last_sync'),o.meta(db,'cloud'),folder,interval_minutes=interval)
   with db:
    o.put(db,'inventory_export_generated_at',result['generated_at'])
    o.put(db,'inventory_export_last_sync',o.meta(db,'last_sync'))
    o.put(db,'inventory_export_status',result['freshness'])
    o.put(db,'inventory_export_count',result['count'])
   return True
  except Exception as e:
   exists=inventory.mark_stale(folder)
   with db:
    o.put(db,'inventory_export_status','stale' if exists else 'error')
    o.event(db,'WARN','Экспорт библиотеки не выполнен; предыдущие файлы сохранены ('+type(e).__name__+')')
   return False
 def sync(self,force_export=False,manual_export=False,allow_auto_write=True):
  if self.busy:return
  if manual_export:allow_auto_write=False
  self.busy=True;self.status.set('Облако: синхронизация…');notice=[]
  def work():
   db=None;sync_ok=False;force=force_export or self.inventory_startup_pending;auto_write=False;write_attempted=False
   try:
    db=o.connect()
    try:
     known={r[0] for r in db.execute("SELECT id FROM jobs WHERE state IN ('proposed','review','partial_review','failed')")};o.poll(db)
     sync_ok=True
     for item in db.execute("SELECT id,title,state FROM jobs WHERE state IN ('proposed','review','partial_review','failed')"):
      if item['id'] not in known:notice.append(('Проверьте задание',item['title'] or 'Новое задание'))
     if allow_auto_write and o.meta(db,'auto_enabled')=='1' and o.meta(db,'first_verified')=='1' and not self.op_busy:
      ready=list(db.execute("SELECT id FROM jobs WHERE state IN ('proposed','partial_auto') ORDER BY start"))
      for row in ready:
       if o.meta(db,'auto_enabled')!='1':break
       try:
        plan=writer.preview(db,row['id'],writer.Cloud());write_attempted=True;writer.submit(db,plan,writer.Cloud(),require_auto=True);notice.append(('Списание выполнено',plan['title']));auto_write=True;force=True
       except Exception as e:
        with db:o.put(db,'auto_enabled','0');o.event(db,'ERROR','Автоматический учёт остановлен: '+str(e))
        notice.append(('Нужна сверка',str(e)));break
     if write_attempted:
      try:o.poll(db);sync_ok=True
      except Exception:sync_ok=False
    except Exception:
     sync_ok=False
    if sync_ok:
     self._export_inventory(db,force=force,manual=manual_export)
    else:
     folder=o.meta(db,'inventory_export_folder') or str(inventory.default_export_dir())
     try:exists=inventory.mark_stale(folder)
     except Exception:exists=False
     state='stale' if exists else 'error'
     if o.meta(db,'inventory_export_enabled','1')!='1' and not manual_export:state='disabled'
     with db:o.put(db,'inventory_export_status',state)
   finally:
    if db:db.close()
    try:self.root.after(0,lambda:self.finished(notice,sync_ok))
    except RuntimeError:pass
  threading.Thread(target=work,daemon=True).start()
 def finished(self,notice=None,sync_ok=False):
  self.busy=False
  if sync_ok:self.inventory_startup_pending=False
  self.refresh_inventory_status();self.render()
  for title,msg in (notice or []):
   try:self.tray.notify(msg,title)
   except Exception:pass
 def periodic(self):
  if not self.quitting:self.root.after(120000,self.periodic);self.sync()
 def hide(self):self.root.withdraw()
 def show(self):self.root.deiconify();self.root.lift();self.root.focus_force()
 def tray_open(self,*_):self.root.after(0,self.show)
 def tray_quit(self,*_):self.root.after(0,self.quit)
 def quit(self):self.quitting=True;self.telemetry_stop.set();self.tray.stop();self.db.close();self.root.destroy()
 def run(self):
  if self.preview:
   self.root.update_idletasks()
   try:
    bounds=[int(v) for v in os.environ.get('BFC_PREVIEW_BOUNDS','-1800,140,1100,760').split(',')]
    if len(bounds)==4:
     user=ctypes.windll.user32;user.GetAncestor.argtypes=[ctypes.c_void_p,ctypes.c_uint];user.GetAncestor.restype=ctypes.c_void_p
     user.SetWindowPos.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_uint];user.SetWindowPos.restype=ctypes.c_int
     user.ShowWindow.argtypes=[ctypes.c_void_p,ctypes.c_int];user.ShowWindow.restype=ctypes.c_int
     user.GetWindowLongW.argtypes=[ctypes.c_void_p,ctypes.c_int];user.GetWindowLongW.restype=ctypes.c_long
     user.SetWindowLongW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_long];user.SetWindowLongW.restype=ctypes.c_long
     hwnd=user.GetAncestor(self.root.winfo_id(),2) or self.root.winfo_id()
     user.SetWindowLongW(hwnd,-20,user.GetWindowLongW(hwnd,-20)|0x08000000)
     self.root.deiconify();self.root.update_idletasks()
     user.SetWindowPos(hwnd,None,*bounds,0x0010|0x0040)
     user.ShowWindow(hwnd,4)
   except (ValueError,OSError):self.root.deiconify()
  self.root.mainloop()
if __name__=='__main__':
 kernel=ctypes.windll.kernel32;kernel.CreateMutexW.restype=ctypes.c_void_p;mutex=kernel.CreateMutexW(None,False,'Local\\BambuFilamentObserverPreview' if os.environ.get('BFC_PREVIEW') else 'Local\\BambuFilamentObserverApp')
 if kernel.GetLastError()==183:
  if not os.environ.get('BFC_PREVIEW'):
   hwnd=ctypes.windll.user32.FindWindowW(None,TITLE)
   if hwnd:ctypes.windll.user32.ShowWindow(hwnd,9);ctypes.windll.user32.SetForegroundWindow(hwnd)
  sys.exit(0)
 App('--background' in sys.argv).run()
