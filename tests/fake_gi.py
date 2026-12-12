"""Stub tối thiểu của gi.repository (Gtk/Gdk/GLib/Pango) để chạy logic UI của tech_learn.py không cần GTK."""
import sys
import types


class W:
	def __init__(self, *a, **k):
		self.children, self.handlers, self.sens, self.text, self.classes = [], {}, True, k.get("label", ""), set()
		self.visible = True
		self.markup = ""

	def __getattr__(self, name):
		if name.startswith("_"):
			raise AttributeError(name)
		return lambda *a, **k: None

	def connect(self, sig, fn, *a):
		self.handlers.setdefault(sig, []).append(fn)

	def emit_click(self):
		if self.sens:
			for fn in self.handlers.get("clicked", []):
				fn(self)

	def pack_start(self, w, *a):
		self.children.append(w)

	def add(self, w):
		self.children.append(w)

	def remove(self, w):
		self.children.remove(w)

	def get_children(self):
		return list(self.children)

	def set_sensitive(self, v):
		self.sens = v

	def set_markup(self, m):
		self.markup = m

	def set_text(self, t):
		self.text = t

	def get_child(self):
		return self

	def get_style_context(self):
		return self

	def add_class(self, c):
		self.classes.add(c)

	def remove_class(self, c):
		self.classes.discard(c)

	def show(self):
		self.visible = True

	def set_no_show_all(self, v):
		self.visible = not v if v else True

	def get_vadjustment(self):
		return W()

	def get_value(self):
		return 0

	def get_buffer(self):
		return self

	def get_start_iter(self):
		return 0

	def get_end_iter(self):
		return 1

	def get_text(self, *a):
		return getattr(self, "buf", "")

	def set_buffer_text(self, t):
		self.buf = t


class TextView(W):
	def __init__(self, *a, **k):
		super().__init__()
		self.buf = ""

	def get_buffer(self):
		b = W()
		tv = self
		b.get_text = lambda *a: getattr(tv, "buf", "")
		b.set_text = lambda t: setattr(tv, "buf", t)
		return b


class Window(W):
	pass


class Stack(W):
	def __init__(self, *a, **k):
		super().__init__()
		self.named, self.cur = {}, None

	def add_named(self, w, name):
		self.named[name] = w

	def set_visible_child_name(self, n):
		self.cur = n

	def get_visible_child_name(self):
		return self.cur


def install():
	gi = types.ModuleType("gi")
	gi.require_version = lambda *a: None
	repo = types.ModuleType("gi.repository")
	Gtk = types.SimpleNamespace(
		Window=Window, Box=W, Button=W, Label=lambda **k: W(), Stack=Stack, Grid=W, ScrolledWindow=W, TextView=TextView, CssProvider=W,
		Orientation=types.SimpleNamespace(VERTICAL=0, HORIZONTAL=1), StackTransitionType=types.SimpleNamespace(SLIDE_LEFT_RIGHT=0),
		StyleContext=types.SimpleNamespace(add_provider_for_screen=lambda *a: None), STYLE_PROVIDER_PRIORITY_APPLICATION=0, PolicyType=types.SimpleNamespace(NEVER=0, AUTOMATIC=1),
		WrapMode=types.SimpleNamespace(WORD_CHAR=0), main=lambda: None, main_quit=lambda: None,
	)
	Gdk = types.SimpleNamespace(Screen=types.SimpleNamespace(get_default=lambda: None), EventMask=types.SimpleNamespace(BUTTON_PRESS_MASK=1, BUTTON1_MOTION_MASK=2, BUTTON_RELEASE_MASK=4),
		KEY_Escape=1, KEY_Return=2, KEY_KP_Enter=3, ModifierType=types.SimpleNamespace(CONTROL_MASK=4))
	GLib = types.SimpleNamespace(markup_escape_text=lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"),
		timeout_add=lambda ms, fn: 1, source_remove=lambda i: None, idle_add=lambda fn: fn())
	Pango = types.SimpleNamespace(EllipsizeMode=types.SimpleNamespace(END=0), WrapMode=types.SimpleNamespace(WORD_CHAR=0))
	repo.Gtk, repo.Gdk, repo.GLib, repo.Pango = Gtk, Gdk, GLib, Pango
	gi.repository = repo
	sys.modules["gi"] = gi
	sys.modules["gi.repository"] = repo
