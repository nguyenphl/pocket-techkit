#!/usr/bin/python3
"""Shared GTK3 480x272 Paper-theme interview & mastery engine for PocketCHIP tech apps.

Supports 5 learning modes per app (Postgres, MongoDB, .NET):
  1. Lộ trình (Cơ bản -> Trung cấp -> Nâng cao): Bản chất -> Ví dụ/Code -> Bẫy & PV -> Chốt
  2. Bài ngắn 60s: 1 khái niệm + 1 ẩn dụ nhớ lâu + 1 câu chốt phỏng vấn
  3. Bất ngờ! (25s): Sự cố production & đổi ràng buộc có đồng hồ đếm ngược
  4. Bài dài (Deep Dive): Case study chuyên sâu end-to-end
  5. Test & Phỏng vấn: Quiz tổng hợp + Tự trả lời chấm rubric từ khóa + Ôn tập Leitner SRS
"""

import json
import os
import random
import re
import signal
import time
from datetime import date, timedelta

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

XDG_DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
LEITNER_DAYS = [1, 3, 7, 14, 30]
TWIST_SECS = 25

CSS = b"""
window, stack { background-color: #FAF6ED; }
label { font-family: Cantarell, "DejaVu Sans"; font-size: 11px; color: #18181B; }
.muted { color: #64646B; }
.title { font-weight: 800; font-size: 12px; }
.hero { font-weight: 800; font-size: 15px; }
button {
  font-family: Cantarell, "DejaVu Sans"; font-size: 11px; font-weight: bold;
  background-image: none; background-color: #FFFFFF; color: #18181B;
  border: 2px solid #18181B; border-radius: 12px; padding: 3px 8px; min-height: 22px;
}
button:hover { background-color: #F2ECDE; }
button:disabled { opacity: 0.45; }
button.primary { background-color: #18181B; color: #FAF6ED; }
button.primary label { color: #FAF6ED; }
button.sky { background-color: #D7ECFF; color: #0B3A66; }
button.sky label { color: #0B3A66; }
button.mint { background-color: #D7F5E3; color: #064E3B; }
button.mint label { color: #064E3B; }
button.amber { background-color: #FEF3C7; color: #78350F; }
button.amber label { color: #78350F; }
button.rose { background-color: #FFE0E3; color: #7F1D1D; }
button.rose label { color: #7F1D1D; }
.card {
  background-color: #FFFFFF; border: 2px solid #18181B; border-radius: 10px; padding: 8px;
}
.hero_card {
  background-color: #FFF9E6; border: 2px solid #18181B; border-radius: 10px; padding: 8px;
}
.pill {
  background-color: #E7E1D3; border: 1px solid #18181B; border-radius: 999px;
  padding: 2px 7px; font-size: 10px; font-weight: bold;
}
textview, textview text {
  background-color: #FFFFFF; color: #18181B; font-family: "DejaVu Sans Mono", monospace; font-size: 11px;
}
.panel { background-color: #FAF6ED; border: none; }
row { background-color: #FAF6ED; padding: 2px 0; }
"""


def esc(s):
	return GLib.markup_escape_text(str(s or ""))


def add_class(w, *names):
	ctx = w.get_style_context()
	for n in names:
		if n:
			ctx.add_class(n)
	return w


def label(markup, xalign=0.0, wrap=True, *classes):
	l = Gtk.Label(xalign=xalign)
	l.set_markup(markup)
	if wrap:
		l.set_line_wrap(True)
		l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
		l.set_max_width_chars(48)
	return add_class(l, *classes)


def button(text, width, action, height=28, *classes):
	b = Gtk.Button(label=text)
	add_class(b, *classes)
	b.set_size_request(width, height)
	b.set_can_focus(False)
	b.connect("clicked", lambda _w: action())
	return b


def wrap_button(text, action, *classes):
	b = Gtk.Button(label=text)
	add_class(b, *classes)
	b.set_can_focus(False)
	lbl = b.get_child()
	lbl.set_line_wrap(True)
	lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
	lbl.set_max_width_chars(44)
	lbl.set_xalign(0.0)
	b.connect("clicked", lambda _w: action())
	return b


def clear(box):
	for ch in box.get_children():
		box.remove(ch)


def scrolled(min_h=120):
	sw = add_class(Gtk.ScrolledWindow(), "panel")
	sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
	sw.set_overlay_scrolling(False)
	sw.set_kinetic_scrolling(True)
	if hasattr(sw, "set_propagate_natural_width"):
		sw.set_propagate_natural_width(False)
	if hasattr(sw, "set_propagate_natural_height"):
		sw.set_propagate_natural_height(False)
	sw.set_min_content_height(min_h)
	drag = {"y": None, "val": 0.0}

	def on_press(_w, ev):
		if ev.button == 1:
			drag["y"] = ev.y_root
			drag["val"] = sw.get_vadjustment().get_value()

	def on_motion(_w, ev):
		if drag["y"] is not None:
			adj = sw.get_vadjustment()
			hi = max(adj.get_lower(), adj.get_upper() - adj.get_page_size())
			adj.set_value(max(adj.get_lower(), min(hi, drag["val"] - (ev.y_root - drag["y"]))))

	def on_release(_w, _ev):
		drag["y"] = None

	sw.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
	sw.connect("button-press-event", on_press)
	sw.connect("motion-notify-event", on_motion)
	sw.connect("button-release-event", on_release)
	return sw


