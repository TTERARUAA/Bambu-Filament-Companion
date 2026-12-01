import ctypes,json,os,sys,threading,time,tkinter as tk
from tkinter import ttk,messagebox,filedialog,font as tkfont
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'vendor'))
from PIL import Image,ImageDraw,ImageTk
import pystray
import observer as o
import writer
import telemetry
import wheel

TITLE='Bambu Filament Companion'
BG='#1a1a1a'; PANEL='#222222'; ROW='#151515'; LINE='#363636'; TEXT='#eeeeee'; MUTED='#aaaaaa'; GREEN='#2cad00'; HOVER='#34c400'; WARN='#ed7417'
FONT='HarmonyOS Sans SC'

def rounded(c,x0,y0,x1,y1,r,fill):
 return c.create_polygon(x0+r,y0,x1-r,y0,x1,y0,x1,y0+r,x1,y1-r,x1,y1,x1-r,y1,x0+r,y1,x0,y1,x0,y1-r,x0,y0+r,x0,y0,fill=fill,outline='',smooth=True,splinesteps=16)

def round_image(width,height,radius,fill,bg=None):
 scale=4;im=Image.new('RGBA',(width*scale,height*scale),(0,0,0,0));draw=ImageDraw.Draw(im)
 draw.rounded_rectangle((0,0,width*scale-1,height*scale-1),radius=radius*scale,fill=fill)
 return ImageTk.PhotoImage(im.resize((width,height),Image.Resampling.LANCZOS))

def toggle_image(on):
 scale=4;im=Image.new('RGBA',(46*scale,26*scale),(0,0,0,0));draw=ImageDraw.Draw(im)
 draw.rounded_rectangle((0,0,46*scale-1,26*scale-1),radius=13*scale,fill=GREEN if on else '#525252')
 x=25 if on else 4;draw.ellipse((x*scale,4*scale,(x+17)*scale,(21)*scale),fill='#ffffff')
 return ImageTk.PhotoImage(im.resize((46,26),Image.Resampling.LANCZOS))

