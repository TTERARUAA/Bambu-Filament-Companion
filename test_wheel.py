import unittest
from types import SimpleNamespace
from wheel import WheelRouter

class Widget:
 def __init__(self,name,master=None,view=(0,1)):self.name=name;self.master=master;self.view=view;self.calls=[]
 def __str__(self):return self.name
 def yview(self):return self.view
 def yview_scroll(self,*args):self.calls.append(args)

class WheelTests(unittest.TestCase):
 def router(self,*targets):
  r=WheelRouter.__new__(WheelRouter);r.targets={str(t) for t in targets};r.remainders={};r.lines=lambda:3;return r
 def test_child_routes_to_nearest_scroll_area_once(self):
  outer=Widget('outer',view=(0,.5));inner=Widget('inner',outer,view=(0,.5));child=Widget('label',inner);r=self.router(outer,inner)
  self.assertEqual(r.handle(SimpleNamespace(widget=child,delta=-120)),'break');self.assertEqual(inner.calls,[(3,'units')]);self.assertEqual(outer.calls,[])
 def test_edge_bubbles_to_outer(self):
  outer=Widget('outer',view=(0,.5));inner=Widget('inner',outer,view=(.5,1));r=self.router(outer,inner)
  r.handle(SimpleNamespace(widget=inner,delta=-120));self.assertEqual(outer.calls,[(3,'units')]);self.assertEqual(inner.calls,[])
 def test_partial_delta_accumulates_and_edge_suppresses_default(self):
  t=Widget('tree',view=(0,.5));r=self.router(t)
  r.handle(SimpleNamespace(widget=t,delta=-60));self.assertEqual(t.calls,[])
  r.handle(SimpleNamespace(widget=t,delta=-60));self.assertEqual(t.calls,[(3,'units')])
  t.view=(.5,1);self.assertEqual(r.handle(SimpleNamespace(widget=t,delta=-120)),'break')
