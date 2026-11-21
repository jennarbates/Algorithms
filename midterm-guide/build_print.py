#!/usr/bin/env python3
"""Builds the guide as a worksheet for working on paper.

Writes dist/midterm-guide-print.pdf and one PDF per study day in dist/by-day/.

Lessons keep the guide's own text, from doc.xml through build.py's parsing, and add
the step-by-step walk-throughs and extra answer notes in src/examples.json, which
test.js holds to the engines. Questions get room to write and tick boxes. Answers
sit on their own pages, so a question and its answer are never in view together.

It needs Google Chrome to make the PDF, and poppler (pdftotext, pdfseparate,
pdfunite) to number the contents and split the days.
"""
import json
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import build as B  # noqa: E402  (also rebuilds dist/index.html, unchanged)

HERE = B.HERE
HTML_OUT = HERE / "dist" / "print.html"
PDF_OUT = HERE / "dist" / "midterm-guide-print.pdf"
DAY_DIR = HERE / "dist" / "by-day"
CHROME_PATHS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "google-chrome",
    "chromium",
    "chromium-browser",
]
QUESTIONS, EXAM_PROBLEMS, GUIDE_PICTURES = 116, 12, 14
EXTRA = json.loads((HERE / "src/examples.json").read_text())

# The study plan. The hours are estimates, for reading plus doing every question.
DAYS = [
    ("Foundations", "about 4 hours", "day-1-foundations", ["math", "lesson-1", "lesson-2"]),
    ("Graphs", "about 5 hours", "day-2-graphs", ["lesson-3", "lesson-4", "lesson-5"]),
    ("Greedy", "about 4.5 hours", "day-3-greedy", ["lesson-6", "lesson-7", "lesson-8"]),
    ("Pull it together", "about 6 hours", "day-4-pull-it-together", ["lesson-9", "lesson-10", "cheat", "exam"]),
]
# Pill text doubles as the marker that finds each part's page, so it is unique.
PILL = {"math": "Toolkit", "cheat": "Cheat sheet", "exam": "Exam time", "exam-solutions": "Exam solutions"}
BANDS = {"check": ("Warm-up", "warm"), "reps": ("Drills", "drill"), "practice": ("Challenge", "challenge")}


def page_ref(key):
    return f"@@{key}@@"


def text(s):
    return B.mathify(html.escape(s, quote=False))


# ------------------------------------------------- turn build.py's output to paper
# The source wording suits paper, apart from where the answers now sit.
B.REWORDS = {
    "with answers right underneath. Cover the answers, try them, then look.": "with answers on their own page after the lesson. Try them first, then turn to the answers.",
}
answers = {}  # lesson number -> [(kind, tag, answer html)]
why_used = set()


def why_note(qid):
    if qid not in EXTRA["why"]:
        return ""
    why_used.add(qid)
    return f'<div class="pa__why"><strong>Why:</strong> {text(EXTRA["why"][qid])}</div>'


LONG = re.compile(r"\b(prove|design|write the|justify|argue|show that|explain)\b", re.I)
WORK = re.compile(r"\b(run|sketch|draw|trace|layers|bfs|dfs|kruskal|prim|dijkstra|union)\b", re.I)
# Ruled lines for each kind of question, or a blank box in points for working by hand.
ROOM = {
    "check": {"long": 3, "work": 3, "plain": 3},
    "reps": {"long": 5, "work": 90, "plain": 3},
    "practice": {"long": 8, "work": 170, "plain": 4},
    "exam": {"long": 11, "work": 190, "plain": 6},
}


def room(kind, body):
    plain = re.sub(r"<[^>]+>", " ", body)
    style = "long" if LONG.search(plain) else "work" if WORK.search(plain) else "plain"
    size = ROOM[kind][style]
    if size > 20:
        return f'<div class="scratch" style="height:{size}pt"><span>Work it out here</span></div>'
    return '<div class="ruled">' + "<div></div>" * size + "</div>"


