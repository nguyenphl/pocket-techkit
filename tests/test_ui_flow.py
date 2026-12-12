"""Chạy thử luồng UI của tech_learn.py bằng stub gi (không cần GTK). Dùng spec mini hoặc spec thật (TEST_SPEC=đường dẫn file data)."""
import importlib.util
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import fake_gi  # noqa: E402

fake_gi.install()
import tech_core as core  # noqa: E402
import tech_learn as tl  # noqa: E402

OPTS = ["đúng-A", "sai-B dài hơn một chút", "sai-C", "sai-D"]
MINI = {
	"app_id": "t", "title": "T", "tagline": "tag",
	"topics": ["T1", "T2"],
	"lessons": [{"id": "l1", "level": "basic", "title": "L", "steps": [{"tag": "x", "heading": "h", "body": "b"}]}],
	"shorts": [{"id": "s1", "title": "S", "core": "c", "analogy": "a", "one_liner": "o"}],
	"twists": [{"id": "tw1", "topic": "T1", "scenario": "sc", "options": OPTS, "answer": 0, "why": "w", "interview_say": "i"}],
	"deeps": [{"id": "d1", "title": "D", "sections": [["h", "b"]], "qa_q": "q", "qa_a": "a"}],
	"quizzes": [{"id": "q1", "topic": "T1", "q": "Q1?", "options": OPTS, "answer": 0, "explain": "e"}],
	"interviews": [{"id": "iv1", "topic": "T2", "q": "PV?", "rubric": [["MVCC", ["xmin", "xmax", "dead tuple", "vacuum"]]], "model_answer": "mẫu"}],
	"facts": [{"kind": "k", "title": "t", "body": "b", "tip": "t"}],
	"whynots": [{"id": "wn1", "topic": "T1", "tag": "tg", "q": "WN?", "physics": "p", "senior": "s", "exception": "e"}],
	"topic_drills": [{"title": "Pack", "topic": "T2", "summary": "s", "questions": [{"id": "dr1", "q": "DQ?", "code": "x=1", "options": OPTS, "answer": 0, "explain": "e"}]}],
	"labs": [{"id": "lb1", "topic": "T2", "level": "mid", "title": "Lab", "task": "t", "starter": "SELECT 1", "hints": ["h1", "h2"],
		"solution": "UPDATE s SET q=q-1 WHERE q >= 1", "explain": "ex", "checks": {"must": [["where\\s+q\\s*>=", "điều kiện"]], "forbid": []}},
		{"id": "lb2", "topic": "T1", "level": "adv", "title": "Chaos", "task": "t", "starter": "def handle(msg, db):\n    db.add('b', -msg['a'])\n", "hints": ["h"],
		"solution": "def handle(msg, db):\n    with db.tx():\n        if db.put_if_absent('d:' + msg['id'], True):\n            db.add('b', -msg['a'])\n", "explain": "ex",
		"chaos": {"entry": "handle", "db": {"b": 10}, "messages": [{"id": "m1", "a": 3}], "expect": {"b": 7}}}],
}


def load_spec():
	p = os.environ.get("TEST_SPEC")
	if not p:
		return MINI
	sys.path.insert(0, os.path.dirname(os.path.abspath(p)))
	s = importlib.util.spec_from_file_location("realdata", p)
	m = importlib.util.module_from_spec(s)
	s.loader.exec_module(m)
	return m.SPEC


def walk(w):
	yield w
	for c in getattr(w, "children", []):
		yield from walk(c)


def buttons(root):
	return [w for w in walk(root) if "clicked" in w.handlers]


def find_btn(root, prefix):
	for b in buttons(root):
		if b.text.startswith(prefix) and b.sens:
			return b
	return None


def textview(root):
	for w in walk(root):
		if isinstance(w, fake_gi.TextView):
			return w
	return None


