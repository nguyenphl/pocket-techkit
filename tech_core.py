#!/usr/bin/python3
"""Logic thuần (không GTK) của engine pocket-techkit: SRS thống nhất, điểm yếu theo chủ đề,
chấm rubric tự luận, judge Lab và chọn đề Mock. Tách riêng để test được trên máy bất kỳ.
"""

import hashlib
import random
import re
import sqlite3
import time

import tech_chaos
from datetime import date, timedelta

LEITNER_DAYS = [1, 3, 7, 14, 30]
MIN_ANSWER_WORDS = 20
KINDS = ("quiz", "twist", "drill", "whynot", "interview", "lab")
KIND_LABEL = {
	"quiz": "Quiz",
	"twist": "Sự cố",
	"drill": "Dạng đề",
	"whynot": "Why-Not",
	"interview": "PV",
	"lab": "Lab",
}


def stable_id(kind, text):
	return "%s_%s" % (kind, hashlib.sha1(text.encode("utf-8")).hexdigest()[:8])


# ---------------------------------------------------------------- registry
def build_registry(spec):
	"""id -> {"id","kind","topic","item"} cho mọi mục có thể ôn lặp."""
	reg = {}

	def add(kind, item, topic, text):
		iid = item.get("id") or stable_id(kind, text)
		reg[iid] = {"id": iid, "kind": kind, "topic": topic or "Khác", "item": item}

	for q in spec.get("quizzes") or []:
		add("quiz", q, q.get("topic"), q["q"])
	for t in spec.get("twists") or []:
		add("twist", t, t.get("topic"), t["scenario"])
	for p in spec.get("topic_drills") or []:
		for q in p.get("questions") or []:
			add("drill", q, q.get("topic") or p.get("topic") or p["title"], q["q"])
	for w in spec.get("whynots") or []:
		add("whynot", w, w.get("topic") or w.get("tag"), w["q"])
	for i in spec.get("interviews") or []:
		add("interview", i, i.get("topic"), i["q"])
	for lb in spec.get("labs") or []:
		add("lab", lb, lb.get("topic"), lb["title"])
	return reg


def mcq_view(entry):
	"""Chuẩn hoá quiz/drill/twist về 1 dạng trắc nghiệm chung."""
	it = entry["item"]
	if entry["kind"] == "twist":
		return {
			"q": "Sự cố: " + it["scenario"],
			"code": None,
			"options": it["options"],
			"answer": it["answer"],
			"explain": "%s\nCách nói khi PV: %s" % (it["why"], it["interview_say"]),
		}
	return {
		"q": it["q"],
		"code": it.get("code"),
		"options": it["options"],
		"answer": it["answer"],
		"explain": it["explain"],
	}


# ---------------------------------------------------------------- SRS + topic stats
def _today(today=None):
	return today or date.today()


def srs_update(state, iid, grade, topic="Khác", today=None):
	"""grade: 'ok' | 'partial' | 'fail' (True/False cũng được)."""
	if grade is True:
		grade = "ok"
	elif grade is False:
		grade = "fail"
	t = _today(today)
	rec = state["srs"].get(iid, {"box": 0, "due": t.isoformat(), "fails": 0, "seen": 0})
	rec["seen"] = rec.get("seen", 0) + 1
	if grade == "ok":
		rec["box"] = min(rec.get("box", 0) + 1, len(LEITNER_DAYS) - 1)
		days = LEITNER_DAYS[rec["box"]]
	elif grade == "partial":
		rec["box"] = max(0, rec.get("box", 0) - 1)
		days = 1
	else:
		rec["box"] = 0
		rec["fails"] = rec.get("fails", 0) + 1
		days = 0
	rec["due"] = (t + timedelta(days=days)).isoformat()
	state["srs"][iid] = rec
	ts = state.setdefault("topic_stats", {}).setdefault(topic, {"ok": 0, "partial": 0, "total": 0})
	ts["total"] += 1
	if grade == "ok":
		ts["ok"] += 1
	elif grade == "partial":
		ts["partial"] = ts.get("partial", 0) + 1
	return rec


def due_ids(state, reg, today=None):
	t = _today(today).isoformat()
	out = [(rec.get("due", ""), iid) for iid, rec in state["srs"].items() if iid in reg and rec.get("due", "") <= t]
	out.sort()
	return [iid for _, iid in out]


def unseen_ids(state, reg):
	return [iid for iid in reg if iid not in state["srs"]]


def topic_table(state, reg):
	"""[(topic, ok, total, pct|None, n_items)] — pct None nếu chưa luyện lần nào."""
	items = {}
	for e in reg.values():
		items[e["topic"]] = items.get(e["topic"], 0) + 1
	rows = []
	for topic, n in items.items():
		ts = state.get("topic_stats", {}).get(topic)
		if ts and ts["total"]:
			score = (ts["ok"] + 0.5 * ts.get("partial", 0)) / ts["total"]
			rows.append((topic, ts["ok"], ts["total"], int(round(100 * score)), n))
		else:
			rows.append((topic, 0, 0, None, n))
	return rows


def weak_topics(state, reg, limit=6):
	"""Yếu nhất trước: đã luyện nhưng điểm thấp, rồi tới chủ đề chưa luyện."""
	rows = topic_table(state, reg)
	tried = sorted([r for r in rows if r[3] is not None], key=lambda r: (r[3], -r[2]))
	fresh = sorted([r for r in rows if r[3] is None], key=lambda r: -r[4])
	return (tried + fresh)[:limit]