def tick(label):
    return f'<span><span class="tick"></span>{label}</span>'


def question(tag, body, kind):
    marks = ("Full", "Partial", "Missed") if kind == "exam" else ("Got it", "Redo")
    top = f'<div class="pq__top"><span class="pq__tag">{tag}</span><span class="pq__marks">{"".join(tick(m) for m in marks)}</span></div>'
    return f'<article class="pq">{top}<div class="pq__body">{body}</div>{room(kind, body)}</article>'


def paper_card(q, lesson, kind):
    assert q.answer, f"{q.qid} has no answer"
    tag = q.qid if kind != "check" else f"Check {q.qid.split('-C')[-1]}"
    answers.setdefault(lesson, []).append((kind, tag, q.answer + why_note(q.qid)))
    return question(tag, q.body, kind)


def paper_picture(spec, caption=None):
    conf = html.escape(json.dumps(spec), quote=True)
    cap = f"<figcaption>{html.escape(caption, quote=False)}</figcaption>" if caption else ""
    return f'<figure class="pic" data-conf="{conf}"><div class="pic__draw"></div>{cap}</figure>'


def plain_block(b):
    out = guide_block(b)
    if b.tag == "paragraph" and B.text_of(b).startswith("Big idea."):
        return f'<div class="bigidea">{out}</div>'
    return out


guide_block = B.block_html
B.block_html = plain_block
B.card = paper_card
B.widget_html = paper_picture
B.after_widgets = lambda b: ""  # Simulators the source document never had a picture for.


# ------------------------------------------------------------------- walk-throughs
def table(t):
    head = "".join(f"<th>{text(c)}</th>" for c in t["head"])
    cell = lambda c: "∞" if c == "inf" else text(c)
    body = "".join("<tr>" + "".join(f"<td>{cell(c)}</td>" for c in row) + "</tr>" for row in t["rows"])
    return f'<div class="tablewrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def drawn_picture(p):
    data = html.escape(json.dumps(p), quote=True)
    return f'<figure class="pic" data-drawn="{data}"><div class="pic__draw"></div><figcaption>{text(p["caption"])}</figcaption></figure>'


def steps(items):
    rows = ""
    for n, s in enumerate(items, 1):
        why = f'<div class="step__why">{text(s["why"])}</div>' if s.get("why") else ""
        rows += f'<li class="exstep"><span class="exstep__n">{n}</span><div><div>{text(s["do"])}</div>{why}</div></li>'
    return f'<ol class="exsteps">{rows}</ol>'


def walkthrough(ex):
    out = f'<div class="ex__top"><span class="ex__tag">Let\'s do one together</span><h4>{text(ex["title"])}</h4></div>'
    out += f'<p class="ex__setup"><strong>The problem.</strong> {text(ex["setup"])}</p>'
    # Each example lists its parts in the order they read best.
    render = {"pic": drawn_picture, "table": table, "steps": steps}
    for key, value in ex.items():
        if key in render:
            out += render[key](value)
    out += f'<div class="ex__notice"><strong>Remember:</strong> {text(ex["notice"])}</div>'
    return f'<section class="ex">{out}</section>'


placed = set()


def walkthroughs_after(vid, title):
    out = ""
    for i, ex in enumerate(EXTRA["examples"]):
        if ex["view"] == vid and ex["after"] == title:
            out += walkthrough(ex)
            placed.add(i)
    return out


# ------------------------------------------------------------------------ parts
def heading(pill, title, cls="", part_id=None):
    anchor = f' id="{part_id}"' if part_id else ""
    return f'<header{anchor}><span class="pill {cls}">{pill}</span><h1>{title}</h1></header>'


