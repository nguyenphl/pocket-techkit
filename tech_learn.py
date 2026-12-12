#!/usr/bin/python3
"""Shared GTK3 480x272 Paper-theme interview & mastery engine for PocketCHIP tech apps.

Các chế độ (Postgres, MongoDB, .NET):
  1. Lộ trình (Cơ bản -> Trung cấp -> Nâng cao)   2. Bài ngắn 60s   3. Bất ngờ! (25s)   4. Bài dài (Case)
  5. Test & PV: quiz + tự trả lời chấm rubric (tự đánh giá cuối cùng)   6. Fact & Tip
  7. Why-Not: tự giải thích TRƯỚC khi xem đáp án   8. Luyện theo dạng đề
  9. Lab viết code: judge regex (+ chạy thật SQL trong sqlite với Postgres)
  10. Ôn hôm nay: SRS Leitner thống nhất mọi loại câu + Điểm yếu theo chủ đề + Mock phỏng vấn có giờ
Logic thuần (SRS, rubric, judge, chọn đề) nằm ở tech_core.py để test được không cần GTK.
"""

import json
import os
import random
import signal
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

import tech_chaos  # noqa: E402
import tech_core as core  # noqa: E402

XDG_DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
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
.code_card {
  background-color: #F4F1E8; border: 1px solid #18181B; border-radius: 8px; padding: 6px;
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
		"topic_stats": {},  # topic -> {"ok","partial","total"}
		"drill_done": {},
		"lab_done": {},
		"mock_history": [],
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
		self.reg = core.build_registry(spec)
		self._eid = {id(e["item"]): iid for iid, e in self.reg.items()}
		self._sess = None
		self._force = None
		self._grade_fn = None
		self._cur_sw = None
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
			("lab", self._build_lab),
			("review", self._build_review),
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
			elif cur == "review":
				self._rv_back()
			elif cur == "lab":
				self._lab_back()
			elif cur != "home":
				self.show_home()
			return True
		if (ev.state & Gdk.ModifierType.CONTROL_MASK) and ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
			if self.stack.get_visible_child_name() in ("test", "review", "lab") and self._grade_fn:
				self._grade_fn()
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

	def _entry_of(self, item):
		return self.reg[self._eid[id(item)]]

	def _record(self, iid, grade):
		"""Ghi 1 lần làm bài vào SRS + thống kê chủ đề. grade: ok | partial | fail."""
		e = self.reg.get(iid)
		core.srs_update(self.state, iid, grade, e["topic"] if e else "Khác")
		if e and e["kind"] == "drill":
			self.state.setdefault("drill_done", {})[iid] = grade == "ok"
		if e and e["kind"] == "lab" and grade == "ok":
			self.state.setdefault("lab_done", {})[iid] = True
		save_state(self.app_id, self.state)

	def _to_bottom(self):
		sw = self._cur_sw
		if sw is not None:
			GLib.idle_add(lambda: (sw.get_vadjustment().set_value(sw.get_vadjustment().get_upper()), False)[1])

	def _reset_hooks(self):
		self._force = None
		self._grade_fn = None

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
		self.b_road = button("1. Lộ trình (3 cấp)", -1, self.show_roadmap, 26, "primary")
		self.b_short = button("2. Bài ngắn 60s", -1, self.show_short, 26, "sky")
		self.b_twist = button("3. Bất ngờ! (25s)", -1, self.show_twist, 26, "amber")
		self.b_deep = button("4. Bài dài (Case)", -1, self.show_deep, 26, "mint")
		self.b_test = button("5. Test & Phỏng vấn", -1, self.show_test, 26, "rose")
		self.b_facts = button("6. Fact & Tip", -1, self.show_facts, 26, "sky")
		self.b_whynot = button("7. Why-Not (tự giải thích)", -1, self.show_whynot, 26, "amber")
		self.b_drill = button("8. Luyện Dạng đề", -1, self.show_drill, 26, "primary")
		self.b_lab = button("9. Lab viết code", -1, self.show_lab, 26, "mint")
		self.b_review = button("10. Ôn hôm nay", -1, self.show_review, 26, "rose")
		grid.attach(self.b_road, 0, 0, 1, 1)
		grid.attach(self.b_short, 1, 0, 1, 1)
		grid.attach(self.b_twist, 0, 1, 1, 1)
		grid.attach(self.b_deep, 1, 1, 1, 1)
		grid.attach(self.b_test, 0, 2, 1, 1)
		grid.attach(self.b_facts, 1, 2, 1, 1)
		grid.attach(self.b_whynot, 0, 3, 1, 1)
		grid.attach(self.b_drill, 1, 3, 1, 1)
		grid.attach(self.b_lab, 0, 4, 1, 1)
		grid.attach(self.b_review, 1, 4, 1, 1)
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
		due_n = len(core.due_ids(self.state, self.reg))
		pct = int(round(100 * done_l / max(1, tot_l)))
		self.h_title.set_markup(esc(self.spec["title"]))
		self.h_stat.set_markup("%d%% (%d/%d bài)" % (pct, done_l, tot_l))
		self.h_sub.set_markup("<small>%s</small>" % esc(self.spec["tagline"]))
		self.b_review.get_child().set_text("10. Ôn hôm nay" + (" (%d đến hạn)" % due_n if due_n else ""))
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
		self._record(self._entry_of(tw)["id"], "ok" if ok else "fail")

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

	# ---------------- RENDERERS DÙNG CHUNG ----------------
	# Mỗi renderer vẽ 1 mục vào `box`, và gọi done_cb(grade) đúng 1 lần (grade: ok|partial|fail).
	# Chúng đặt self._force (ép kết thúc khi hết giờ) và self._grade_fn (Ctrl+Enter).
	def _slot(self, box):
		s = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		box.pack_start(s, False, False, 0)
		return s

	def _rate_row(self, slot, on_rate, names):
		"""names: [(grade, text, css_class)]"""
		row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4, homogeneous=True)
		btns = []

		def rate(g):
			for b in btns:
				b.set_sensitive(False)
			on_rate(g)

		for g, txt, cls in names:
			b = button(txt, -1, lambda x=g: rate(x), 28, cls)
			btns.append(b)
			row.pack_start(b, True, True, 0)
		slot.pack_start(label("<small>Tự đánh giá thật lòng — quyết định lịch ôn lại:</small>", 0.0, True, "muted"), False, False, 0)
		slot.pack_start(row, False, False, 0)
		slot.show_all()

	def _r_mcq(self, box, entry, done_cb):
		v = core.mcq_view(entry)
		st = {"done": False}
		box.pack_start(label("<b>%s</b>" % esc(v["q"]), 0.0, True, "card"), False, False, 0)
		if v.get("code"):
			box.pack_start(label("<tt>%s</tt>" % esc(v["code"]), 0.0, True, "code_card"), False, False, 0)
		fb = label("", 0.0, True, "hero_card")
		fb.set_no_show_all(True)
		btns = []

		def finish(chosen):
			if st["done"]:
				return
			st["done"] = True
			ok = chosen == v["answer"]
			for b in btns:
				b.set_sensitive(False)
			if ok:
				badge = "<span color='#047857'><b>ĐÚNG!</b></span>"
			elif chosen < 0:
				badge = "<span color='#BE123C'><b>HẾT GIỜ</b></span>"
			else:
				badge = "<span color='#BE123C'><b>CHƯA ĐÚNG</b></span>"
			fb.set_markup("%s\n<b>Đáp án:</b> %s\n%s" % (badge, esc(v["options"][v["answer"]]), esc(v["explain"])))
			fb.show()
			done_cb("ok" if ok else "fail")
			self._to_bottom()

		self._force = lambda: finish(-1)
		opts = list(enumerate(v["options"]))
		random.shuffle(opts)
		for oi, txt in opts:
			b = wrap_button(txt, lambda x=oi: finish(x))
			btns.append(b)
			box.pack_start(b, False, False, 0)
		box.pack_start(fb, False, False, 0)

	def _r_whynot(self, box, entry, done_cb):
		it = entry["item"]
		st = {"shown": False, "done": False}
		box.pack_start(label("<span color='#BE123C'><b>Hỏi ngược: %s</b></span>" % esc(it["q"]), 0.0, True, "card"), False, False, 0)
		box.pack_start(label("<small>Tự giải thích trước (bản chất vật lý -> cách Senior -> ngoại lệ), rồi mới xem đáp án. Gõ hoặc nói thầm đều được.</small>", 0.0, True, "muted"), False, False, 0)
		tv = Gtk.TextView()
		tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
		tv.set_size_request(-1, 56)
		box.pack_start(tv, False, False, 0)
		reveal_btn = button("Xem đáp án", -1, lambda: reveal(), 28, "primary")
		box.pack_start(reveal_btn, False, False, 0)
		card = label("", 0.0, True, "card")
		card.set_no_show_all(True)
		box.pack_start(card, False, False, 0)
		slot = self._slot(box)

		def on_rate(g):
			if not st["done"]:
				st["done"] = True
				done_cb(g)

		def reveal():
			if st["shown"]:
				return
			st["shown"] = True
			reveal_btn.set_sensitive(False)
			card.set_markup(
				"<b>1. Bản chất vật lý (RAM/Disk/Lock/Net):</b>\n%s\n\n"
				"<span color='#047857'><b>2. Cách chuẩn Senior:</b></span>\n%s\n\n"
				"<span color='#0369A1'><b>3. Ngoại lệ (khi nào vẫn dùng?):</b></span>\n%s"
				% (esc(it["physics"]), esc(it["senior"]), esc(it["exception"]))
			)
			card.show()
			self._rate_row(slot, on_rate, [("ok", "Nhớ rõ", "mint"), ("partial", "Mơ hồ", "amber"), ("fail", "Quên", "rose")])
			self._to_bottom()

		self._grade_fn = reveal

		def force():
			reveal()
			on_rate("fail")

		self._force = force

	def _r_interview(self, box, entry, done_cb):
		it = entry["item"]
		st = {"graded": False, "done": False, "score": 0}
		box.pack_start(label("<b>Câu hỏi tình huống:</b> %s" % esc(it["q"]), 0.0, True, "card"), False, False, 0)
		tv = Gtk.TextView()
		tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
		tv.set_size_request(-1, 70)
		box.pack_start(tv, False, False, 0)
		fb = label("", 0.0, True, "hero_card")
		fb.set_no_show_all(True)

		def on_rate(g):
			if not st["done"]:
				st["done"] = True
				done_cb(g)

		def grade():
			if st["graded"]:
				return
			st["graded"] = True
			buf = tv.get_buffer()
			ans = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
			hits, miss, score, short = core.grade_rubric(ans, it["rubric"])
			st["score"] = score
			parts = ["<b>Khớp từ khoá: %d/100</b> <small>(máy chỉ đếm từ khoá — bạn mới là giám khảo)</small>" % score]
			if short:
				parts.append("<span color='#B45309'>Trả lời ngắn (&lt;%d từ). PV thật cần nói đủ: cơ chế -> hậu quả -> cách xử lý -> trade-off.</span>" % core.MIN_ANSWER_WORDS)
			if hits:
				parts.append("<span color='#047857'>%s</span>" % esc(" | ".join("✓ " + h for h in hits)))
			if miss:
				parts.append("<span color='#BE123C'>Thiếu: %s</span>" % esc(" | ".join(miss)))
			parts.append("\n<b>Câu trả lời mẫu:</b>\n%s" % esc(it["model_answer"]))
			fb.set_markup("\n".join(parts))
			fb.show()
			self._rate_row(slot, on_rate, [("ok", "✓ Đạt", "mint"), ("partial", "◐ Một phần", "amber"), ("fail", "✗ Chưa", "rose")])
			self._to_bottom()

		def force():
			grade()
			sc = st["score"]
			on_rate("ok" if sc >= 70 else "partial" if sc >= 40 else "fail")

		self._grade_fn = grade
		self._force = force
		box.pack_start(button("Chấm & xem mẫu (Ctrl+Enter)", -1, grade, 30, "primary"), False, False, 0)
		box.pack_start(fb, False, False, 0)
		slot = self._slot(box)

	def _r_lab(self, box, entry, done_cb):
		lb = entry["item"]
		lvl = {"basic": "Cơ bản", "mid": "Trung cấp", "adv": "Nâng cao"}.get(lb.get("level"), "")
		st = {"done": False, "hints": 0, "sol": False}
		box.pack_start(label("<b>%s</b> <small>[%s · %s]</small>" % (esc(lb["title"]), esc(lvl), esc(entry["topic"])), 0.0, True, "title"), False, False, 0)
		box.pack_start(label(esc(lb["task"]), 0.0, True, "card"), False, False, 0)
		if lb.get("chaos"):
			box.pack_start(label("<small>%s</small>" % esc(tech_chaos.API_HELP), 0.0, True, "muted"), False, False, 0)
		tv = Gtk.TextView()
		tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
		tv.set_size_request(-1, 110)
		tv.get_buffer().set_text(lb["starter"])
		box.pack_start(tv, False, False, 0)
		res = label("", 0.0, True, "hero_card")
		res.set_no_show_all(True)

		def text():
			buf = tv.get_buffer()
			return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)

		def finish(grade):
			if not st["done"]:
				st["done"] = True
				done_cb(grade)

		def judge():
			ok, msgs = core.judge_lab(lb, text())
			if ok:
				finish("partial" if (st["hints"] or st["sol"]) else "ok")
				res.set_markup("<span color='#047857'><b>ĐẠT</b></span> %s\n\n<b>Giải thích:</b> %s" % (esc(" ".join(msgs)), esc(lb["explain"])))
			else:
				res.set_markup("<span color='#BE123C'><b>CHƯA ĐẠT</b></span>\n%s" % esc("\n".join(msgs)))
			res.show()
			self._to_bottom()

		def hint():
			hs = lb["hints"]
			st["hints"] = min(st["hints"] + 1, len(hs))
			res.set_markup("<b>Gợi ý %d/%d:</b> %s" % (st["hints"], len(hs), esc(hs[st["hints"] - 1])))
			res.show()
			self._to_bottom()

		def solution():
			st["sol"] = True
			finish("fail")
			res.set_markup("<b>Lời giải mẫu:</b>\n<tt>%s</tt>\n\n<b>Giải thích:</b> %s" % (esc(lb["solution"]), esc(lb["explain"])))
			res.show()
			self._to_bottom()

		def force():
			ok, _ = core.judge_lab(lb, text())
			if ok:
				judge()
			else:
				solution()

		self._grade_fn = judge
		self._force = force
		row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4, homogeneous=True)
		row.pack_start(button("Chấm (Ctrl+Enter)", -1, judge, 28, "primary"), True, True, 0)
		row.pack_start(button("Gợi ý", -1, hint, 28, "amber"), True, True, 0)
		row.pack_start(button("Lời giải", -1, solution, 28, "rose"), True, True, 0)
		box.pack_start(row, False, False, 0)
		box.pack_start(res, False, False, 0)

	# ---------------- WHY-NOT & MSA (tự giải thích trước) ----------------
	def _build_whynot(self):
		v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		self.wn_cnt = label("", 1.0, False, "pill")
		v.pack_start(self._topbar("<b>Why-Not &amp; MSA — tự giải thích trước</b>", self.show_home, self.wn_cnt), False, False, 0)

		sw = scrolled(135)
		self.wn_sw = sw
		self.wn_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		sw.add(self.wn_box)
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
		clear(self.wn_box)
		self._reset_hooks()
		self._cur_sw = self.wn_sw
		if not items:
			self.wn_cnt.set_markup("0/0")
			self.wn_box.pack_start(label("Chưa có dữ liệu Why-Not.", 0.0, True, "card"), False, False, 0)
			self.wn_box.show_all()
			return
		it = items[self._wn_idx % len(items)]
		entry = self._entry_of(it)
		self.wn_cnt.set_markup("%d/%d · %s" % ((self._wn_idx % len(items)) + 1, len(items), esc(entry["topic"])))
		self._r_whynot(self.wn_box, entry, lambda g, eid=entry["id"]: self._record(eid, g))
		self.wn_box.show_all()
		self.wn_sw.get_vadjustment().set_value(0)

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
			self._record(q["id"], "ok" if ok else "fail")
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
		self.ts_s_btn = button("Ôn hôm nay ›", -1, lambda: self._switch_test("srs"), 26)
		tabs.pack_start(self.ts_q_btn, True, True, 0)
		tabs.pack_start(self.ts_i_btn, True, True, 0)
		tabs.pack_start(self.ts_s_btn, True, True, 0)
		v.pack_start(tabs, False, False, 0)

		sw = scrolled(145)
		self.ts_sw = sw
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
		if mode == "srs":
			self.show_review("today")
			return
		self._ts_mode = mode
		for m, b in (("quiz", self.ts_q_btn), ("interview", self.ts_i_btn)):
			ctx = b.get_style_context()
			ctx.remove_class("primary")
			if m == mode:
				ctx.add_class("primary")
		if mode == "quiz":
			self._render_quiz()
		else:
			self._render_interview()

	def _render_quiz(self):
		clear(self.ts_box)
		self._reset_hooks()
		self._cur_sw = self.ts_sw
		pool = self.spec["quizzes"]
		q = pool[self._ts_q_idx % len(pool)]
		entry = self._entry_of(q)
		self.ts_stat.set_markup("Quiz %d/%d" % ((self._ts_q_idx % len(pool)) + 1, len(pool)))

		def done(g):
			qs = self.state["quiz_stats"]
			qs["total"] += 1
			if g == "ok":
				qs["ok"] += 1
			self._record(entry["id"], g)

		self._r_mcq(self.ts_box, entry, done)
		self.ts_box.pack_start(
			button("Câu tiếp ›", -1, lambda: (setattr(self, "_ts_q_idx", self._ts_q_idx + 1), self._render_quiz()), 30, "primary"),
			False, False, 0
		)
		self.ts_box.show_all()
		self.ts_sw.get_vadjustment().set_value(0)

	def _render_interview(self):
		clear(self.ts_box)
		self._reset_hooks()
		self._cur_sw = self.ts_sw
		items = self.spec["interviews"]
		it = items[self._ts_i_idx % len(items)]
		entry = self._entry_of(it)
		self.ts_stat.set_markup("PV %d/%d · %s" % ((self._ts_i_idx % len(items)) + 1, len(items), esc(entry["topic"])))
		self._r_interview(self.ts_box, entry, lambda g: self._record(entry["id"], g))
		self.ts_box.pack_start(
			button("Câu sau ›", -1, lambda: (setattr(self, "_ts_i_idx", self._ts_i_idx + 1), self._render_interview()), 28, "sky"),
			False, False, 0
		)
		self.ts_box.show_all()
		self.ts_sw.get_vadjustment().set_value(0)

	# ---------------- LAB VIẾT CODE ----------------
	def _build_lab(self):
		v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		self.lb_stat = label("", 1.0, False, "pill")
		v.pack_start(self._topbar("<b>Lab viết code (có judge)</b>", self._lab_back, self.lb_stat), False, False, 0)
		sw = scrolled(150)
		self.lb_sw = sw
		self.lb_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		sw.add(self.lb_box)
		v.pack_start(sw, True, True, 0)
		return v

	def show_lab(self):
		self._render_lab_list()
		self.stack.set_visible_child_name("lab")

	def _lab_back(self):
		if getattr(self, "_lab_open", None):
			self._render_lab_list()
		else:
			self.show_home()

	def _render_lab_list(self):
		self._lab_open = None
		clear(self.lb_box)
		self._reset_hooks()
		labs = self.spec.get("labs") or []
		done = self.state.get("lab_done", {})
		self.lb_stat.set_markup("%d/%d ✓" % (sum(1 for lb in labs if done.get(lb["id"])), len(labs)))
		if not labs:
			self.lb_box.pack_start(label("Chưa có lab nào.", 0.0, True, "card"), False, False, 0)
		self.lb_box.pack_start(
			label("<small>Gõ code vào ô, bấm Chấm. Gợi ý/xem lời giải sẽ làm lịch ôn lại dày hơn.</small>", 0.0, True, "muted"), False, False, 0
		)
		names = {"basic": "Cơ bản", "mid": "Trung cấp", "adv": "Nâng cao"}
		for lvl in ("basic", "mid", "adv"):
			for lb in labs:
				if lb.get("level") != lvl:
					continue
				mark = "✓ " if done.get(lb["id"]) else ""
				txt = "%s[%s] %s" % (mark, names[lvl], lb["title"])
				self.lb_box.pack_start(wrap_button(txt, lambda x=lb: self._open_lab(x), "mint" if mark else ""), False, False, 0)
		self.lb_box.show_all()
		self.lb_sw.get_vadjustment().set_value(0)

	def _open_lab(self, lb):
		self._lab_open = lb
		clear(self.lb_box)
		self._reset_hooks()
		self._cur_sw = self.lb_sw
		entry = self._entry_of(lb)
		self._r_lab(self.lb_box, entry, lambda g: self._record(entry["id"], g))
		self.lb_box.pack_start(button("‹ Danh sách lab", -1, self._render_lab_list, 28), False, False, 0)
		self.lb_box.show_all()
		self.lb_sw.get_vadjustment().set_value(0)

	# ---------------- ÔN HÔM NAY / ĐIỂM YẾU / MOCK ----------------
	def _build_review(self):
		v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		self.rv_stat = label("", 1.0, False, "pill")
		v.pack_start(self._topbar("<b>Ôn tập &amp; Mock phỏng vấn</b>", self._rv_back, self.rv_stat), False, False, 0)
		tabs = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4, homogeneous=True)
		self.rv_tabs = []
		for key, nm in (("today", "Hôm nay"), ("weak", "Điểm yếu"), ("mock", "Mock PV")):
			b = button(nm, -1, lambda k=key: self.show_review(k), 26)
			self.rv_tabs.append((key, b))
			tabs.pack_start(b, True, True, 0)
		v.pack_start(tabs, False, False, 0)
		sw = scrolled(145)
		self.rv_sw = sw
		self.rv_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
		sw.add(self.rv_box)
		v.pack_start(sw, True, True, 0)
		return v

	def show_review(self, tab="today"):
		self._sess = None
		self._stop_timer()
		self._rv_tab = tab if isinstance(tab, str) else "today"
		self._render_rv_tab()
		self.stack.set_visible_child_name("review")

	def _rv_back(self):
		if self._sess:
			self._sess = None
			self._stop_timer()
			self._render_rv_tab()
		else:
			self.show_home()

	def _render_rv_tab(self):
		for k, b in self.rv_tabs:
			ctx = b.get_style_context()
			ctx.remove_class("primary")
			if k == self._rv_tab:
				ctx.add_class("primary")
		clear(self.rv_box)
		self._reset_hooks()
		self.rv_stat.set_markup("")
		self._cur_sw = self.rv_sw
		{"today": self._rv_today, "weak": self._rv_weak, "mock": self._rv_mock}[self._rv_tab]()
		self.rv_box.show_all()
		self.rv_sw.get_vadjustment().set_value(0)

	def _rv_today(self):
		due = core.due_ids(self.state, self.reg)
		fresh = core.unseen_ids(self.state, self.reg)
		kinds = {}
		for iid in due:
			k = core.KIND_LABEL[self.reg[iid]["kind"]]
			kinds[k] = kinds.get(k, 0) + 1
		det = ", ".join("%s %d" % kv for kv in sorted(kinds.items())) or "không có"
		self.rv_stat.set_markup("%d đến hạn" % len(due))
		self.rv_box.pack_start(
			label(
				"<b>Hôm nay</b>\n• Đến hạn ôn lại: <b>%d</b> (%s)\n• Chưa học lần nào: %d / %d mục\n"
				"<small>Phiên 10 mục: câu đến hạn trước, thiếu thì bù mục mới của chủ đề yếu nhất. Trộn đủ loại: quiz, sự cố, dạng đề, why-not, PV, lab.</small>"
				% (len(due), esc(det), len(fresh), len(self.reg)),
				0.0, True, "card",
			),
			False, False, 0,
		)
		ids = core.pick_session(self.state, self.reg, 10)
		if ids:
			self.rv_box.pack_start(button("Bắt đầu phiên ôn (%d mục)" % len(ids), -1, lambda: self._sess_start(ids, "today"), 30, "primary"), False, False, 0)

	def _rv_weak(self):
		rows = core.weak_topics(self.state, self.reg, limit=99)
		self.rv_stat.set_markup("%d chủ đề" % len(rows))
		self.rv_box.pack_start(
			label("<small>Yếu nhất lên đầu. Điểm = đúng + 0.5 × mơ hồ, trên mọi lần làm bài của chủ đề.</small>", 0.0, True, "muted"), False, False, 0
		)
		for topic, ok, total, pct, n in rows:
			if pct is None:
				bar, info = "▱" * 10, "chưa luyện · %d mục" % n
			else:
				k = pct // 10
				bar, info = "▰" * k + "▱" * (10 - k), "%d%% · %d lần · %d mục" % (pct, total, n)
			card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
			card.get_style_context().add_class("card")
			card.pack_start(label("<b>%s</b>\n<tt>%s</tt> %s" % (esc(topic), bar, esc(info)), 0.0, True), False, False, 0)
			card.pack_start(button("Luyện chủ đề này ›", -1, lambda t=topic: self._sess_start(self._topic_ids(t), "topic"), 26, "sky"), False, False, 0)
			self.rv_box.pack_start(card, False, False, 0)

	def _topic_ids(self, topic, n=8):
		ids = [iid for iid, e in self.reg.items() if e["topic"] == topic]
		due = set(core.due_ids(self.state, self.reg))
		random.shuffle(ids)
		ids.sort(key=lambda i: (0 if i in due else 1 if i not in self.state["srs"] else 2, self.state["srs"].get(i, {}).get("box", 0)))
		return ids[:n]

	def _rv_mock(self):
		hist = self.state.get("mock_history", [])[-3:]
		h = "\n".join("• %s: %d%% (%d câu)" % (x["date"], x["score"], x["n"]) for x in reversed(hist)) or "Chưa có lần mock nào."
		self.rv_stat.set_markup("")
		self.rv_box.pack_start(
			label(
				"<b>Mock phỏng vấn</b>\n6 câu trộn: 2 PV tự luận, 1 why-not, 1 sự cố, 1 dạng đề, 1 lab; mỗi câu có đồng hồ (45s trắc nghiệm, 75s why-not, 3 phút PV, 4 phút lab). "
				"Hết giờ tính là chưa đạt. Không xem tài liệu.\n\n<b>3 lần gần nhất</b>\n%s" % esc(h),
				0.0, True, "card",
			),
			False, False, 0,
		)
		self.rv_box.pack_start(button("Bắt đầu Mock (6 câu, có giờ)", -1, lambda: self._sess_start(core.pick_mock(self.reg), "mock"), 30, "primary"), False, False, 0)

	# ----- phiên làm bài (dùng cho Hôm nay / Chủ đề / Mock)
	def _sess_start(self, ids, mode):
		if not ids:
			return
		self._sess = {"ids": ids, "i": 0, "res": [], "mode": mode, "cur_done": False}
		self._sess_render()

	def _rv_update_stat(self):
		s = self._sess
		t = " · %ds" % self._rem if s["mode"] == "mock" and not s["cur_done"] else ""
		self.rv_stat.set_markup("%d/%d%s" % (min(s["i"] + 1, len(s["ids"])), len(s["ids"]), t))

	def _sess_render(self):
		s = self._sess
		self._stop_timer()
		clear(self.rv_box)
		self._reset_hooks()
		self._cur_sw = self.rv_sw
		if s["i"] >= len(s["ids"]):
			self._sess_summary()
			return
		s["cur_done"] = False
		iid = s["ids"][s["i"]]
		e = self.reg[iid]
		self._rem = 0
		self._rv_update_stat()
		self.rv_box.pack_start(label("<small>[%s] · %s</small>" % (core.KIND_LABEL[e["kind"]], esc(e["topic"])), 0.0, True, "muted"), False, False, 0)
		nxt = {}

		def done(grade):
			if s["cur_done"]:
				return
			s["cur_done"] = True
			self._stop_timer()
			self._record(iid, grade)
			s["res"].append((iid, grade))
			nxt["b"].get_child().set_text("Xem kết quả ›" if s["i"] + 1 >= len(s["ids"]) else "Tiếp ›")
			nxt["b"].get_style_context().add_class("primary")
			self._rv_update_stat()
			self._to_bottom()

		def advance():
			s["i"] += 1
			self._sess_render()

		{"quiz": self._r_mcq, "twist": self._r_mcq, "drill": self._r_mcq, "whynot": self._r_whynot,
		 "interview": self._r_interview, "lab": self._r_lab}[e["kind"]](self.rv_box, e, done)
		nxt["b"] = button("Bỏ qua ›", -1, advance, 28)
		self.rv_box.pack_start(nxt["b"], False, False, 0)
		self.rv_box.show_all()
		self.rv_sw.get_vadjustment().set_value(0)
		if s["mode"] == "mock":
			self._start_item_timer({"interview": 180, "whynot": 75, "lab": 240}.get(e["kind"], 45))

	def _start_item_timer(self, secs):
		self._rem = secs
		self._rv_update_stat()

		def tick():
			self._rem -= 1
			self._rv_update_stat()
			if self._rem <= 0:
				self._timer_id = None
				if self._force and self._sess and not self._sess["cur_done"]:
					self._force()
				return False
			return True

		self._timer_id = GLib.timeout_add(1000, tick)

	def _sess_summary(self):
		s = self._sess
		n = len(s["ids"])
		res = s["res"]
		ok = sum(1 for _, g in res if g == "ok")
		part = sum(1 for _, g in res if g == "partial")
		score = int(round(100 * (ok + 0.5 * part) / max(1, n)))
		by_topic = {}
		for iid, g in res:
			t = self.reg[iid]["topic"]
			by_topic.setdefault(t, []).append(g)
		lines = []
		for t, gs in sorted(by_topic.items(), key=lambda kv: sum(1 for g in kv[1] if g == "ok") / len(kv[1])):
			lines.append("• %s: %d/%d đạt" % (t, sum(1 for g in gs if g == "ok"), len(gs)))
		skipped = n - len(res)
		if s["mode"] == "mock":
			hist = self.state.setdefault("mock_history", [])
			hist.append({"date": time_today(), "score": score, "n": n})
			del hist[:-20]
			save_state(self.app_id, self.state)
		self.rv_stat.set_markup("%d%%" % score)
		self.rv_box.pack_start(
			label(
				"<b>Kết quả: %d%%</b>  (✓ %d · ◐ %d · ✗ %d%s)\n\n<b>Theo chủ đề (yếu → mạnh):</b>\n%s\n\n"
				"<small>Câu sai/mơ hồ đã được xếp lịch ôn lại. Xem tab Điểm yếu để luyện đúng chủ đề.</small>"
				% (score, ok, part, len(res) - ok - part, (" · bỏ qua %d" % skipped) if skipped else "", esc("\n".join(lines) or "(chưa làm câu nào)")),
				0.0, True, "hero_card",
			),
			False, False, 0,
		)
		mode = s["mode"]
		again = (lambda: self._sess_start(core.pick_mock(self.reg), "mock")) if mode == "mock" else (
			lambda: self._sess_start(core.pick_session(self.state, self.reg, 10), "today"))
		row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4, homogeneous=True)
		row.pack_start(button("Phiên mới", -1, again, 28, "primary"), True, True, 0)
		row.pack_start(button("Về menu", -1, lambda: self.show_review(self._rv_tab), 28), True, True, 0)
		self.rv_box.pack_start(row, False, False, 0)
		self.rv_box.show_all()


def time_today():
	import datetime

	return datetime.date.today().isoformat()


def run_app(spec):
	signal.signal(signal.SIGINT, signal.SIG_DFL)
	TechApp(spec)
	Gtk.main()