def pick_session(state, reg, n=10, rng=None, today=None):
	"""Phiên ôn hôm nay: đến hạn trước, rồi bù bằng mục mới ưu tiên chủ đề yếu."""
	rng = rng or random
	due = due_ids(state, reg, today)
	chosen = due[:n]
	if len(chosen) < n:
		weak_rank = {r[0]: i for i, r in enumerate(weak_topics(state, reg, limit=999))}
		fresh = unseen_ids(state, reg)
		rng.shuffle(fresh)
		fresh.sort(key=lambda iid: weak_rank.get(reg[iid]["topic"], 999))
		# xen kẽ để không dồn toàn 1 chủ đề
		seen_topics, picked = set(), []
		for iid in fresh:
			if reg[iid]["topic"] not in seen_topics:
				seen_topics.add(reg[iid]["topic"])
				picked.append(iid)
		picked += [i for i in fresh if i not in picked]
		chosen += picked[: n - len(chosen)]
	return chosen


def pick_mock(reg, rng=None, quota=None):
	"""Đề mock: 2 PV tự luận + 1 Why-Not + 1 sự cố + 1 dạng đề + 1 lab, ưu tiên khác chủ đề."""
	rng = rng or random
	quota = quota or (("interview", 2), ("whynot", 1), ("twist", 1), ("drill", 1), ("lab", 1))
	used_topics, out = set(), []
	for kind, n in quota:
		pool = [e for e in reg.values() if e["kind"] == kind]
		rng.shuffle(pool)
		pool.sort(key=lambda e: e["topic"] in used_topics)
		for e in pool[:n]:
			out.append(e["id"])
			used_topics.add(e["topic"])
	return out


# ---------------------------------------------------------------- rubric tự luận
def _kw_hit(answer, kw):
	kw = kw.lower().strip()
	if not kw:
		return False
	pat = re.escape(kw)
	if re.match(r"\w", kw):
		pat = r"(?<!\w)" + pat
	return re.search(pat, answer) is not None


def grade_rubric(answer, rubric):
	"""Trả (hits, misses, score, too_short). Điểm ý đạt khi >=2 từ khoá riêng biệt (nếu có >=4 từ khoá)."""
	ans = answer.strip().lower()
	words = len(re.findall(r"\w+", ans))
	hits, misses = [], []
	for label, kws in rubric:
		need = 2 if len(kws) >= 4 else 1
		n = len({k.lower() for k in kws if _kw_hit(ans, k)})
		(hits if n >= need else misses).append(label)
	score = int(round(100 * len(hits) / max(1, len(rubric))))
	return hits, misses, score, words < MIN_ANSWER_WORDS


# ---------------------------------------------------------------- judge Lab
def _norm_cell(v):
	if isinstance(v, float):
		v = round(v, 4)
		if v == int(v):
			v = int(v)
	return str(v)


def _norm_rows(rows, ordered):
	out = [[_norm_cell(c) for c in r] for r in rows]
	return out if ordered else sorted(out)


def _run_sql(sql_run, text):
	conn = sqlite3.connect(":memory:")
	deadline = time.time() + 2.0
	conn.set_progress_handler(lambda: 1 if time.time() > deadline else 0, 10000)
	try:
		conn.executescript(sql_run["setup"])
		if sql_run.get("post"):
			conn.executescript(text)
			rows = conn.execute(sql_run["post"]).fetchall()
		else:
			rows = conn.execute(text.strip().rstrip(";")).fetchall()
	finally:
		conn.close()
	return rows


def judge_lab(lab, text):
	"""Trả (ok, [thông điệp]). Kiểm bằng regex must/forbid và (tuỳ chọn) chạy SQL trong sqlite3."""
	ok, msgs = True, []
	if not text.strip():
		return False, ["Chưa nhập gì."]
	checks = lab.get("checks") or {}
	for rx, msg in checks.get("must", []):
		if not re.search(rx, text, re.I | re.S):
			ok = False
			msgs.append("Thiếu: " + msg)
	for rx, msg in checks.get("forbid", []):
		if re.search(rx, text, re.I | re.S):
			ok = False
			msgs.append("Cần bỏ: " + msg)
	sql_run = lab.get("sql_run")
	if sql_run and tuple(sql_run.get("min_sqlite", (3, 8))) > sqlite3.sqlite_version_info:
		msgs.append("(sqlite %s quá cũ để chạy thử — chỉ kiểm theo mẫu code)" % sqlite3.sqlite_version)
		sql_run = None
	if sql_run:
		try:
			rows = _run_sql(sql_run, text)
			ordered = sql_run.get("ordered", False)
			if _norm_rows(rows, ordered) != _norm_rows(sql_run["expect"], ordered):
				ok = False
				msgs.append("Kết quả chạy thử chưa khớp. Bạn nhận: %s" % (_norm_rows(rows, ordered)[:4],))
		except sqlite3.Error as e:
			ok = False
			msgs.append("Lỗi SQL: %s" % e)
	if lab.get("chaos"):
		cok, cmsgs = tech_chaos.run_chaos(lab["chaos"], text)
		ok = ok and cok
		msgs += cmsgs
	if ok:
		msgs.append("Đạt: mọi kiểm tra đều qua.")
	return ok, msgs