def banded(html_text, title):
    """Replace a question section's plain heading with its coloured band."""
    kind = "check" if title.startswith("Check") else "reps" if title.startswith("Reps") else "practice"
    big, cls = BANDS[kind]
    band = f'<h2 class="band band--{cls}"><span class="band__big">{big}</span><span class="band__small">{text(title)}</span></h2>'
    return re.sub(r"<h3[^>]*>.*?</h3>", lambda _: band, html_text, count=1, flags=re.S)


def answers_part(lesson):
    labels = (("check", "Warm-up"), ("reps", "Drills"), ("practice", "Challenge"))
    rows = answers[lesson]
    out = heading(f"Lesson {lesson} answers", "Answer key", "pill--key")
    out += '<p class="keynote">Tick Got it or Redo on each question as you check it.</p>'
    for kind, label in labels:
        chosen = [r for r in rows if r[0] == kind]
        if chosen:
            out += f"<h2>{label}</h2>" + "".join(
                f'<div class="pa"><div class="pa__tag">{tag}</div><div>{a}</div></div>' for _, tag, a in chosen
            )
    out += f'<div class="score">Score <span class="score__blank"></span> out of {len(rows)}</div>'
    return f'<section class="part part--key">{out}</section>'


def lesson_part(view):
    vid = B.view_id(view["title"])
    m = re.match(r"Lesson (\d+): (.*)", view["title"])
    lesson = int(m.group(1)) if m else None
    title = html.escape(m.group(2), quote=False) if m else html.escape(re.sub(r" \([^()]*\)$", "", view["title"]), quote=False)
    body = ""
    first_questions = True
    for sub in view["subs"]:
        _, t, h = B.render_sub(sub, lesson, vid)
        if t and (t.startswith("Check yourself") or t.startswith("Reps") or t == "Practice"):
            h = banded(h, t)
            # The questions start on a fresh page, away from the reading.
            if first_questions:
                h = h.replace('class="sub sub--q"', 'class="sub sub--q sub--start"', 1)
                first_questions = False
        body += h + walkthroughs_after(vid, t)
    pill = f"Lesson {lesson}" if lesson else PILL[vid]
    todo = ""
    if lesson:
        done = answers[lesson]
        count = lambda k: sum(1 for r in done if r[0] == k)
        n_ex = sum(1 for ex in EXTRA["examples"] if ex["view"] == vid)
        items = [f"Read the lesson and its {n_ex} walk-throughs"]
        items += [f"{BANDS[k][0]}: {count(k)} questions" for k in BANDS if count(k)]
        items.append(f"Check your answers on page {page_ref(vid + '-answers')}")
        rows = "".join(f'<li><span class="tick"></span><span class="list__t">{x}</span></li>' for x in items)
        todo = f'<div class="todo"><div class="card__t">To do</div><ul class="list">{rows}</ul></div>'
    out = f'<section class="part">{heading(pill, title, "", vid)}{todo}{body}</section>'
    return out + answers_part(lesson) if lesson else out


def exam_parts(view):
    sols = {}
    for b in view["subs"][1]["blocks"]:
        qid = re.match(r"(E\d+)\.", B.text_of(b)).group(1)
        sols[qid] = B.strip_lead(B.inline(b), qid + ".")
    lead, cards = "", []
    for b in view["subs"][0]["blocks"]:
        m = re.match(r"(E\d+)\.\s", B.text_of(b)) if b.tag == "paragraph" else None
        if m:
            cards.append([m.group(1), f"<p>{B.strip_lead(B.inline(b), m.group(1) + '.')}</p>"])
        elif cards and b.tag == "codeBlock":
            cards[-1][1] += guide_block(b)
        else:
            lead += guide_block(b)
    assert [c[0] for c in cards] == list(sols), "exam problems and solutions do not line up"
    timer = '<div class="timer"><span>Start<i></i></span><span>Stop<i></i></span></div>'
    problems = "".join(question(q, body, "exam") for q, body in cards)
    solved = "".join(f'<div class="pa"><div class="pa__tag">{q}</div><div>{s}{why_note(q)}</div></div>' for q, s in sols.items())
    return (
        f'<section class="part">{heading(PILL["exam"], "Practice exam", "pill--exam", "exam")}{timer}{lead}{problems}</section>'
        f'<section class="part part--key">{heading(PILL["exam-solutions"], "Solutions", "pill--key")}{solved}'
        f'<div class="score">Score <span class="score__blank"></span> out of 12</div></section>'
    )