class UI(unittest.TestCase):
	def setUp(self):
		self.tmp = tempfile.mkdtemp()
		tl.XDG_DATA = self.tmp
		random.seed(3)
		self.spec = load_spec()
		self.app = tl.TechApp(self.spec)
		self.reg = self.app.reg

	def answer_current(self, box, e, correct=True):
		k, it = e["kind"], e["item"]
		if k in ("quiz", "twist", "drill"):
			v = core.mcq_view(e)
			target = v["options"][v["answer"]] if correct else [o for i, o in enumerate(v["options"]) if i != v["answer"]][0]
			b = [b for b in buttons(box) if b.text == target][0]
			b.emit_click()
		elif k == "whynot":
			find_btn(box, "Xem đáp án").emit_click()
			find_btn(box, "Nhớ rõ" if correct else "Quên").emit_click()
		elif k == "interview":
			textview(box).buf = " ".join(kw for _, kws in it["rubric"] for kw in kws) + " " + it["model_answer"] if correct else "không biết"
			find_btn(box, "Chấm").emit_click()
			find_btn(box, "✓ Đạt" if correct else "✗ Chưa").emit_click()
		elif k == "lab":
			if correct:
				textview(box).buf = it["solution"]
				find_btn(box, "Chấm").emit_click()
			else:
				find_btn(box, "Lời giải").emit_click()

	def run_session(self, correct=True):
		a = self.app
		while a._sess and a._sess["i"] < len(a._sess["ids"]):
			iid = a._sess["ids"][a._sess["i"]]
			self.answer_current(a.rv_box, self.reg[iid], correct)
			nxt = [b for b in buttons(a.rv_box) if b.text in ("Tiếp ›", "Xem kết quả ›")]
			self.assertTrue(nxt, "sau khi trả lời phải có nút Tiếp (%s)" % iid)
			nxt[0].emit_click()

	def test_today_session_records_srs(self):
		a = self.app
		a.show_home()
		a.show_review("today")
		find_btn(a.rv_box, "Bắt đầu phiên ôn").emit_click()
		n = len(a._sess["ids"])
		self.run_session(True)
		self.assertEqual(len(a.state["srs"]), n)
		self.assertTrue(all(r["box"] >= 1 for r in a.state["srs"].values()))
		self.assertIn("Kết quả: 100%", a.rv_box.children[-2].markup)

	def test_wrong_answers_due_again_and_weak_topics(self):
		a = self.app
		a.show_review("today")
		find_btn(a.rv_box, "Bắt đầu phiên ôn").emit_click()
		self.run_session(False)
		self.assertTrue(core.due_ids(a.state, self.reg))
		a.show_home()
		self.assertIn("đến hạn", a.b_review.text)
		a.show_review("weak")
		self.assertTrue(find_btn(a.rv_box, "Luyện chủ đề này"))
		find_btn(a.rv_box, "Luyện chủ đề này").emit_click()
		self.assertTrue(a._sess["ids"])

	def test_mock_with_timeout_force(self):
		a = self.app
		a.show_review("mock")
		find_btn(a.rv_box, "Bắt đầu Mock").emit_click()
		self.assertEqual(a._sess["mode"], "mock")
		total = len(a._sess["ids"])
		for _ in range(total):
			self.assertIsNotNone(a._force)
			a._force()  # hết giờ
			find_btn(a.rv_box, "Tiếp ›") or find_btn(a.rv_box, "Xem kết quả ›")
			[b for b in buttons(a.rv_box) if b.text in ("Tiếp ›", "Xem kết quả ›")][0].emit_click()
		self.assertEqual(len(a.state["mock_history"]), 1)
		self.assertEqual(a.state["mock_history"][0]["score"], 0)
		a.show_review("mock")
		self.assertIn("0%", a.rv_box.children[0].markup)

	def test_standalone_pages(self):
		a = self.app
		a.show_whynot()
		self.assertTrue(find_btn(a.wn_box, "Xem đáp án"))
		find_btn(a.wn_box, "Xem đáp án").emit_click()
		find_btn(a.wn_box, "Mơ hồ").emit_click()
		self.assertTrue(any(k.startswith("wn") or k.startswith("whynot_") for k in a.state["srs"]))
		a._shift_whynot(1)
		a.show_twist()
		tw = a.spec["twists"][a._tw_idx]
		a._answer_twist(tw["answer"])
		self.assertIn(a._entry_of(tw)["id"], a.state["srs"])
		a.show_drill()
		a._start_drill_pack(a.spec["topic_drills"][0])
		q = a.spec["topic_drills"][0]["questions"][0]
		[b for b in buttons(a.dr_box) if b.text == q["options"][q["answer"]]][0].emit_click()
		self.assertTrue(a.state["drill_done"][q["id"]])
		a.show_test()
		a._switch_test("interview")
		a._switch_test("quiz")
		a._switch_test("srs")
		self.assertEqual(a.stack.get_visible_child_name(), "review")

	def test_lab_page(self):
		a = self.app
		a.show_lab()
		labs = a.spec["labs"]
		self.assertTrue(labs)
		lb = labs[0]
		a._open_lab(lb)
		textview(a.lb_box).buf = lb["solution"]
		find_btn(a.lb_box, "Chấm").emit_click()
		self.assertTrue(a.state["lab_done"][lb["id"]])
		a._lab_back()
		self.assertIn("✓", a.lb_stat.markup)

	def test_chaos_lab_shows_api_and_judges(self):
		a = self.app
		chaos_labs = [x for x in a.spec["labs"] if x.get("chaos")]
		if not chaos_labs:
			self.skipTest("spec không có lab chaos")
		lb = chaos_labs[0]
		a._open_lab(lb)
		self.assertTrue(any("db.put_if_absent" in w.markup for w in walk(a.lb_box)))
		find_btn(a.lb_box, "Chấm").emit_click()  # starter ngây thơ
		self.assertFalse(a.state["lab_done"].get(lb["id"]))
		self.assertTrue(any("CHƯA ĐẠT" in w.markup and "TRÙNG" in w.markup for w in walk(a.lb_box)))
		textview(a.lb_box).buf = lb["solution"]
		find_btn(a.lb_box, "Chấm").emit_click()
		self.assertTrue(a.state["lab_done"][lb["id"]])

	def test_all_items_render_in_session(self):
		"""Mọi mục trong registry phải render được trong phiên (bắt lỗi dữ liệu/KeyError)."""
		a = self.app
		for iid in self.reg:
			a._sess_start([iid], "today")
			self.answer_current(a.rv_box, self.reg[iid], True)
		self.assertEqual(len(a.state["srs"]), len(self.reg))

	def test_esc_key_navigation(self):
		a = self.app
		a.show_review("today")
		find_btn(a.rv_box, "Bắt đầu phiên ôn").emit_click()
		a._rv_back()
		self.assertIsNone(a._sess)
		a._rv_back()
		self.assertEqual(a.stack.get_visible_child_name(), "home")


if __name__ == "__main__":
	unittest.main()
