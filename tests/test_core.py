import os
import random
import sys
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import tech_core as c  # noqa: E402

SPEC = {
	"quizzes": [{"id": "q1", "q": "a", "options": ["1", "2", "3", "4"], "answer": 0, "explain": "x", "topic": "T1"}],
	"twists": [{"id": "tw1", "scenario": "s", "options": ["1", "2", "3", "4"], "answer": 0, "why": "w", "interview_say": "i", "topic": "T2"}],
	"topic_drills": [{"title": "Pack A", "questions": [{"id": "d1", "q": "dq", "options": ["1", "2", "3", "4"], "answer": 0, "explain": "e"}]}],
	"whynots": [{"q": "why", "tag": "Tg", "physics": "p", "senior": "s", "exception": "e"}],
	"interviews": [{"id": "iv1", "q": "pv", "topic": "T1", "rubric": [["MVCC", ["xmin", "xmax", "phiên bản dòng", "dead tuple"]], ["Vacuum", ["vacuum"]]], "model_answer": "m"}],
	"labs": [{"id": "lb1", "topic": "T2", "title": "lab", "checks": {"must": [["where\\s+stock\\s*>=", "điều kiện stock"]], "forbid": [["select\\s+\\*", "SELECT *"]]}}],
}


class Core(unittest.TestCase):
	def test_registry(self):
		reg = c.build_registry(SPEC)
		self.assertEqual({"q1", "tw1", "d1", "iv1", "lb1"} | {k for k in reg if k.startswith("whynot_")}, set(reg))
		self.assertEqual(reg["d1"]["topic"], "Pack A")
		wn = [e for e in reg.values() if e["kind"] == "whynot"][0]
		self.assertEqual(wn["topic"], "Tg")
		self.assertEqual(c.build_registry(SPEC).keys(), reg.keys())  # id ổn định

	def test_srs_ladder(self):
		st = {"srs": {}}
		t0 = date(2026, 1, 1)
		c.srs_update(st, "q1", "ok", "T1", t0)
		self.assertEqual(st["srs"]["q1"]["due"], (t0 + timedelta(days=3)).isoformat())
		c.srs_update(st, "q1", "ok", "T1", t0)
		self.assertEqual(st["srs"]["q1"]["box"], 2)
		c.srs_update(st, "q1", "partial", "T1", t0)
		self.assertEqual(st["srs"]["q1"]["box"], 1)
		self.assertEqual(st["srs"]["q1"]["due"], (t0 + timedelta(days=1)).isoformat())
		c.srs_update(st, "q1", False, "T1", t0)
		self.assertEqual((st["srs"]["q1"]["box"], st["srs"]["q1"]["fails"], st["srs"]["q1"]["due"]), (0, 1, t0.isoformat()))
		self.assertEqual(st["topic_stats"]["T1"]["total"], 4)

	def test_due_and_session(self):
		reg = c.build_registry(SPEC)
		st = {"srs": {}}
		t0 = date(2026, 1, 1)
		c.srs_update(st, "q1", "fail", "T1", t0)
		self.assertEqual(c.due_ids(st, reg, t0), ["q1"])
		self.assertEqual(c.due_ids(st, reg, t0 - timedelta(days=1)), [])
		sess = c.pick_session(st, reg, n=4, rng=random.Random(1), today=t0)
		self.assertEqual(sess[0], "q1")
		self.assertEqual(len(sess), 4)
		self.assertEqual(len(set(sess)), 4)

	def test_weak_topics(self):
		reg = c.build_registry(SPEC)
		st = {"srs": {}}
		for _ in range(3):
			c.srs_update(st, "q1", "ok", "T1")
		c.srs_update(st, "tw1", "fail", "T2")
		w = c.weak_topics(st, reg)
		self.assertEqual(w[0][0], "T2")
		self.assertEqual(w[0][3], 0)
		self.assertIn(None, [r[3] for r in w])  # còn chủ đề chưa luyện

	def test_mock(self):
		reg = c.build_registry(SPEC)
		m = c.pick_mock(reg, random.Random(0))
		kinds = [reg[i]["kind"] for i in m]
		self.assertEqual(sorted(kinds), sorted(["interview", "whynot", "twist", "drill", "lab"]))

	def test_rubric(self):
		rub = SPEC["interviews"][0]["rubric"]
		long_ok = "MVCC giữ phiên bản dòng với xmin và xmax, bản cũ thành dead tuple nên cần vacuum dọn dẹp định kỳ để tránh bloat."
		h, m, s, short = c.grade_rubric(long_ok, rub)
		self.assertEqual((len(h), len(m), s), (2, 0, 100))
		h, m, s, short = c.grade_rubric("xmin", rub)  # chỉ 1 từ khoá, điểm 'MVCC' cần >=2
		self.assertEqual(h, [])
		self.assertTrue(short)
		h, m, s, _ = c.grade_rubric("không biết gì mới chọn chặn", rub)
		self.assertEqual(s, 0)

	def test_lab_regex(self):
		lab = SPEC["labs"][0]
		ok, _ = c.judge_lab(lab, "UPDATE t SET stock=stock-1 WHERE stock >= 1")
		self.assertTrue(ok)
		ok, msgs = c.judge_lab(lab, "SELECT * FROM t")
		self.assertFalse(ok)
		self.assertEqual(len(msgs), 2)
		self.assertFalse(c.judge_lab(lab, "  ")[0])

	def test_lab_sql(self):
		lab = {"sql_run": {"setup": "create table u(id int); insert into u values (1),(2),(3); create table b(uid int); insert into b values (1),(NULL);",
			"expect": [[2], [3]]}}
		ok, _ = c.judge_lab(lab, "SELECT id FROM u WHERE NOT EXISTS (SELECT 1 FROM b WHERE b.uid = u.id) AND id > 1;")
		self.assertTrue(ok)
		ok, msgs = c.judge_lab(lab, "SELECT id FROM u WHERE id NOT IN (SELECT uid FROM b)")  # bẫy NULL -> 0 dòng
		self.assertFalse(ok)
		ok, msgs = c.judge_lab(lab, "SELEC broken")
		self.assertFalse(ok)
		self.assertIn("Lỗi SQL", msgs[0])
		lab2 = {"sql_run": {"setup": "create table s(q int); insert into s values (5);", "post": "select q from s", "expect": [[4]]}}
		self.assertTrue(c.judge_lab(lab2, "UPDATE s SET q = q - 1 WHERE q >= 1;")[0])
		loop = {"sql_run": {"setup": "", "expect": [[1]]}}
		ok, msgs = c.judge_lab(loop, "WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM r) SELECT count(*) FROM r")
		self.assertFalse(ok)


if __name__ == "__main__":
	unittest.main()