views = {B.view_id(v["title"]): v for v in B.views}


def short_title(vid):
    return html.escape(re.sub(r" \([^()]*\)$", "", views[vid]["title"]), quote=False)


def checklist(keys):
    rows = ""
    for k in keys:
        where = f"p. {page_ref(k)}"
        if k.startswith("lesson"):
            where += f", answers p. {page_ref(k + '-answers')}"
        elif k == "exam":
            where += f", solutions p. {page_ref('exam-solutions')}"
        rows += f'<li><span class="tick"></span><span class="list__t">{short_title(k)}</span><span class="list__p">{where}</span></li>'
    return f'<ul class="list">{rows}</ul>'


def cover():
    cards = "".join(
        f'<div class="card"><div class="card__t">Day {i}: {name}<span class="card__hours">{hours}</span></div>{checklist(keys)}</div>'
        for i, (name, hours, _, keys) in enumerate(DAYS, 1)
    )
    legend = (
        '<div class="legend"><span><span class="tick"></span><strong>Got it</strong>: you got it right and could explain why</span>'
        '<span><span class="tick"></span><strong>Redo</strong>: try it again tomorrow</span></div>'
    )
    return (
        '<section class="cover"><h1>My Midterm Workbook</h1>'
        '<p class="cover__sub">CS 311, Lectures 1 to 10. One step at a time.</p>'
        f'<div class="cover__name">Name<i></i></div>{cards}{legend}</section>'
    )


def day_page(i):
    name, hours, _, keys = DAYS[i - 1]
    return (
        f'<section class="part day"><span class="pill pill--day">Day {i}</span><h1>{name}</h1>'
        f'<p>{hours.capitalize()}. Take a break between lessons.</p>'
        f'<div class="card"><div class="card__t">Today\'s list</div>{checklist(keys)}</div></section>'
    )


how = "".join(B.render_sub(sub, None, "how")[2] for sub in views["how"]["subs"])
parts = ""
for i, (_, _, _, keys) in enumerate(DAYS, 1):
    parts += day_page(i)
    for k in keys:
        parts += exam_parts(views[k]) if k == "exam" else lesson_part(views[k])
missing = [EXTRA["examples"][i]["title"] for i in range(len(EXTRA["examples"])) if i not in placed]
assert not missing, f"walk-throughs with no place in the guide: {missing}"
assert why_used == set(EXTRA["why"]), f"why notes with no question: {set(EXTRA['why']) - why_used}"


