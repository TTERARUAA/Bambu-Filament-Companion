"""Experimental login window. It does not activate the independent transport."""
import threading, tkinter as tk
from tkinter import messagebox
from account_client import AccountClient,AccountError
from independent_session import IndependentSession

def open_login(parent,path):
 win=tk.Toplevel(parent);win.title('Вход Bambu Lab — проверка');win.configure(bg='#222222');win.transient(parent)
 frame=tk.Frame(win,bg='#222222',padx=20,pady=20);frame.pack(fill='both',expand=True)
 def label(text):tk.Label(frame,text=text,bg='#222222',fg='#eeeeee',anchor='w',font=('HarmonyOS Sans SC',10)).pack(fill='x',pady=(8,3))
 label('Электронная почта Bambu Lab');email=tk.Entry(frame,width=38,bg='#303030',fg='white',insertbackground='white',relief='flat');email.pack(fill='x',ipady=6)
 label('Код из письма');code=tk.Entry(frame,bg='#303030',fg='white',insertbackground='white',relief='flat');code.pack(fill='x',ipady=6)
 label('Экспериментальный вход: учёт пока использует прежнее подключение.')
 client=AccountClient();state={'busy':False}
 def run(work,success):
  if state['busy']:return
  state['busy']=True
  def worker():
   try:
    value=work();parent.after(0,lambda:success(value))
   except Exception as error:
    text=str(error) if isinstance(error,AccountError) else 'Не удалось выполнить вход или подключиться к облаку.'
    parent.after(0,lambda message=text:messagebox.showerror('Bambu Lab',message,parent=win))
   finally:state['busy']=False
  threading.Thread(target=worker,daemon=True).start()
 def send():
  account=email.get().strip()
  if not account:return
  run(lambda:client.send_code(account),lambda _:messagebox.showinfo('Bambu Lab','Если аккаунт доступен, проверьте почту.',parent=win))
 def login():
  account=email.get().strip();otp=code.get().strip();code.delete(0,tk.END)
  if not account or not otp:return
  def work():
   token,expires=client.login_code(account,otp);return IndependentSession(path,client).establish(token,expires)
  run(work,lambda _:messagebox.showinfo('Bambu Lab','Независимая сессия защищена Windows. Переключение учёта ещё не включено.',parent=win))
 for text,cmd in [('Отправить код',send),('Войти',login),('Закрыть',win.destroy)]:
  tk.Button(frame,text=text,command=cmd,bg='#303030',fg='white',relief='flat',padx=10,pady=6).pack(side='left',padx=(0,8),pady=(15,0))
 return win