class RoundButton(tk.Canvas):
 def __init__(self,parent,text,command,primary=False):
  self.base=GREEN if primary else '#303030';self.hover=HOVER if primary else '#414141';self.command=command;self.text=text
  width=tkfont.Font(family=FONT,size=10).measure(text)+30
  super().__init__(parent,width=width,height=36,bg=parent.cget('bg'),highlightthickness=0,bd=0,cursor='hand2',takefocus=1)
  self.paint(self.base);self.bind('<Enter>',lambda e:self.paint(self.hover));self.bind('<Leave>',lambda e:self.paint(self.base));self.bind('<Button-1>',lambda e:command());self.bind('<Return>',lambda e:command());self.bind('<space>',lambda e:command())
 def paint(self,color):
  self.delete('all');w=int(self.cget('width'));self.image=round_image(w,36,11,color);self.create_image(0,0,image=self.image,anchor='nw');self.create_text(w//2,18,text=self.text,fill='white',font=(FONT,10))
class App:
 def __init__(self,hidden=False):
  self.root=tk.Tk();self.root.title(TITLE);self.root.geometry('1050x700');self.root.minsize(780,550);self.root.configure(bg=BG)
  self.root.update_idletasks();self.root.after(150,self.dark_titlebar);self.root.bind('<FocusIn>',self.refresh_titlebar,add='+')
  self.db=o.connect();self.items={};self.selected=None;self.busy=False;self.op_busy=False;self.quitting=False;self.view='spools';self.row_widgets=[];self.geometry_timer=None
  geometry=o.meta(self.db,'window_geometry')
  if geometry:
   try:self.root.geometry(geometry)
   except tk.TclError:pass
  self.root.bind('<Configure>',self.remember_geometry,add='+')
  self.search=tk.StringVar();self.material=tk.StringVar(value='Все материалы');self.search.trace_add('write',lambda *_:self.render_spools())
  self.wheel=wheel.WheelRouter(self.root);self.setup_style();self.build()
  icon=Image.new('RGBA',(64,64),(0,0,0,0));d=ImageDraw.Draw(icon);d.ellipse((3,3,61,61),fill=GREEN);d.ellipse((18,18,46,46),fill=BG);d.ellipse((27,27,37,37),fill=GREEN)
  self.tray=pystray.Icon('BambuFilamentCompanion',icon,TITLE,pystray.Menu(pystray.MenuItem('Открыть',self.tray_open,default=True),pystray.MenuItem('Выход',self.tray_quit)))
  self.tray.run_detached();self.root.protocol('WM_DELETE_WINDOW',self.hide);self.render()
  self.telemetry_stop=threading.Event()
  if not os.environ.get('BFC_PREVIEW'):threading.Thread(target=telemetry.run,args=(self.telemetry_stop,),daemon=True).start()
  if hidden:self.root.withdraw()
  if not os.environ.get('BFC_PREVIEW'):
   self.root.after(400,self.sync);self.root.after(120000,self.periodic)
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
   dwm.DwmSetWindowAttribute.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_void_p,ctypes.c_uint];dwm.DwmSetWindowAttribute.restype=ctypes.c_long
   hwnd=user.GetParent(self.root.winfo_id());value=ctypes.c_int(1)
   result=dwm.DwmSetWindowAttribute(hwnd,20,ctypes.byref(value),ctypes.sizeof(value))
   if result!=0:dwm.DwmSetWindowAttribute(hwnd,19,ctypes.byref(value),ctypes.sizeof(value))
   user.SetWindowPos(hwnd,None,0,0,0,0,0x0020|0x0002|0x0001|0x0004|0x0010)
  except Exception:pass
 def refresh_titlebar(self,event):
  if event.widget is self.root:self.root.after(80,self.dark_titlebar)
 def setup_style(self):
  s=ttk.Style();s.theme_use('clam');s.configure('Treeview',background=ROW,fieldbackground=ROW,foreground=TEXT,rowheight=38,borderwidth=0,font=(FONT,10));s.map('Treeview',background=[('selected','#32532b')],foreground=[('selected','#ffffff')]);s.configure('Treeview.Heading',background=PANEL,foreground=TEXT,relief='flat',font=(FONT,9,'bold'));s.configure('TCombobox',fieldbackground='#303030',background='#303030',foreground=TEXT,arrowcolor=TEXT);s.map('TCombobox',fieldbackground=[('readonly','#303030')],foreground=[('readonly',TEXT)]);s.configure('Vertical.TScrollbar',background='#505050',troughcolor=ROW,arrowcolor=ROW,borderwidth=0,arrowsize=0,width=7);s.map('Vertical.TScrollbar',background=[('active','#696969')])
 def label(self,p,text='',fg=TEXT,bg=BG,font=None,**kw):return tk.Label(p,text=text,fg=fg,bg=bg,font=font or (FONT,10),**kw)
 def button(self,p,text,fn,primary=False,**kw):
  return RoundButton(p,text,fn,primary)
 def build(self):
  top=tk.Frame(self.root,bg='#303033',height=54);top.pack(fill='x');top.pack_propagate(False)
  self.label(top,'Bambu Filament Companion',bg='#303033',font=(FONT,14,'bold')).pack(side='left',padx=20)
  self.label(top,'Неофициальное дополнение',fg='#bbbbbb',bg='#303033',font=(FONT,9)).pack(side='left')
  self.status=tk.StringVar(value='Синхронизация…');tk.Label(top,textvariable=self.status,fg='#c5c5c5',bg='#303033',font=(FONT,9)).pack(side='right',padx=20)
  body=tk.Frame(self.root,bg=BG);body.pack(fill='both',expand=True)
  side=tk.Frame(body,bg=PANEL,width=188);side.pack(side='left',fill='y');side.pack_propagate(False)
  self.label(side,'Филамент',bg=PANEL,font=(FONT,12,'bold'),anchor='w').pack(fill='x',padx=20,pady=(24,13))
  self.nav={}
  for key,name in [('spools','Катушки'),('jobs','Задания и расход'),('logs','Журнал'),('account','Аккаунт')]:
   b=tk.Button(side,text=name,anchor='w',command=lambda k=key:self.switch(k),font=(FONT,10),bd=0,relief='flat',fg=TEXT,activeforeground='white',activebackground='#414141',padx=12,pady=9,cursor='hand2');b.pack(fill='x',padx=10,pady=2);self.nav[key]=b
  self.ext=tk.StringVar(value='Катушка не выбрана');self.label(side,'Текущая EXT',fg=MUTED,bg=PANEL,font=(FONT,9),anchor='w').pack(fill='x',padx=20,pady=(30,5));tk.Label(side,textvariable=self.ext,fg=TEXT,bg=PANEL,font=(FONT,10),wraplength=145,justify='left',anchor='w').pack(fill='x',padx=20)
  self.partial_label=tk.StringVar(value='Прерванные: выключено');self.partial_button=tk.Label(side,textvariable=self.partial_label,bg='#303030',fg=TEXT,font=(FONT,9),anchor='w',padx=10,pady=8,cursor='hand2',wraplength=145,justify='left');self.partial_button.pack(fill='x',padx=10,pady=(18,0));self.partial_button.bind('<Button-1>',lambda e:self.partial_menu())
  self.shell=tk.Frame(body,bg=BG);self.shell.pack(side='left',fill='both',expand=True,padx=22,pady=18)
  self.title=self.label(self.shell,'Катушки',font=(FONT,16,'bold'),anchor='w');self.title.pack(fill='x')
  self.subtitle=tk.StringVar();tk.Label(self.shell,textvariable=self.subtitle,bg=BG,fg=MUTED,font=(FONT,9),anchor='w').pack(fill='x',pady=(3,12))
  self.content=tk.Frame(self.shell,bg=BG)
  self.pages={k:tk.Frame(self.content,bg=BG) for k in ('spools','jobs','logs','account')}
  self.build_spools();self.build_jobs();self.build_logs();self.build_account()
  foot=tk.Frame(self.shell,bg=BG);foot.pack(side='bottom',fill='x',pady=(12,0))
  self.content.pack(fill='both',expand=True)
  self.auto_var=tk.IntVar(value=0);self.togglebox=tk.Frame(foot,bg=BG,cursor='hand2',takefocus=1);self.togglebox.pack(side='left')
  self.togglecanvas=tk.Canvas(self.togglebox,width=46,height=26,bg=BG,highlightthickness=0);self.togglecanvas.pack(side='left')
  self.auto_text=tk.StringVar(value='Автоучёт выключен');self.autolabel=tk.Label(self.togglebox,textvariable=self.auto_text,bg=BG,fg=TEXT,font=(FONT,10),padx=8);self.autolabel.pack(side='left')
  for widget in (self.togglebox,self.togglecanvas,self.autolabel):widget.bind('<Button-1>',lambda e:self.toggle_auto())
  self.togglebox.bind('<Return>',lambda e:self.toggle_auto());self.togglebox.bind('<space>',lambda e:self.toggle_auto())
  self.foot=tk.StringVar(value='Режим наблюдения');tk.Label(foot,textvariable=self.foot,bg=BG,fg=MUTED,font=(FONT,9),anchor='e').pack(side='right')
  self.switch('spools')
 def build_spools(self):
  p=self.pages['spools'];bar=tk.Frame(p,bg=BG);bar.pack(fill='x',pady=(0,12))
  self.label(bar,'Поиск',fg=MUTED,font=(FONT,9)).pack(side='left',padx=(0,8))
  searchbox=tk.Canvas(bar,bg=BG,width=220,height=36,highlightthickness=0,bd=0);searchbox.pack(side='left',padx=(0,10));searchbox.image=round_image(220,36,10,'#303030');searchbox.create_image(0,0,image=searchbox.image,anchor='nw')
  field=tk.Entry(searchbox,textvariable=self.search,bg='#303030',fg=TEXT,insertbackground=TEXT,relief='flat',font=(FONT,10),highlightthickness=0,bd=0);searchbox.create_window(110,18,window=field,width=198,height=24)
  self.filterbutton=RoundButton(bar,'Все материалы  ▾',self.open_filter);self.filterbutton.pack(side='left');self.filter_values=['Все материалы']
  self.button(bar,'Обновить',self.sync).pack(side='right')
  header=tk.Frame(p,bg='#272727',height=36);header.pack(fill='x');header.pack_propagate(False)
  self.label(header,'Филамент',bg='#272727',font=(FONT,9,'bold'),anchor='w').pack(side='left',padx=16,fill='x',expand=True)
  self.label(header,'Остаток',bg='#272727',font=(FONT,9,'bold'),width=20,anchor='w').pack(side='right')
  box=tk.Frame(p,bg=ROW,highlightbackground=LINE,highlightthickness=1)
  self.canvas=tk.Canvas(box,bg=ROW,highlightthickness=0,yscrollincrement=12);v=ttk.Scrollbar(box,orient='vertical',command=self.canvas.yview);self.canvas.configure(yscrollcommand=v.set);v.pack(side='right',fill='y');self.canvas.pack(side='left',fill='both',expand=True)
  self.list=tk.Frame(self.canvas,bg=ROW);self.win=self.canvas.create_window((0,0),window=self.list,anchor='nw');self.list.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')));self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfigure(self.win,width=e.width));self.wheel.register(self.canvas)
  bottom=tk.Frame(p,bg=BG);bottom.pack(side='bottom',fill='x',pady=(12,0));self.button(bottom,'Выбрать для EXT',self.choose,True).pack(side='left');self.label(bottom,'Выберите катушку до начала печати',fg=MUTED,font=(FONT,9)).pack(side='left',padx=14)
  box.pack(fill='both',expand=True)
 def table(self,p,cols,widths):
  t=ttk.Treeview(p,columns=[x[0] for x in cols],show='headings',selectmode='browse');v=ttk.Scrollbar(p,orient='vertical',command=t.yview);t.configure(yscrollcommand=v.set)
  self.wheel.register(t)
  for (key,title),w in zip(cols,widths):t.heading(key,text=title);t.column(key,width=w,minwidth=70,stretch=True)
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
  self.device_choice=tk.StringVar();self.device_button=RoundButton(p,'Выберите принтер  ▾',self.open_device_menu);self.device_button.pack(anchor='w');self.device_map={}
  self.button(p,'Выбрать принтер',self.choose_device).pack(anchor='w',pady=(10,0))
  self.label(p,'Список строится по доступной истории и привязкам; он может быть неполным.',fg=MUTED,anchor='w').pack(fill='x',pady=(8,0))
 def open_studio(self):
  paths=[Path(os.environ.get('PROGRAMFILES',''))/'Bambu Studio'/'bambu-studio.exe',Path(os.environ.get('LOCALAPPDATA',''))/'Programs'/'Bambu Studio'/'bambu-studio.exe']
  p=next((p for p in paths if p.is_file()),None)
  if not p:messagebox.showinfo(TITLE,'Откройте Bambu Studio через её ярлык.');return
  os.startfile(str(p))
 def open_device_menu(self):
  menu=tk.Menu(self.root,tearoff=False,bg='#292929',fg=TEXT,activebackground='#3b3b3b',activeforeground=TEXT,bd=0,font=(FONT,10))
  for label in self.device_map:menu.add_command(label=label,command=lambda v=label:self.pick_device(v))
  if not self.device_map:menu.add_command(label='Принтеры не найдены',state='disabled')
  menu.tk_popup(self.device_button.winfo_rootx(),self.device_button.winfo_rooty()+38)
 def pick_device(self,label):
  self.device_choice.set(label);self.device_button.text=label+'  ▾';self.device_button.configure(width=tkfont.Font(family=FONT,size=10).measure(self.device_button.text)+30);self.device_button.paint(self.device_button.base)
 def choose_device(self):
  device=self.device_map.get(self.device_choice.get())
  if not device:messagebox.showinfo(TITLE,'Выберите принтер из списка.');return
  if device==o.meta(self.db,'selected_device_id'):return
  try:o.choose_device(self.db,device);self.render();self.sync();messagebox.showinfo(TITLE,'Принтер выбран. Канал прогресса переподключится автоматически.')
  except Exception as e:messagebox.showwarning('Принтер',str(e))
 def switch(self,k):
  self.view=k
  for key,p in self.pages.items():p.pack_forget();self.nav[key].configure(bg='#383838' if key==k else PANEL)
  self.pages[k].pack(fill='both',expand=True)
  self.title.config(text={'spools':'Катушки','jobs':'Задания и расход','logs':'Журнал','account':'Аккаунт Bambu Lab'}[k])
  self.subtitle.set({'spools':'Облачный Filament Manager · физические катушки','jobs':'Новые задания и операции после включения наблюдения','logs':'Синхронизация и состояние приложения','account':'Подключение и принтер Companion'}[k])
 def open_filter(self):
  menu=tk.Menu(self.root,tearoff=False,bg='#292929',fg=TEXT,activebackground='#3b3b3b',activeforeground=TEXT,bd=0,font=(FONT,10))
  for value in self.filter_values:menu.add_command(label=value,command=lambda v=value:self.apply_filter(v))
  menu.tk_popup(self.filterbutton.winfo_rootx(),self.filterbutton.winfo_rooty()+38)
 def apply_filter(self,value):
  self.material.set(value);self.filterbutton.text=value+'  ▾';self.filterbutton.paint(self.filterbutton.base);self.render_spools()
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
   active=sid==self.selected; bg='#283428' if active else ROW
   row=tk.Frame(self.list,bg=bg,height=75,highlightbackground=LINE,highlightthickness=1);row.pack(fill='x');row.pack_propagate(False)
   color=str(s.get('color') or '#777777')[:7]
   if len(color)!=7 or not color.startswith('#'):color='#777777'
   sw=tk.Canvas(row,bg=bg,width=40,height=40,highlightthickness=0);sw.pack(side='left',padx=(16,12))
   try:sw.image=round_image(40,40,11,color)
   except (ValueError,tk.TclError):sw.image=round_image(40,40,11,'#777777')
   sw.create_image(0,0,image=sw.image,anchor='nw')
   details=tk.Frame(row,bg=bg);details.pack(side='left',fill='both',expand=True,pady=10)
   name=' '.join(str(x) for x in (s.get('filamentVendor'),s.get('filamentName') or s.get('filamentType')) if x)
   self.label(details,name or 'Неизвестный материал',bg=bg,anchor='w',font=(FONT,10,'bold')).pack(fill='x')
   self.label(details,(s.get('note') or 'Без примечания')+'  ·  '+str(s.get('color') or ''),bg=bg,fg=MUTED,anchor='w',font=(FONT,9)).pack(fill='x')
   right=tk.Frame(row,bg=bg,width=160);right.pack(side='right',fill='y',padx=(10,16),pady=13);right.pack_propagate(False)
   weight=s.get('netWeight');total=s.get('totalNetWeight');self.label(right,f'{weight if weight is not None else "—"} г / {total if total is not None else "—"} г',bg=bg,anchor='w',font=(FONT,10)).pack(fill='x')
   progress=tk.Canvas(right,width=145,height=9,bg=bg,highlightthickness=0);progress.pack(anchor='w',pady=5);progress.track=round_image(145,9,5,'#343434');progress.create_image(0,0,image=progress.track,anchor='nw')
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
   self.ext.set('Выбор Studio изменился\nВыберите катушку вручную')
  elif o.meta(self.db,'ext_sync_enabled')!='1' and o.meta(self.db,'ext_status')=='conflict':
   self.ext.set('Катушка в облаке отличается\nВыберите катушку вручную')
  elif o.meta(self.db,'ext_sync_enabled')=='1':
   state=o.meta(self.db,'ext_status');label={'confirmed':'Облако подтверждено','manual':'Выбрана вручную','offline':'Нет связи: не подтверждена','ambiguous':'Неоднозначная привязка','unbound':'Внешняя катушка отвязана'}.get(state,'Ожидание синхронизации')
   if state in ('confirmed','manual') and s:self.ext.set((s.get('note') or s.get('filamentName') or 'Катушка')+'\n'+str(s.get('netWeight','?'))+' г\n'+label)
   else:self.ext.set(label)
  else:self.ext.set(((s.get('note') or s.get('filamentName') or 'Катушка')+'\n'+str(s.get('netWeight','?'))+' г\n' if s else '')+'Автовыбор выключен')
  cloud=o.meta(self.db,'cloud');last=o.meta(self.db,'last_sync');self.status.set(('Облако подключено' if cloud=='ok' else 'Нет связи с облаком' if cloud=='error' else 'Подключение…')+('  ·  '+last[11:16]+' UTC' if last else ''))
  self.account_state.set('Облачная сессия подключена' if cloud=='ok' else 'Нет подтверждённого подключения к облаку')
  ids={r[0] for r in self.db.execute("SELECT DISTINCT device_id FROM jobs WHERE device_id!=''")};ids.update(str(v.get('devId')) for v in self.items.values() if v.get('devId'))
  self.device_map={}
  for n,device in enumerate(sorted(ids),1):
   names=[v.get('deviceName') for v in self.items.values() if str(v.get('devId') or '')==device and v.get('deviceName')];self.device_map[(names[0] if names else 'Принтер из истории')+f' · {n}']=device
  chosen=o.meta(self.db,'selected_device_id') or (next(iter(ids)) if len(ids)==1 else '')
  self.pick_device(next((label for label,did in self.device_map.items() if did==chosen),'Выберите принтер'))
  auto=o.meta(self.db,'auto_enabled')=='1';self.auto_var.set(1 if auto else 0);self.auto_text.set('Автоучёт включён' if auto else 'Автоучёт выключен');self.togglecanvas.delete('all');self.toggleimage=toggle_image(auto);self.togglecanvas.create_image(0,0,image=self.toggleimage,anchor='nw')
  self.foot.set('Первая запись не проверена' if o.meta(self.db,'first_verified')!='1' else ('Прогресс принтера подключён' if o.meta(self.db,'telemetry_status')=='connected' else 'Прогресс принтера недоступен'))
  self.partial_label.set({'off':'Прерванные: выключено','manual':'Прерванные: вручную','auto':'Прерванные: автоматически'}.get(o.meta(self.db,'partial_mode','off'),'Прерванные: выключено'))
  for t in (self.jobs,self.logs):
   for i in t.get_children():t.delete(i)
  names={'running':'Печать','proposed':'Ожидает подтверждения','review':'Нужна сверка','failed':'Отмена / ошибка','uncertain':'Результат неизвестен','applied':'Списано','reviewed_no_retry':'Проверено вручную','partial_auto':'Оценка · авто','partial_review':'Оценка · подтвердить'}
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
  self.tray.menu=pystray.Menu(pystray.MenuItem('Открыть',self.tray_open,default=True),pystray.MenuItem('Выбрать EXT',pystray.Menu(*opts)) if opts else pystray.MenuItem('Катушки загружаются',None,enabled=False),pystray.MenuItem('Выход',self.tray_quit));self.tray.update_menu()
 def select_from_tray(self,sid):self.selected=sid;self.root.after(0,self.choose)
 def choose(self):
  if not self.selected or self.selected not in self.items:messagebox.showinfo(TITLE,'Выберите строку физической катушки.');return
  s=self.items[self.selected];n=s.get('note') or s.get('filamentName') or ''
  if messagebox.askyesno('Выбор EXT',f'Выбрать «{n}» для следующих заданий?\nОстаток: {s.get("netWeight","?")} г\n\nПривязка уже начатых заданий сохранится.'):
   o.select_spool(self.db,self.selected);self.render()
 def selected_job(self):
  rows=self.jobs.selection()
  if not rows:messagebox.showinfo(TITLE,'Выберите задание в списке.');return None
  return rows[0]
 def job_details(self):
  job=self.selected_job()
  if not job:return
  j=self.db.execute('SELECT * FROM jobs WHERE id=?',(job,)).fetchone();e=self.db.execute('SELECT * FROM estimates WHERE job_id=?',(job,)).fetchone();w=self.db.execute('SELECT * FROM writes WHERE job_id=?',(job,)).fetchone()
  s=self.items.get(j['spool_id'],{});lines=['Задание: '+(j['title'] or '—'),'Состояние: '+j['state'],'Катушка: '+(s.get('note') or s.get('filamentName') or 'не определена'),'Плановый расход: '+(f"{j['grams']:.2f} г" if j['grams'] is not None else 'неизвестен')]
  if j['status']==3:lines.append('Причина: отмена или ошибка (облако не уточнило)')
  if e:
   lines.extend([f"Примерный расход: {e['grams']:.2f} г",'Метод: '+e['detail'],'Достоверность: '+e['confidence'],f"Слой: {e['layer'] if e['layer'] is not None else '—'} / {e['total_layers'] if e['total_layers'] is not None else '—'}",f"Прогресс: {str(e['percent'])+' %' if e['percent'] is not None else 'неизвестен'}"])
  if w:lines.append(f"Остаток: {w['old_weight']:g} → {w['new_weight']:g} г; {w['state']}")
  profile=self.db.execute('SELECT sha256,total,diameter,density,source FROM gcode_profiles WHERE job_id=?',(job,)).fetchone()
  if profile:lines.append(f"G-code SHA-256: {profile['sha256'][:16]}…; {profile['total']:.2f} г; диаметр {profile['diameter']:g} мм; плотность {profile['density']:g} г/см³"+(' (без подготовки)' if profile['source']=='user_confirmed_model_only' else ''))
  for c in self.db.execute('SELECT * FROM corrections WHERE job_id=? ORDER BY rowid',(job,)):
   lines.append(f"Корректировка: {c['previous_grams']:.2f} → {c['target_grams']:.2f} г; остаток {c['old_weight']:g} → {c['new_weight']:g} г; {c['state']}")
  lines.append(j['detail'] or '')
  messagebox.showinfo('Сведения о задании','\n'.join(lines))
 def background(self,fn,done):
  if self.op_busy:messagebox.showinfo(TITLE,'Дождитесь завершения операции.');return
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
   if err:messagebox.showwarning('Сверка',err)
   else:done(result)
  threading.Thread(target=work,daemon=True).start()
 def partial_menu(self):
  menu=tk.Menu(self.root,tearoff=False,bg='#292929',fg=TEXT,activebackground='#3b3b3b',activeforeground=TEXT,bd=0,font=(FONT,10))
  for label,mode in (('Автоматически, если данных достаточно','auto'),('После подтверждения','manual'),('Выключено','off')):
   menu.add_command(label=label,command=lambda m=mode:self.set_partial_mode(m))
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
   messagebox.showinfo(TITLE,'Сначала выберите строку катушки на вкладке «Катушки», затем вернитесь к заданию.');return
  s=self.items[self.selected];name=s.get('note') or s.get('filamentName') or ''
  if messagebox.askyesno('Ручная сверка',f'Катушка «{name}» действительно использовалась для выбранного задания? Остаток не изменится.'):
   try:o.assign_for_review(self.db,job,self.selected);self.render()
   except Exception as e:messagebox.showwarning('Сверка',str(e))
 def correct(self):
  job=self.selected_job()
  if not job:return
  dialog=tk.Toplevel(self.root);dialog.title('Исправить расход');dialog.configure(bg=PANEL);dialog.transient(self.root);dialog.resizable(False,False)
  frame=tk.Frame(dialog,bg=PANEL,padx=24,pady=20);frame.pack(fill='both',expand=True)
  self.label(frame,'Правильный расход, г',bg=PANEL,font=(FONT,12,'bold'),anchor='w').pack(fill='x')
  self.label(frame,'Остаток изменится только на разницу.\nПеред записью проверьте данные.',bg=PANEL,fg=MUTED,justify='left',anchor='w').pack(fill='x',pady=(8,12))
  value=tk.StringVar();entry=tk.Entry(frame,textvariable=value,bg='#303030',fg=TEXT,insertbackground=TEXT,relief='flat',font=(FONT,12),width=24);entry.pack(ipady=7,fill='x');entry.focus_set()
  def prepare():
   target=value.get();dialog.destroy()
   def ready(plan):
    if messagebox.askyesno('Подтверждение корректировки',f"Задание: {plan['title']}\nРасход: {plan['previous']:.2f} → {plan['target']:.2f} г\nОстаток: {plan['old']} → {plan['new']} г\n\nЗаписать изменение в Bambu Cloud?\nНе меняйте остаток в других приложениях во время записи."):
     self.background(lambda d:writer.correction_submit(d,plan,writer.Cloud()),lambda _:messagebox.showinfo('Готово','Корректировка сохранена и проверена.'))
   self.background(lambda d:writer.correction_preview(d,job,target,writer.Cloud()),ready)
  buttons=tk.Frame(frame,bg=PANEL);buttons.pack(fill='x',pady=(16,0));self.button(buttons,'Проверить',prepare,True).pack(side='left');self.button(buttons,'Отмена',dialog.destroy).pack(side='left',padx=8);dialog.bind('<Return>',lambda e:prepare());dialog.bind('<Escape>',lambda e:dialog.destroy())
 def attach_gcode(self):
  job=self.selected_job()
  if not job:return
  row=self.db.execute('SELECT state,title FROM jobs WHERE id=?',(job,)).fetchone()
  if not row or row['state']!='running':messagebox.showinfo(TITLE,'Выберите активное задание, обнаруженное Companion.');return
  path=filedialog.askopenfilename(title='Выберите G-code активной печати',filetypes=[('G-code / 3MF','*.gcode *.3mf'),('Все файлы','*.*')])
  if not path:return
  if not messagebox.askyesno('Подтверждение файла',f"Вы подтверждаете, что выбран именно тот нарезанный файл, который отправлен для задания «{row['title']}»?\n\nСовпадение имени недостаточно. После отмены оценка потребует ручного подтверждения."):return
  self.background(lambda d:o.attach_gcode(d,job,path,True),lambda _:messagebox.showinfo('G-code','Карта расхода сохранена. При отмене проверьте предложенную оценку.'))
 def review(self):
  job=self.selected_job()
  if not job:return
  def ready(plan):
   s=self.items.get(plan['spool_id'],{});n=s.get('note') or s.get('filamentName') or 'Катушка'
   if messagebox.askyesno('Подтверждение списания',f"Задание: {plan['title']}\nКатушка: {n}\n{'Примерный расход' if plan['partial'] else 'Оценка слайсера'}: {plan['grams']:.2f} г\nМетод: {plan['method']}\nОстаток: {plan['old']} → {plan['new']} г\n\nЗаписать новый остаток в Bambu Cloud?\n\nПри параллельном изменении в Studio или Handy возможен конфликт. Не меняйте остаток во время записи."):
    self.background(lambda d:writer.submit(d,plan,writer.Cloud()),lambda result:messagebox.showinfo('Готово',('Дробный расход сохранён локально; целый остаток пока не изменился.' if result['old']==result['new'] else 'Облако вернуло новый остаток. Проверьте его в Bambu Studio и Handy.')))
  self.background(lambda d:writer.preview(d,job,writer.Cloud()),ready)
 def check_first(self):
  job=self.selected_job()
  if job and messagebox.askyesno('Подтверждение сверки','Вы проверили, что новый остаток совпадает в Bambu Studio и Bambu Handy?'):
   try:writer.confirm_first_check(self.db,job);self.render()
   except Exception as e:messagebox.showwarning('Сверка',str(e))
 def resolve(self):
  job=self.selected_job()
  if not job:return
  answer=messagebox.askyesnocancel('Неясная операция','Проверьте остаток в Bambu Studio и Handy.\n\nДа — остаток соответствует значению после списания.\nНет — остаток остался прежним.\nОтмена — проверить позже.\n\nАвтоматической повторной отправки не будет.')
  if answer is not None:
   fn=writer.correction_review if self.db.execute("SELECT 1 FROM corrections WHERE job_id=? AND state='uncertain'",(job,)).fetchone() else writer.review_uncertain
   self.background(lambda d:fn(d,job,writer.Cloud(),answer),lambda _:messagebox.showinfo('Сверка','Операция закрыта; повторная отправка заблокирована.'))
 def toggle_auto(self):
  enabled=not bool(self.auto_var.get())
  if enabled and o.meta(self.db,'first_verified')!='1':
   messagebox.showinfo('Автоматический учёт','Сначала подтвердите первое списание и проверьте остаток в Bambu Studio и Handy.');return
  if enabled and not messagebox.askyesno('Автоматический учёт','Включить списание новых завершённых заданий?\n\nВо время записи не меняйте остаток этой катушки в Studio или Handy: облако не поддерживает защиту от одновременного изменения.'):
   return
  try:writer.set_auto(self.db,enabled)
  except Exception as e:messagebox.showwarning('Автоматический учёт',str(e))
  self.render()
 def sync(self):
  if self.busy:return
  self.busy=True;self.status.set('Облако: синхронизация…');notice=[]
  def work():
   db=None
   try:
    db=o.connect();known={r[0] for r in db.execute("SELECT id FROM jobs WHERE state IN ('proposed','review','partial_review','failed')")};o.poll(db)
    for item in db.execute("SELECT id,title,state FROM jobs WHERE state IN ('proposed','review','partial_review','failed')"):
     if item['id'] not in known:notice.append(('Проверьте задание',item['title'] or 'Новое задание'))
    if o.meta(db,'auto_enabled')=='1' and o.meta(db,'first_verified')=='1' and not self.op_busy:
     ready=list(db.execute("SELECT id FROM jobs WHERE state IN ('proposed','partial_auto') ORDER BY start"))
     for row in ready:
      if o.meta(db,'auto_enabled')!='1':break
      try:
       plan=writer.preview(db,row['id'],writer.Cloud());writer.submit(db,plan,writer.Cloud(),require_auto=True);notice.append(('Списание выполнено',plan['title']))
      except Exception as e:
       with db:o.put(db,'auto_enabled','0');o.event(db,'ERROR','Автоматический учёт остановлен: '+str(e))
       notice.append(('Нужна сверка',str(e)));break
   except Exception:pass
   finally:
    if db:db.close()
    try:self.root.after(0,lambda:self.finished(notice))
    except RuntimeError:pass
  threading.Thread(target=work,daemon=True).start()
 def finished(self,notice=None):
  self.busy=False;self.render()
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
 def run(self):self.root.mainloop()
if __name__=='__main__':
 kernel=ctypes.windll.kernel32;kernel.CreateMutexW.restype=ctypes.c_void_p;mutex=kernel.CreateMutexW(None,False,'Local\\BambuFilamentObserverPreview' if os.environ.get('BFC_PREVIEW') else 'Local\\BambuFilamentObserverApp')
 if kernel.GetLastError()==183:
  hwnd=ctypes.windll.user32.FindWindowW(None,TITLE)
  if hwnd:ctypes.windll.user32.ShowWindow(hwnd,9);ctypes.windll.user32.SetForegroundWindow(hwnd)
  sys.exit(0)
 App('--background' in sys.argv).run()
