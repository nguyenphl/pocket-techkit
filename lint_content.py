#!/usr/bin/python3
"""Kiểm tra chất lượng + schema của 1 file dữ liệu SPEC.  Dùng:  python3 -I lint_content.py <file_data.py> [--strict]

Lỗi (ERR) làm lệnh thoát mã 1. Cảnh báo (WARN) chỉ in ra; --strict coi WARN là lỗi.
Chỉ đọc — không ghi file nào.
"""
import importlib.util
import os
import re
import statistics
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tech_core as core  # noqa: E402

GENERIC_KW = {"the", "and", "next", "new", "old", "read", "write", "data", "sort", "ít", "đọc", "chọn", "chặn", "giữ", "trả", "mới", "cũ", "lock", "cpu", "ram"}
VN_DIACRITIC = re.compile(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]")
MAX_LONGEST_RATIO = 0.40   # đáp án đúng là option dài nhất không quá 40% (ngẫu nhiên = 25%)
LEVELS = {"basic", "mid", "adv"}

errs, warns = [], []


def err(m):
	errs.append(m)


def warn(m):
	warns.append(m)


def load(path):
	spec = importlib.util.spec_from_file_location("data_under_lint", path)
	mod = importlib.util.module_from_spec(spec)
	sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
	spec.loader.exec_module(mod)
	return mod.SPEC


def check_mcq(where, q, pool_stats):
	opts = q.get("options") or []
	if len(opts) != 4:
		err("%s: cần đúng 4 options (có %d)" % (where, len(opts)))
		return
	if not isinstance(q.get("answer"), int) or not 0 <= q["answer"] < 4:
		err("%s: answer không hợp lệ" % where)
		return
	if len({o.strip().lower() for o in opts}) != 4:
		err("%s: options trùng nhau" % where)
	lens = [len(o) for o in opts]
	right = lens[q["answer"]]
	others = [l for i, l in enumerate(lens) if i != q["answer"]]
	pool_stats.append(right == max(lens) and right > max(others))
	if right > 1.5 * statistics.median(others) and right > 60:
		warn("%s: đáp án đúng dài gấp >1.5 lần các option sai (lộ đáp án)" % where)


def check_pool_bias(name, flags):
	if len(flags) >= 8:
		ratio = sum(flags) / len(flags)
		msg = "%s: đáp án đúng là option dài nhất %.0f%% (%d/%d), ngưỡng %.0f%%" % (name, 100 * ratio, sum(flags), len(flags), 100 * MAX_LONGEST_RATIO)
		(err if ratio > MAX_LONGEST_RATIO else print)(msg if ratio > MAX_LONGEST_RATIO else "  ok  " + msg)


