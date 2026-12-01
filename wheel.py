"""Route wheel input to the nearest registered scrollable ancestor."""
import ctypes
import tkinter as tk

class WheelRouter:
 def __init__(self,root):
  self.root=root;self.targets=set();self.remainders={};self.tag='BFCWheel'
  root.bind_class(self.tag,'<MouseWheel>',self.handle)
  root.bind_all('<Enter>',self.prepare,add='+')
 def register(self,widget):self.targets.add(str(widget))
 def prepare(self,event):
  w=event.widget
  try:
   tags=w.bindtags()
   if self.tag not in tags:w.bindtags((self.tag,)+tags)
  except tk.TclError:pass
 def lines(self):
  try:
   result=ctypes.c_uint()
   if ctypes.windll.user32.SystemParametersInfoW(104,0,ctypes.byref(result),0):return result.value
  except (AttributeError,OSError):pass
  return 3
 def handle(self,event):
  w=event.widget;direction=-1 if event.delta>0 else 1;inside=False
  while w is not None:
   if str(w) in self.targets:
    inside=True
    try:
     start,end=w.yview()
     if (direction<0 and start>0) or (direction>0 and end<1):
      setting=self.lines()
      if setting==0:return 'break'
      key=str(w);value=self.remainders.get(key,0)+event.delta;steps=int(value/120);self.remainders[key]=value-steps*120
      if steps:
       if setting==0xffffffff:w.yview_scroll(-steps,'pages')
       else:w.yview_scroll(-steps*min(setting,100),'units')
      return 'break'
    except tk.TclError:pass
   w=getattr(w,'master',None)
  # Suppress the default class binding for a registered tree even at its edge.
  return 'break' if inside else None