def document(pages):
    css = (HERE / "src/style.css").read_text() + (HERE / "src/print.css").read_text()
    js = "\n".join((HERE / f"src/{n}.js").read_text() for n in ["core", "widgets", "print"])
    body = (
        f'{cover()}<section class="part"><h1>How to use this workbook</h1>{how}'
        "<p><strong>Walk-throughs.</strong> Each box that says <em>Let's do one together</em> solves a new problem one step at a time, "
        "and says why each step works. Cover the steps with a sheet of paper and try to guess the next one before you read it.</p></section>"
        f"{parts}"
    )
    body = re.sub(r"@@([\w-]+)@@", lambda m: str(pages.get(m.group(1), "00")), body)
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light"><head><meta charset="utf-8">
<title>CS 311 Midterm 1 Workbook</title>
<style>{css}</style></head>
<body>
{body}
<script>{js}</script>
</body></html>
"""


# -------------------------------------------------------------------------- pdf
def find_chrome():
    for c in CHROME_PATHS:
        if os.path.exists(c) or shutil.which(c):
            return c
    sys.exit("build_print.py needs Google Chrome or Chromium to make the PDF.")


def make_pdf(chrome, page_html):
    HTML_OUT.write_text(page_html)
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={profile}",
             f"--print-to-pdf={PDF_OUT}", HTML_OUT.resolve().as_uri()],
            check=True, capture_output=True, timeout=240,
        )


def pdf_text():
    if not shutil.which("pdftotext"):
        sys.exit("build_print.py needs poppler (brew install poppler) to number the contents.")
    out = subprocess.run(["pdftotext", str(PDF_OUT), "-"], check=True, capture_output=True, text=True).stdout
    return out.split("\f")[:-1]


def locate(sheets):
    """Find each part's pill, in order, as a whole line. The cover is page 1."""
    wanted = []
    for i, (_, _, _, keys) in enumerate(DAYS, 1):
        wanted.append((f"day-{i}", f"day {i}"))
        for k in keys:
            if k.startswith("lesson"):
                n = k.split("-")[1]
                wanted += [(k, f"lesson {n}"), (f"{k}-answers", f"lesson {n} answers")]
            elif k == "exam":
                wanted += [("exam", PILL["exam"].lower()), ("exam-solutions", PILL["exam-solutions"].lower())]
            else:
                wanted.append((k, PILL[k].lower()))
    pages, at = {}, 1
    for key, line in wanted:
        for i in range(at, len(sheets)):
            if line in (ln.strip().lower() for ln in sheets[i].splitlines()):
                pages[key], at = i + 1, i
                break
        else:
            sys.exit(f"could not find {key!r} in the PDF")
    return pages


def split_days(pages, total):
    """One PDF per day. Day 1 keeps the cover, so it opens with the whole plan."""
    shutil.rmtree(DAY_DIR, ignore_errors=True)
    DAY_DIR.mkdir(parents=True)
    starts = [1] + [pages[f"day-{i}"] for i in range(2, len(DAYS) + 1)] + [total + 1]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdfseparate", str(PDF_OUT), f"{tmp}/%04d.pdf"], check=True)
        for i, (_, _, stem, _) in enumerate(DAYS):
            files = [f"{tmp}/{n:04d}.pdf" for n in range(starts[i], starts[i + 1])]
            subprocess.run(["pdfunite", *files, str(DAY_DIR / f"{stem}.pdf")], check=True)
            print(f"  {stem}.pdf: {len(files)} pages")


def check(page_html, sheets):
    n_q = page_html.count('<article class="pq">')
    n_a = page_html.count('<div class="pa">')
    n_pic = page_html.count('<figure class="pic"')
    n_ex = page_html.count('<section class="ex">')
    want_pics = GUIDE_PICTURES + sum(1 for ex in EXTRA["examples"] if "pic" in ex)
    assert n_q == QUESTIONS + EXAM_PROBLEMS, f"{n_q} questions"
    assert n_a == QUESTIONS + EXAM_PROBLEMS, f"{n_a} answers"
    assert n_pic == want_pics, f"{n_pic} pictures, wanted {want_pics}"
    assert n_ex == len(EXTRA["examples"]), f"{n_ex} walk-throughs"
    all_text = "\f".join(sheets)
    assert "PICTURE FAILED" not in all_text, "a picture did not draw"
    assert "@@" not in all_text, "a page reference was left unfilled"
    assert "<button" not in page_html.split("<script>")[0], "web controls reached the page"


chrome = find_chrome()
make_pdf(chrome, document({}))
pages = locate(pdf_text())
final = document(pages)
make_pdf(chrome, final)
sheets = pdf_text()
assert locate(sheets) == pages, "numbering the contents moved the pages"
check(final, sheets)
print(f"{len(sheets)} pages, {PDF_OUT.stat().st_size // 1024} KB: {PDF_OUT}")
split_days(pages, len(sheets))