def lint(spec):
	topics = spec.get("topics")
	if not topics or not isinstance(topics, list):
		err("SPEC thiếu 'topics' (list 6–12 tên chủ đề)")
		topics = []
	for k in ("app_id", "title", "tagline", "lessons", "shorts", "twists", "deeps", "quizzes", "interviews", "facts", "whynots", "topic_drills", "labs"):
		if k not in spec:
			err("SPEC thiếu khoá '%s'" % k)
	seen_ids = {}

	def uid(where, iid):
		if not iid:
			err("%s: thiếu id" % where)
			return
		if iid in seen_ids:
			err("%s: id trùng với %s (%s)" % (where, seen_ids[iid], iid))
		seen_ids[iid] = where

	def topic(where, t):
		if not t:
			err("%s: thiếu 'topic'" % where)
		elif topics and t not in topics:
			err("%s: topic '%s' không nằm trong SPEC['topics']" % (where, t))

	for i, l in enumerate(spec.get("lessons", [])):
		uid("lessons[%d]" % i, l.get("id"))
		if l.get("level") not in LEVELS:
			err("lessons[%d]: level sai" % i)
	for i, s in enumerate(spec.get("shorts", [])):
		uid("shorts[%d]" % i, s.get("id"))

	flags = []
	for i, q in enumerate(spec.get("quizzes", [])):
		w = "quizzes[%d]" % i
		uid(w, q.get("id")); topic(w, q.get("topic")); check_mcq(w, q, flags)
		if not q.get("explain"):
			err("%s: thiếu explain" % w)
	check_pool_bias("quizzes", flags)

	flags = []
	for i, q in enumerate(spec.get("twists", [])):
		w = "twists[%d]" % i
		uid(w, q.get("id")); topic(w, q.get("topic")); check_mcq(w, q, flags)
		for k in ("scenario", "why", "interview_say"):
			if not q.get(k):
				err("%s: thiếu %s" % (w, k))
	check_pool_bias("twists", flags)

	flags = []
	for pi, p in enumerate(spec.get("topic_drills", [])):
		topic("drill_pack[%s]" % p.get("title", pi), p.get("topic"))
		for i, q in enumerate(p.get("questions", [])):
			w = "drill[%s][%d]" % (p.get("title", pi), i)
			uid(w, q.get("id")); check_mcq(w, q, flags)
			if not q.get("explain"):
				err("%s: thiếu explain" % w)
	check_pool_bias("topic_drills (gộp)", flags)

	for i, d in enumerate(spec.get("deeps", [])):
		w = "deeps[%d]" % i
		uid(w, d.get("id")); topic(w, d.get("topic"))
		if d.get("level") not in LEVELS:
			err("%s: level sai" % w)
		secs = d.get("sections") or []
		total = sum(len(h) + len(b) for h, b in secs)
		if len(secs) < 5:
			err("%s: cần >=5 sections (có %d)" % (w, len(secs)))
		if total < 2200:
			err("%s: nội dung sections quá ngắn (%d ký tự, cần >=2200)" % (w, total))
		for k in ("diagram", "code", "qa_q", "qa_a"):
			if not d.get(k):
				err("%s: thiếu %s" % (w, k))

	for i, w_ in enumerate(spec.get("whynots", [])):
		w = "whynots[%d]" % i
		uid(w, w_.get("id")); topic(w, w_.get("topic"))
		for k in ("q", "physics", "senior", "exception"):
			if not w_.get(k):
				err("%s: thiếu %s" % (w, k))

	for i, iv in enumerate(spec.get("interviews", [])):
		w = "interviews[%d]" % i
		uid(w, iv.get("id")); topic(w, iv.get("topic"))
		rub = iv.get("rubric") or []
		if not 3 <= len(rub) <= 6:
			err("%s: rubric cần 3–6 ý (có %d)" % (w, len(rub)))
		if len(iv.get("model_answer", "")) < 250:
			err("%s: model_answer quá ngắn (<250 ký tự)" % w)
		for label, kws in rub:
			if len(kws) < 4:
				err("%s / '%s': cần >=4 từ khoá" % (w, label))
			for k in kws:
				kl = k.lower().strip()
				bad = kl in GENERIC_KW or (VN_DIACRITIC.search(kl) and " " not in kl and len(kl) < 6) or (not VN_DIACRITIC.search(kl) and len(kl) < 3)
				if bad:
					err("%s / '%s': từ khoá '%s' quá chung chung" % (w, label, k))

	for i, lb in enumerate(spec.get("labs", [])):
		w = "labs[%d]" % i
		uid(w, lb.get("id")); topic(w, lb.get("topic"))
		if lb.get("level") not in LEVELS:
			err("%s: level sai" % w)
		for k in ("title", "task", "starter", "solution", "explain", "hints"):
			if not lb.get(k):
				err("%s: thiếu %s" % (w, k))
		if not lb.get("checks") and not lb.get("sql_run") and not lb.get("chaos"):
			err("%s: cần 'checks', 'sql_run' hoặc 'chaos'" % w)
		if lb.get("chaos"):
			ch = lb["chaos"]
			for k in ("entry", "messages"):
				if not ch.get(k):
					err("%s: chaos thiếu '%s'" % (w, k))
			if not (ch.get("expect") or ch.get("events_for") or ch.get("no_orphans") or ch.get("expect_published")):
				err("%s: chaos cần ít nhất 1 điều kiện kiểm (expect/events_for/no_orphans/expect_published)" % w)
		for kind in ("must", "forbid"):
			for item in (lb.get("checks") or {}).get(kind, []):
				try:
					re.compile(item[0])
				except re.error as e:
					err("%s: regex lỗi %r: %s" % (w, item[0], e))
		if lb.get("solution"):
			ok, msgs = core.judge_lab(lb, lb["solution"])
			if not ok:
				err("%s: chính 'solution' không qua judge: %s" % (w, msgs))
		if lb.get("starter"):
			ok, _ = core.judge_lab(lb, lb["starter"])
			if ok:
				err("%s: 'starter' đã qua judge — đề không có thử thách" % w)

	reg = core.build_registry(spec)
	by_topic = {}
	for e in reg.values():
		by_topic[e["topic"]] = by_topic.get(e["topic"], 0) + 1
	for t in topics:
		if by_topic.get(t, 0) < 4:
			warn("topic '%s' chỉ có %d mục ôn lặp (<4)" % (t, by_topic.get(t, 0)))
	return reg


def main():
	if len(sys.argv) < 2:
		print(__doc__)
		return 2
	strict = "--strict" in sys.argv
	spec = load(sys.argv[1])
	reg = lint(spec)
	kinds = {}
	for e in reg.values():
		kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
	print("Mục ôn lặp theo loại:", kinds, "| deeps:", len(spec.get("deeps", [])), "| lessons:", len(spec.get("lessons", [])))
	for w in warns:
		print("WARN", w)
	for e in errs:
		print("ERR ", e)
	print("=> %d lỗi, %d cảnh báo" % (len(errs), len(warns)))
	return 1 if errs or (strict and warns) else 0


if __name__ == "__main__":
	sys.exit(main())