def load_state(app_id):
	path = os.path.join(XDG_DATA, app_id, "state.json")
	default = {
		"done_lessons": [],
		"done_shorts": [],
		"done_deep": [],
		"twist_stats": {"ok": 0, "total": 0},
		"quiz_stats": {"ok": 0, "total": 0},
		"srs": {},  # id -> {"box": int, "due": "YYYY-MM-DD", "fails": int}
		"notes": {},
	}
	try:
		with open(path, "r", encoding="utf-8") as f:
			raw = json.load(f)
			for k, v in default.items():
				raw.setdefault(k, v)
			return raw
	except Exception:
		return default


def save_state(app_id, state):
	d = os.path.join(XDG_DATA, app_id)
	os.makedirs(d, exist_ok=True)
	p = os.path.join(d, "state.json")
	tmp = p + ".tmp"
	with open(tmp, "w", encoding="utf-8") as f:
		json.dump(state, f, ensure_ascii=False, indent=2)
	os.replace(tmp, p)


class TechApp(Gtk.Window):
	def __init__(self, spec):
		super().__init__(title=spec["title"])
		self.spec = spec
		self.app_id = spec["app_id"]
		self.state = load_state(self.app_id)
		self._timer_id = None
		self._rem = 0

		self.set_default_size(480, 272)
		self.set_size_request(480, 272)
		self.set_resizable(False)
		self.set_border_width(4)
		prov = Gtk.CssProvider()
		prov.load_from_data(CSS)
		Gtk.StyleContext.add_provider_for_screen(
			Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
		)

		self.stack = Gtk.Stack()
		self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
		self.stack.set_transition_duration(120)
		self.add(self.stack)

		self.pages = {}
		for name, builder in (
			("home", self._build_home),
			("roadmap", self._build_roadmap),
			("lesson", self._build_lesson),
			("short", self._build_short),
			("twist", self._build_twist),
			("deep", self._build_deep),
			("facts", self._build_facts),
			("whynot", self._build_whynot),
			("drill", self._build_drill),
			("test", self._build_test),
		):
			w = builder()
			self.pages[name] = w
			self.stack.add_named(w, name)

		self.connect("key-press-event", self._on_key)
		self.connect("destroy", self._on_quit)
		self.show_home()
		self.show_all()

	def _on_quit(self, *_):
		self._stop_timer()
		save_state(self.app_id, self.state)
		Gtk.main_quit()

	def _on_key(self, _w, ev):
		if ev.keyval == Gdk.KEY_Escape:
			cur = self.stack.get_visible_child_name()
			if cur == "lesson":
				self.show_roadmap()
			elif cur != "home":
				self.show_home()
			return True
		if (ev.state & Gdk.ModifierType.CONTROL_MASK) and ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
			if self.stack.get_visible_child_name() == "test" and hasattr(self, "_test_grade_fn"):
				self._test_grade_fn()
				return True
		return False

	def _stop_timer(self):
		if self._timer_id:
			GLib.source_remove(self._timer_id)
			self._timer_id = None

	def _topbar(self, title_markup, back_fn, right_btn=None):
		bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
		bar.pack_start(button("◀", 34, back_fn, 26), False, False, 0)
		lbl = label(title_markup, 0.0, False, "title")
		lbl.set_ellipsize(Pango.EllipsizeMode.END)
		bar.pack_start(lbl, True, True, 2)
		if right_btn is not None:
			bar.pack_start(right_btn, False, False, 0)
		return bar

	def _due_srs_items(self):
		today = date.today().isoformat()
		due = []
		for q in self.spec["quizzes"]:
			rec = self.state["srs"].get(q["id"])
			if rec and rec.get("due", "") <= today:
				due.append(q)
		return due

	def _mark_srs(self, qid, ok):
		rec = self.state["srs"].get(qid, {"box": 0, "due": date.today().isoformat(), "fails": 0})
		if ok:
			rec["box"] = min(rec.get("box", 0) + 1, len(LEITNER_DAYS) - 1)
		else:
			rec["box"] = 0
			rec["fails"] = rec.get("fails", 0) + 1
		d = date.today() + timedelta(days=LEITNER_DAYS[rec["box"]] if ok else 0)
		rec["due"] = d.isoformat()
		self.state["srs"][qid] = rec
		save_state(self.app_id, self.state)

	# ---------------- HOME ----------------
	def _build_home(self):
		v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
		head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
		self.h_title = label("", 0.0, False, "hero")
		self.h_stat = label("", 1.0, False, "pill")
		head.pack_start(self.h_title, True, True, 2)
		head.pack_start(self.h_stat, False, False, 0)
		v.pack_start(head, False, False, 0)

		self.h_sub = label("", 0.0, True, "muted")
		v.pack_start(self.h_sub, False, False, 0)

		grid = Gtk.Grid(row_spacing=3, column_spacing=4, column_homogeneous=True, row_homogeneous=True)
		self.b_road = button("1. Lộ trình (3 cấp)", -1, self.show_roadmap, 30, "primary")
		self.b_short = button("2. Bài ngắn 60s", -1, self.show_short, 30, "sky")
		self.b_twist = button("3. Bất ngờ! (25s)", -1, self.show_twist, 30, "amber")
		self.b_deep = button("4. Bài dài (Case)", -1, self.show_deep, 30, "mint")
		self.b_test = button("5. Test & Phỏng vấn", -1, self.show_test, 30, "rose")
		self.b_facts = button("6. Fact & Tip", -1, self.show_facts, 30, "sky")
		self.b_whynot = button("7. Why-Not & MSA", -1, self.show_whynot, 28, "amber")
		self.b_drill = button("8. Luyện Dạng đề", -1, self.show_drill, 28, "primary")
		grid.attach(self.b_road, 0, 0, 1, 1)
		grid.attach(self.b_short, 1, 0, 1, 1)
		grid.attach(self.b_twist, 0, 1, 1, 1)
		grid.attach(self.b_deep, 1, 1, 1, 1)
		grid.attach(self.b_test, 0, 2, 1, 1)
		grid.attach(self.b_facts, 1, 2, 1, 1)
		grid.attach(self.b_whynot, 0, 3, 1, 1)
		grid.attach(self.b_drill, 1, 3, 1, 1)
		v.pack_start(grid, False, False, 0)

		sw_tip = scrolled(40)
		self.h_tip = label("", 0.0, True, "hero_card")
		sw_tip.add(self.h_tip)
		v.pack_start(sw_tip, True, True, 0)
		return v

	def show_home(self):
		self._stop_timer()
		tot_l = len(self.spec["lessons"])
		done_l = len(self.state["done_lessons"])
		due_n = len(self._due_srs_items())
		pct = int(round(100 * done_l / max(1, tot_l)))
		self.h_title.set_markup(esc(self.spec["title"]))
		self.h_stat.set_markup("%d%% (%d/%d bài)" % (pct, done_l, tot_l))
		self.h_sub.set_markup("<small>%s</small>" % esc(self.spec["tagline"]))
		self.b_test.get_child().set_text(
			"5. Test & Phỏng vấn" + (" (%d cần ôn)" % due_n if due_n else "")
		)
		facts = self.spec.get("facts") or []
		if facts:
			ft = random.choice(facts)
			self.h_tip.set_markup(
				"<small><b>[%s] %s:</b> %s</small>" % (esc(ft["kind"]), esc(ft["title"]), esc(ft["body"]))
			)
		else:
			tw = self.state["twist_stats"]
			qz = self.state["quiz_stats"]
			self.h_tip.set_markup(
				"<small><b>Tiến độ:</b> Phản xạ %d/%d · Quiz %d/%d</small>" % (tw["ok"], tw["total"], qz["ok"], qz["total"])
			)
		self.stack.set_visible_child_name("home")

	# ---------------- ROADMAP ----------------
	def _build_roadmap(self):
		v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		v.pack_start(self._topbar("<b>Lộ trình: Cơ bản → Trung cấp → Nâng cao</b>", self.show_home), False, False, 0)

		tabs = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4, homogeneous=True)
		self.rm_tabs = []
		for lv, nm in (("all", "Tất cả"), ("basic", "Cơ bản"), ("mid", "Trung cấp"), ("adv", "Nâng cao")):
			b = button(nm, -1, lambda x=lv: self._render_roadmap(x), 26)
			self.rm_tabs.append((lv, b))
			tabs.pack_start(b, True, True, 0)
		v.pack_start(tabs, False, False, 0)

		sw = scrolled(140)
		self.rm_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		sw.add(self.rm_box)
		v.pack_start(sw, True, True, 0)
		return v

	def show_roadmap(self):
		self._rm_filter = getattr(self, "_rm_filter", "all")
		self._render_roadmap(self._rm_filter)
		self.stack.set_visible_child_name("roadmap")

	def _render_roadmap(self, lv):
		self._rm_filter = lv
		for k, b in self.rm_tabs:
			ctx = b.get_style_context()
			ctx.remove_class("primary")
			if k == lv:
				ctx.add_class("primary")
		clear(self.rm_box)
		lvl_names = {"basic": "Cơ bản", "mid": "Trung cấp", "adv": "Nâng cao"}
		done_set = set(self.state["done_lessons"])
		for idx, ls in enumerate(self.spec["lessons"]):
			if lv != "all" and ls["level"] != lv:
				continue
			done = ls["id"] in done_set
			mark = "✓ " if done else ""
			cls = "mint" if done else ""
			txt = "%s[%s] %s" % (mark, lvl_names.get(ls["level"], ls["level"]), ls["title"])
			b = wrap_button(txt, lambda i=idx: self.open_lesson(i), cls)
			self.rm_box.pack_start(b, False, False, 0)
		self.rm_box.show_all()

	# ---------------- LESSON ----------------
	def _build_lesson(self):
		v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		self.ls_title = label("", 0.0, False, "title")
		self.ls_title.set_ellipsize(Pango.EllipsizeMode.END)
		self.ls_step_lbl = label("", 1.0, False, "pill")
		bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
		bar.pack_start(button("◀", 34, self.show_roadmap, 26), False, False, 0)
		bar.pack_start(self.ls_title, True, True, 2)
		bar.pack_start(self.ls_step_lbl, False, False, 0)
		v.pack_start(bar, False, False, 0)

		sw = scrolled(140)
		self.ls_body = label("", 0.0, True, "card")
		self.ls_body.set_max_width_chars(48)
		sw.add(self.ls_body)
		v.pack_start(sw, True, True, 0)

		nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
		self.ls_prev = button("‹ Trước", 80, lambda: self._shift_lesson_step(-1), 30)
		self.ls_next = button("Tiếp ›", 90, lambda: self._shift_lesson_step(1), 30, "primary")
		self.ls_done_btn = button("✓ Đã nắm", 90, self._mark_lesson_done, 30, "mint")
		nav.pack_start(self.ls_prev, False, False, 0)
		nav.pack_start(self.ls_done_btn, True, True, 0)
		nav.pack_start(self.ls_next, False, False, 0)
		v.pack_start(nav, False, False, 0)
		return v

	def open_lesson(self, idx):
		self._ls_idx = idx
		self._ls_step = 0
		self._render_lesson()
		self.stack.set_visible_child_name("lesson")

	def _shift_lesson_step(self, delta):
		ls = self.spec["lessons"][self._ls_idx]
		nxt = self._ls_step + delta
		if 0 <= nxt < len(ls["steps"]):
			self._ls_step = nxt
			self._render_lesson()
		elif nxt >= len(ls["steps"]):
			self._mark_lesson_done()
			if self._ls_idx + 1 < len(self.spec["lessons"]):
				self.open_lesson(self._ls_idx + 1)
			else:
				self.show_roadmap()

	def _mark_lesson_done(self):
		ls = self.spec["lessons"][self._ls_idx]
		if ls["id"] not in self.state["done_lessons"]:
			self.state["done_lessons"].append(ls["id"])
			save_state(self.app_id, self.state)
		self._render_lesson()

	def _render_lesson(self):
		ls = self.spec["lessons"][self._ls_idx]
		st = ls["steps"][self._ls_step]
		done = ls["id"] in self.state["done_lessons"]
		self.ls_title.set_markup("<b>%s</b>" % esc(ls["title"]))
		self.ls_step_lbl.set_markup("%d/%d · %s" % (self._ls_step + 1, len(ls["steps"]), esc(st["tag"])))
		lines = ["<span color='#0369A1'><b>%s</b></span>" % esc(st["heading"])]
		lines.append(esc(st["body"]))
		if st.get("diagram"):
			lines.append("\n<b>Sơ đồ minh hoạ:</b>\n<tt>%s</tt>" % esc(st["diagram"]))
		if st.get("code"):
			lines.append("\n<b>Ví dụ / Code:</b>\n<tt>%s</tt>" % esc(st["code"]))
		if st.get("fact"):
			lines.append("\n<span color='#0369A1'><b>Fact / Mẹo nhớ:</b> %s</span>" % esc(st["fact"]))
		if st.get("takeaway"):
			lines.append("\n<b>Chốt phỏng vấn:</b> %s" % esc(st["takeaway"]))
		self.ls_body.set_markup("\n".join(lines))
		self.ls_prev.set_sensitive(self._ls_step > 0)
		self.ls_next.get_child().set_text("Qua bài ›" if self._ls_step + 1 >= len(ls["steps"]) else "Tiếp ›")
		self.ls_done_btn.get_child().set_text("✓ Đã thuộc" if done else "✓ Đánh dấu nắm")

	# ---------------- SHORT 60s ----------------
	def _build_short(self):
		v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		self.sh_cnt = label("", 1.0, False, "pill")
		v.pack_start(self._topbar("<b>Bài ngắn 60s — Nhớ bản chất</b>", self.show_home, self.sh_cnt), False, False, 0)

		sw = scrolled(135)
		self.sh_lbl = label("", 0.0, True, "hero_card")
		sw.add(self.sh_lbl)
		v.pack_start(sw, True, True, 0)

		row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
		row.pack_start(button("‹", 36, lambda: self._shift_short(-1), 30), False, False, 0)
		self.sh_flip_btn = button("Xem ẩn dụ & Chốt PV", -1, self._flip_short, 30, "sky")
		row.pack_start(self.sh_flip_btn, True, True, 0)
		row.pack_start(button("✓ Nhớ", 64, self._mark_short, 30, "mint"), False, False, 0)
		row.pack_start(button("›", 36, lambda: self._shift_short(1), 30), False, False, 0)
		v.pack_start(row, False, False, 0)
		return v

	def show_short(self):
		self._sh_idx = getattr(self, "_sh_idx", 0)
		self._sh_open = False
		self._render_short()
		self.stack.set_visible_child_name("short")

	def _shift_short(self, d):
		n = len(self.spec["shorts"])
		self._sh_idx = (self._sh_idx + d) % n
		self._sh_open = False
		self._render_short()

	def _flip_short(self):
		self._sh_open = not self._sh_open
		self._render_short()

	def _mark_short(self):
		it = self.spec["shorts"][self._sh_idx]
		if it["id"] not in self.state["done_shorts"]:
			self.state["done_shorts"].append(it["id"])
			save_state(self.app_id, self.state)
		self._shift_short(1)

	def _render_short(self):
		items = self.spec["shorts"]
		it = items[self._sh_idx]
		done = it["id"] in self.state["done_shorts"]
		self.sh_cnt.set_markup("%d/%d%s" % (self._sh_idx + 1, len(items), " ✓" if done else ""))
		lines = ["<b>%s</b>" % esc(it["title"]), "", "<b>Bản chất:</b> %s" % esc(it["core"])]
		if self._sh_open:
			lines.append("\n<b>Ẩn dụ nhớ lâu:</b> %s" % esc(it["analogy"]))
			lines.append("\n<b>Câu chốt PV:</b> <i>\"%s\"</i>" % esc(it["one_liner"]))
		self.sh_lbl.set_markup("\n".join(lines))
		self.sh_flip_btn.get_child().set_text("Ẩn gợi ý" if self._sh_open else "Xem ẩn dụ & Chốt PV")

	# ---------------- TWIST (25s SURPRISE) ----------------
	def _build_twist(self):
		v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		self.tw_timer = label("25s", 1.0, False, "pill")
		v.pack_start(self._topbar("<b>Bất ngờ! Sự cố &amp; Đổi ràng buộc</b>", self.show_home, self.tw_timer), False, False, 0)

		sw = scrolled(135)
		box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		self.tw_prompt = label("", 0.0, True, "card")
		self.tw_opts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		self.tw_fb = label("", 0.0, True, "hero_card")
		box.pack_start(self.tw_prompt, False, False, 0)
		box.pack_start(self.tw_opts, False, False, 0)
		box.pack_start(self.tw_fb, False, False, 0)
		sw.add(box)
		v.pack_start(sw, True, True, 0)

		row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
		row.pack_start(button("Tình huống khác ›", -1, self._next_twist, 30, "primary"), True, True, 0)
		v.pack_start(row, False, False, 0)
		return v

	def show_twist(self):
		self._tw_idx = random.randrange(len(self.spec["twists"]))
		self._render_twist()
		self.stack.set_visible_child_name("twist")

	def _next_twist(self):
		self._tw_idx = (self._tw_idx + 1) % len(self.spec["twists"])
		self._render_twist()

	def _render_twist(self):
		self._stop_timer()
		tw = self.spec["twists"][self._tw_idx]
		self._tw_answered = False
		self.tw_prompt.set_markup("<b>Sự cố:</b> %s" % esc(tw["scenario"]))
		self.tw_fb.hide()
		clear(self.tw_opts)

		opts = list(enumerate(tw["options"]))
		random.shuffle(opts)
		for orig_i, txt in opts:
			b = wrap_button(txt, lambda oi=orig_i: self._answer_twist(oi))
			self.tw_opts.pack_start(b, False, False, 0)
		self.tw_opts.show_all()

		self._rem = TWIST_SECS
		self.tw_timer.set_markup("<b>%ds</b>" % self._rem)

		def tick():
			if self._tw_answered:
				self._timer_id = None
				return False
			self._rem -= 1
			if self._rem <= 0:
				self.tw_timer.set_markup("<span color='#BE123C'><b>Hết giờ!</b></span>")
				self._timer_id = None
				self._answer_twist(-1)
				return False
			self.tw_timer.set_markup("<b>%ds</b>" % self._rem)
			return True

		self._timer_id = GLib.timeout_add(1000, tick)

	def _answer_twist(self, chosen_idx):
		if self._tw_answered:
			return
		self._tw_answered = True
		self._stop_timer()
		tw = self.spec["twists"][self._tw_idx]
		ok = chosen_idx == tw["answer"]
		self.state["twist_stats"]["total"] += 1
		if ok:
			self.state["twist_stats"]["ok"] += 1
		save_state(self.app_id, self.state)

		for ch in self.tw_opts.get_children():
			ch.set_sensitive(False)
		badge = "<span color='#047857'><b>CHUẨN PHẢN XẠ!</b></span>" if ok else (
			"<span color='#BE123C'><b>HẾT GIỜ / CHƯA ĐÚNG</b></span>"
		)
		self.tw_fb.set_markup(
			"%s\n<b>Đáp án đúng:</b> %s\n<b>Giải thích:</b> %s\n<b>Cách nói khi PV:</b> <i>%s</i>"
			% (badge, esc(tw["options"][tw["answer"]]), esc(tw["why"]), esc(tw["interview_say"]))
		)
		self.tw_fb.show()

	# ---------------- DEEP DIVE ----------------
	def _build_deep(self):
		v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		self.dp_cnt = label("", 1.0, False, "pill")
		v.pack_start(self._topbar("<b>Bài dài — Case Study Chuyên Sâu</b>", self.show_home, self.dp_cnt), False, False, 0)

		sw = scrolled(135)
		self.dp_lbl = label("", 0.0, True, "card")
		sw.add(self.dp_lbl)
		v.pack_start(sw, True, True, 0)

		row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
		row.pack_start(button("‹ Bài trước", 86, lambda: self._shift_deep(-1), 30), False, False, 0)
		row.pack_start(button("✓ Xong bài dài", -1, self._mark_deep, 30, "mint"), True, True, 0)
		row.pack_start(button("Bài sau ›", 86, lambda: self._shift_deep(1), 30, "primary"), False, False, 0)
		v.pack_start(row, False, False, 0)
		return v

	def show_deep(self):
		self._dp_idx = getattr(self, "_dp_idx", 0)
		self._render_deep()
		self.stack.set_visible_child_name("deep")

	def _shift_deep(self, d):
		self._dp_idx = (self._dp_idx + d) % len(self.spec["deeps"])
		self._render_deep()

	def _mark_deep(self):
		it = self.spec["deeps"][self._dp_idx]
		if it["id"] not in self.state["done_deep"]:
			self.state["done_deep"].append(it["id"])
			save_state(self.app_id, self.state)
		self._render_deep()

	def _render_deep(self):
		items = self.spec["deeps"]
		it = items[self._dp_idx]
		done = it["id"] in self.state["done_deep"]
		self.dp_cnt.set_markup("%d/%d%s" % (self._dp_idx + 1, len(items), " ✓" if done else ""))
		parts = ["<span color='#0369A1'><b>%s</b></span>" % esc(it["title"]), ""]
		for sec_h, sec_b in it["sections"]:
			parts.append("<b>• %s</b>\n%s\n" % (esc(sec_h), esc(sec_b)))
		if it.get("diagram"):
			parts.append("<b>Sơ đồ:</b>\n<tt>%s</tt>\n" % esc(it["diagram"]))
		if it.get("code"):
			parts.append("<b>Thực chiến / Code:</b>\n<tt>%s</tt>\n" % esc(it["code"]))
		parts.append("<b>Câu hỏi PV hay gặp:</b> %s\n<b>Gợi ý trả lời:</b> %s" % (esc(it["qa_q"]), esc(it["qa_a"])))
		self.dp_lbl.set_markup("\n".join(parts))

	# ---------------- FACT & TIP ----------------
	def _build_facts(self):
		v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		self.ft_cnt = label("", 1.0, False, "pill")
		v.pack_start(self._topbar("<b>Fact bất ngờ &amp; Tip phỏng vấn</b>", self.show_home, self.ft_cnt), False, False, 0)

		sw = scrolled(135)
		self.ft_lbl = label("", 0.0, True, "hero_card")
		sw.add(self.ft_lbl)
		v.pack_start(sw, True, True, 0)

		row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
		row.pack_start(button("‹ Trước", 86, lambda: self._shift_fact(-1), 30), False, False, 0)
		row.pack_start(button("Ngẫu nhiên ↻", -1, self._rand_fact, 30, "sky"), True, True, 0)
		row.pack_start(button("Tiếp ›", 86, lambda: self._shift_fact(1), 30, "primary"), False, False, 0)
		v.pack_start(row, False, False, 0)
		return v

	def show_facts(self):
		self._ft_idx = getattr(self, "_ft_idx", 0)
		self._render_fact()
		self.stack.set_visible_child_name("facts")

	def _shift_fact(self, d):
		n = max(1, len(self.spec.get("facts") or []))
		self._ft_idx = (self._ft_idx + d) % n
		self._render_fact()

	def _rand_fact(self):
		items = self.spec.get("facts") or []
		if len(items) > 1:
			self._ft_idx = random.randrange(len(items))
		self._render_fact()

	def _render_fact(self):
		items = self.spec.get("facts") or []
		if not items:
			self.ft_cnt.set_markup("0/0")
			self.ft_lbl.set_markup("Chưa có dữ liệu Fact & Tip.")
			return
		it = items[self._ft_idx % len(items)]
		self.ft_cnt.set_markup("%d/%d · %s" % ((self._ft_idx % len(items)) + 1, len(items), esc(it["kind"])))
		self.ft_lbl.set_markup(
			"<span color='#0369A1'><b>[%s] %s</b></span>\n\n%s\n\n<b>Mẹo nhớ / PV:</b> %s"
			% (esc(it["kind"]), esc(it["title"]), esc(it["body"]), esc(it["tip"]))
		)

	# ---------------- WHY-NOT & MSA ----------------
	def _build_whynot(self):
		v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		self.wn_cnt = label("", 1.0, False, "pill")
		v.pack_start(self._topbar("<b>Why-Not &amp; MSA (Bản chất vật lý)</b>", self.show_home, self.wn_cnt), False, False, 0)

		sw = scrolled(135)
		self.wn_lbl = label("", 0.0, True, "card")
		sw.add(self.wn_lbl)
		v.pack_start(sw, True, True, 0)

		row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
		row.pack_start(button("‹ Trước", 86, lambda: self._shift_whynot(-1), 28), False, False, 0)
		row.pack_start(button("Ngẫu nhiên ↻", -1, self._rand_whynot, 28, "sky"), True, True, 0)
		row.pack_start(button("Tiếp ›", 86, lambda: self._shift_whynot(1), 28, "primary"), False, False, 0)
		v.pack_start(row, False, False, 0)
		return v

	def show_whynot(self):
		self._wn_idx = getattr(self, "_wn_idx", 0)
		self._render_whynot()
		self.stack.set_visible_child_name("whynot")

	def _shift_whynot(self, d):
		n = max(1, len(self.spec.get("whynots") or []))
		self._wn_idx = (self._wn_idx + d) % n
		self._render_whynot()

	def _rand_whynot(self):
		items = self.spec.get("whynots") or []
		if len(items) > 1:
			self._wn_idx = random.randrange(len(items))
		self._render_whynot()

	def _render_whynot(self):
		items = self.spec.get("whynots") or []
		if not items:
			self.wn_cnt.set_markup("0/0")
			self.wn_lbl.set_markup("Chưa có dữ liệu Why-Not.")
			return
		it = items[self._wn_idx % len(items)]
		self.wn_cnt.set_markup("%d/%d · %s" % ((self._wn_idx % len(items)) + 1, len(items), esc(it.get("tag", "Core"))))
		self.wn_lbl.set_markup(
			"<span color='#BE123C'><b>Hỏi ngược: %s</b></span>\n\n"
			"<b>1. Bản chất vật lý (RAM/Disk/Lock/Net):</b>\n%s\n\n"
			"<span color='#047857'><b>2. Cách chuẩn Senior:</b></span>\n%s\n\n"
			"<span color='#0369A1'><b>3. Ngoại lệ (Khi nào vẫn dùng?):</b></span>\n%s"
			% (esc(it["q"]), esc(it["physics"]), esc(it["senior"]), esc(it["exception"]))
		)

	# ---------------- TOPIC DRILLS (LUYỆN DẠNG ĐỀ) ----------------
	def _build_drill(self):
		v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		self.dr_stat = label("", 1.0, False, "pill")
		self.dr_back_btn = button("‹ Home", -1, self.show_home, 24)
		bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
		bar.get_style_context().add_class("bar")
		bar.pack_start(self.dr_back_btn, False, False, 0)
		self.dr_title = label("<b>Luyện theo Dạng đề</b>", 0.0, False, "title")
		bar.pack_start(self.dr_title, True, True, 2)
		bar.pack_start(self.dr_stat, False, False, 0)
		v.pack_start(bar, False, False, 0)

		sw = scrolled(180)
		self.dr_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		sw.add(self.dr_box)
		self.dr_sw = sw
		v.pack_start(sw, True, True, 0)
		return v

	def show_drill(self):
		self._dr_pack = None
		self._dr_q_idx = 0
		self._render_drill_menu()
		self.stack.set_visible_child_name("drill")

	def _render_drill_menu(self):
		clear(self.dr_box)
		self.dr_title.set_markup("<b>Luyện theo Dạng đề</b>")
		self.dr_back_btn.get_child().set_text("‹ Home")
		for h in getattr(self, "_dr_back_sig", []):
			self.dr_back_btn.disconnect(h)
		self._dr_back_sig = [self.dr_back_btn.connect("clicked", lambda *_: self.show_home())]
		packs = self.spec.get("topic_drills") or []
		self.dr_stat.set_markup("%d dạng" % len(packs))
		done_map = self.state.setdefault("drill_done", {})
		for p in packs:
			qs = p.get("questions") or []
			ok_n = sum(1 for q in qs if done_map.get(q["id"]))
			card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
			card.get_style_context().add_class("card")
			row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
			row.pack_start(label("<b>%s</b>" % esc(p["title"]), 0.0, True), True, True, 0)
			row.pack_start(label("%d/%d" % (ok_n, len(qs)), 1.0, False, "pill"), False, False, 0)
			card.pack_start(row, False, False, 0)
			card.pack_start(label("<small>%s</small>" % esc(p.get("summary", "")), 0.0, True, "muted"), False, False, 0)
			card.pack_start(button("Luyện liên tục ›", -1, lambda pk=p: self._start_drill_pack(pk), 26, "primary"), False, False, 0)
			self.dr_box.pack_start(card, False, False, 0)
		self.dr_box.show_all()
		self.dr_sw.get_vadjustment().set_value(0)

	def _start_drill_pack(self, pack, reset_idx=True):
		self._dr_pack = pack
		if reset_idx:
			self._dr_q_idx = 0
		for h in getattr(self, "_dr_back_sig", []):
			self.dr_back_btn.disconnect(h)
		self._dr_back_sig = [self.dr_back_btn.connect("clicked", lambda *_: self._render_drill_menu())]
		self.dr_back_btn.get_child().set_text("‹ Dạng khác")
		self.dr_title.set_markup("<b>%s</b>" % esc(pack["title"]))
		self._render_drill_q()

	def _render_drill_q(self):
		clear(self.dr_box)
		qs = self._dr_pack["questions"]
		q = qs[self._dr_q_idx % len(qs)]
		self.dr_stat.set_markup("Câu %d/%d" % ((self._dr_q_idx % len(qs)) + 1, len(qs)))
		self.dr_box.pack_start(label("<b>%s</b>" % esc(q["q"]), 0.0, True, "card"), False, False, 0)
		if q.get("code"):
			self.dr_box.pack_start(label("<tt>%s</tt>" % esc(q["code"]), 0.0, True, "code_card"), False, False, 0)

		fb_lbl = label("", 0.0, True, "hero_card")
		fb_lbl.set_no_show_all(True)
		opts = list(enumerate(q["options"]))
		random.shuffle(opts)
		opt_btns = []

		def pick(oi):
			ok = oi == q["answer"]
			self.state.setdefault("drill_done", {})[q["id"]] = bool(ok)
			save_state(self.app_id, self.state)
			for b in opt_btns:
				b.set_sensitive(False)
			badge = "<span color='#047857'><b>CHUẨN SENIOR!</b></span>" if ok else "<span color='#BE123C'><b>CHƯA ĐÚNG</b></span>"
			fb_lbl.set_markup("%s\n<b>Đáp án:</b> %s\n%s" % (badge, esc(q["options"][q["answer"]]), esc(q["explain"])))
			fb_lbl.show()
			GLib.idle_add(lambda: (self.dr_sw.get_vadjustment().set_value(self.dr_sw.get_vadjustment().get_upper()), False)[1])

		for oi, txt in opts:
			b = wrap_button(txt, lambda x=oi: pick(x))
			opt_btns.append(b)
			self.dr_box.pack_start(b, False, False, 0)

		self.dr_box.pack_start(fb_lbl, False, False, 0)
		nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
		nav.pack_start(button("Câu tiếp ›", -1, lambda: (setattr(self, "_dr_q_idx", self._dr_q_idx + 1), self._render_drill_q()), 28, "primary"), True, True, 0)
		nav.pack_start(button("Đổi dạng", -1, self._render_drill_menu, 28), False, False, 0)
		self.dr_box.pack_start(nav, False, False, 0)
		self.dr_box.show_all()
		self.dr_sw.get_vadjustment().set_value(0)

	# ---------------- TEST & INTERVIEW ----------------
	def _build_test(self):
		v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		self.ts_stat = label("", 1.0, False, "pill")
		v.pack_start(self._topbar("<b>Test &amp; Phỏng vấn Tình huống</b>", self.show_home, self.ts_stat), False, False, 0)

		tabs = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4, homogeneous=True)
		self.ts_q_btn = button("Quiz nhanh", -1, lambda: self._switch_test("quiz"), 26, "primary")
		self.ts_i_btn = button("Tự trả lời PV", -1, lambda: self._switch_test("interview"), 26)
		self.ts_s_btn = button("Ôn SRS", -1, lambda: self._switch_test("srs"), 26)
		tabs.pack_start(self.ts_q_btn, True, True, 0)
		tabs.pack_start(self.ts_i_btn, True, True, 0)
		tabs.pack_start(self.ts_s_btn, True, True, 0)
		v.pack_start(tabs, False, False, 0)

		sw = scrolled(145)
		self.ts_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		sw.add(self.ts_box)
		v.pack_start(sw, True, True, 0)
		return v

	def show_test(self):
		self._ts_mode = "quiz"
		self._ts_q_idx = random.randrange(len(self.spec["quizzes"]))
		self._ts_i_idx = 0
		self._switch_test("quiz")
		self.stack.set_visible_child_name("test")

	def _switch_test(self, mode):
		self._ts_mode = mode
		for m, b in (("quiz", self.ts_q_btn), ("interview", self.ts_i_btn), ("srs", self.ts_s_btn)):
			ctx = b.get_style_context()
			ctx.remove_class("primary")
			if m == mode:
				ctx.add_class("primary")
		if mode in ("quiz", "srs"):
			self._render_quiz(srs_only=(mode == "srs"))
		else:
			self._render_interview()

	def _render_quiz(self, srs_only=False):
		clear(self.ts_box)
		pool = self._due_srs_items() if srs_only else self.spec["quizzes"]
		if not pool:
			self.ts_stat.set_markup("0 đến hạn")
			self.ts_box.pack_start(label("<b>Tuyệt! Hôm nay không có câu SRS nào đến hạn ôn.</b>", 0.0, True, "hero_card"), False, False, 0)
			self.ts_box.show_all()
			return
		q = pool[self._ts_q_idx % len(pool)]
		self.ts_stat.set_markup("Quiz %d/%d" % ((self._ts_q_idx % len(pool)) + 1, len(pool)))
		self.ts_box.pack_start(label("<b>%s</b>" % esc(q["q"]), 0.0, True, "card"), False, False, 0)

		fb_lbl = label("", 0.0, True, "hero_card")
		fb_lbl.set_no_show_all(True)

		opts = list(enumerate(q["options"]))
		random.shuffle(opts)
		opt_btns = []

		def pick(oi):
			ok = oi == q["answer"]
			self.state["quiz_stats"]["total"] += 1
			if ok:
				self.state["quiz_stats"]["ok"] += 1
			self._mark_srs(q["id"], ok)
			for b in opt_btns:
				b.set_sensitive(False)
			badge = "<span color='#047857'><b>ĐÚNG!</b></span>" if ok else "<span color='#BE123C'><b>CHƯA ĐÚNG</b></span>"
			fb_lbl.set_markup("%s\n<b>Đáp án:</b> %s\n%s" % (badge, esc(q["options"][q["answer"]]), esc(q["explain"])))
			fb_lbl.show()

		for oi, txt in opts:
			b = wrap_button(txt, lambda x=oi: pick(x))
			opt_btns.append(b)
			self.ts_box.pack_start(b, False, False, 0)

		self.ts_box.pack_start(fb_lbl, False, False, 0)
		self.ts_box.pack_start(
			button("Câu tiếp ›", -1, lambda: (setattr(self, "_ts_q_idx", self._ts_q_idx + 1), self._render_quiz(srs_only)), 30, "primary"),
			False, False, 0
		)
		self.ts_box.show_all()

	def _render_interview(self):
		clear(self.ts_box)
		items = self.spec["interviews"]
		it = items[self._ts_i_idx % len(items)]
		self.ts_stat.set_markup("PV %d/%d" % ((self._ts_i_idx % len(items)) + 1, len(items)))
		self.ts_box.pack_start(label("<b>Câu hỏi tình huống:</b> %s" % esc(it["q"]), 0.0, True, "card"), False, False, 0)

		tv = Gtk.TextView()
		tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
		tv.set_size_request(-1, 64)
		self.ts_box.pack_start(tv, False, False, 0)

		fb_lbl = label("", 0.0, True, "hero_card")
		fb_lbl.set_no_show_all(True)

		def grade():
			buf = tv.get_buffer()
			ans = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False).strip().lower()
			hit, miss = [], []
			for pt_label, kws in it["rubric"]:
				if any(re.search(r"\b" + re.escape(k.lower()), ans) for k in kws):
					hit.append("✓ " + pt_label)
				else:
					miss.append("✗ " + pt_label)
			score = int(round(100 * len(hit) / max(1, len(it["rubric"]))))
			fb_lbl.set_markup(
				"<b>Điểm ý chính: %d/100</b>\n%s\n%s\n\n<b>Câu trả lời mẫu:</b>\n%s"
				% (
					score,
					"<span color='#047857'>%s</span>" % esc(" | ".join(hit)) if hit else "",
					"<span color='#BE123C'>Thiếu: %s</span>" % esc(" | ".join(miss)) if miss else "",
					esc(it["model_answer"]),
				)
			)
			fb_lbl.show()

		self._test_grade_fn = grade
		row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
		row.pack_start(button("Chấm ý (Ctrl+Enter)", -1, grade, 30, "primary"), True, True, 0)
		row.pack_start(
			button("Câu sau ›", 80, lambda: (setattr(self, "_ts_i_idx", self._ts_i_idx + 1), self._render_interview()), 30, "sky"),
			False, False, 0
		)
		self.ts_box.pack_start(row, False, False, 0)
		self.ts_box.pack_start(fb_lbl, False, False, 0)
		self.ts_box.show_all()


def run_app(spec):
	signal.signal(signal.SIGINT, signal.SIG_DFL)
	TechApp(spec)
	Gtk.main()
