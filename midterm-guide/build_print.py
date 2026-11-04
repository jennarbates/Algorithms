#!/usr/bin/env python3
"""Builds the guide as a PDF for working on paper: dist/midterm-guide-print.pdf.

Every lesson starts on a new page and its answers start on another, so a question
and its answer are never in view together. The text comes from doc.xml through
build.py's own parsing, and the pictures from the simulators' own drawing code.

It needs Google Chrome to make the PDF and pdftotext (poppler) to read back which
page each part landed on for the contents table.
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
CHROME_PATHS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "google-chrome",
    "chromium",
    "chromium-browser",
]
QUESTIONS, EXAM_PROBLEMS, PICTURES = 116, 12, 14

# The study plan's four days, printed as the contents page.
DAYS = [
    ("Day 1: Foundations", "about 3 hours", ["math", "lesson-1", "lesson-2"]),
    ("Day 2: Graphs", "about 3.75 hours", ["lesson-3", "lesson-4", "lesson-5"]),
    ("Day 3: Greedy", "about 3.75 hours", ["lesson-6", "lesson-7", "lesson-8"]),
    ("Day 4: Pull it together", "about 5 hours", ["lesson-9", "lesson-10", "cheat", "exam"]),
]
EYEBROW = {"math": "Math toolkit", "cheat": "Proof cheat sheet", "exam": "Practice exam"}

# ------------------------------------------------- turn build.py's output to paper
# The source wording suits paper, apart from where the answers now sit.
B.REWORDS = {
    "with answers right underneath. Cover the answers, try them, then look.": "with answers at the end of the lesson. Try them first, then turn to the answers.",
}
answers = {}  # lesson number -> [(kind, tag, answer html)]


def paper_card(q, lesson, kind):
    assert q.answer, f"{q.qid} has no answer"
    tag = q.qid if kind != "check" else f"Check {q.qid.split('-C')[-1]}"
    answers.setdefault(lesson, []).append((kind, tag, q.answer))
    return f'<article class="pq"><div class="pq__tag">{tag}</div><div class="pq__body">{q.body}</div></article>'


def paper_picture(spec, caption=None):
    conf = html.escape(json.dumps(spec), quote=True)
    cap = f'<figcaption>{html.escape(caption, quote=False)}</figcaption>' if caption else ""
    return f'<figure class="pic" data-conf="{conf}"><div class="pic__draw"></div>{cap}</figure>'


B.card = paper_card
B.widget_html = paper_picture
B.after_widgets = lambda b: ""  # Simulators the source document never had a picture for.


# ------------------------------------------------------------------------ parts
def heading(eyebrow, title, part_id=None):
    anchor = f' id="{part_id}"' if part_id else ""
    return f'<header{anchor}><div class="part__eyebrow">{eyebrow}</div><h1>{title}</h1></header>'


def answers_part(lesson):
    labels = (("check", "Check yourself"), ("reps", "Reps"), ("practice", "Practice"))
    out = heading(f"Lesson {lesson} answers", "Answers")
    for kind, label in labels:
        rows = [r for r in answers[lesson] if r[0] == kind]
        if rows:
            out += f"<h2>{label}</h2>" + "".join(
                f'<div class="pa"><div class="pa__tag">{tag}</div><div>{a}</div></div>' for _, tag, a in rows
            )
    return f'<section class="part">{out}</section>'


def lesson_part(view):
    vid = B.view_id(view["title"])
    m = re.match(r"Lesson (\d+): (.*)", view["title"])
    lesson = int(m.group(1)) if m else None
    title = m.group(2) if m else re.sub(r" \([^()]*\)$", "", view["title"])
    body = "".join(B.render_sub(sub, lesson, vid)[2] for sub in view["subs"])
    out = f'<section class="part">{heading(f"Lesson {lesson}" if lesson else EYEBROW[vid], title, vid)}{body}</section>'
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
            cards[-1][1] += B.block_html(b)
        else:
            lead += B.block_html(b)
    assert [c[0] for c in cards] == list(sols), "exam problems and solutions do not line up"
    problems = "".join(f'<article class="pq"><div class="pq__tag">{q}</div><div class="pq__body">{b}</div></article>' for q, b in cards)
    solved = "".join(f'<div class="pa"><div class="pa__tag">{q}</div><div>{s}</div></div>' for q, s in sols.items())
    return (
        f'<section class="part">{heading("Practice exam", "12 problems, about 2 hours", "exam")}{lead}{problems}</section>'
        f'<section class="part">{heading("Practice exam solutions", "Solutions")}{solved}</section>'
    )


views = {B.view_id(v["title"]): v for v in B.views}
how = "".join(B.render_sub(sub, None, "how")[2] for sub in views["how"]["subs"])
parts = "".join(lesson_part(views[k]) for k in ["math"] + [f"lesson-{n}" for n in range(1, 11)] + ["cheat"])
parts += exam_parts(views["exam"])


def short_title(vid):
    title = views[vid]["title"]
    return html.escape(re.sub(r" \([^()]*\)$", "", title), quote=False)


def contents(pages):
    page = lambda key: pages.get(key, "")
    rows = '<thead><tr><th>Part</th><th class="num">Page</th><th class="num">Answers</th></tr></thead><tbody>'
    for day, hours, keys in DAYS:
        rows += f'<tr class="toc__day"><td colspan="3">{day} <span class="toc__hours">({hours})</span></td></tr>'
        for k in keys:
            ans = page(f"{k}-answers") if k.startswith("lesson") else page("exam-solutions") if k == "exam" else ""
            rows += f'<tr><td>{short_title(k)}</td><td class="num">{page(k)}</td><td class="num">{ans}</td></tr>'
    return f'<table class="toc">{rows}</tbody></table>'


def document(pages):
    css = (HERE / "src/style.css").read_text() + (HERE / "src/print.css").read_text()
    js = "\n".join((HERE / f"src/{n}.js").read_text() for n in ["core", "widgets", "print"])
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light"><head><meta charset="utf-8">
<title>CS 311 Midterm 1 Learning Guide</title>
<style>{css}</style></head>
<body>
<section class="front"><h1>CS 311 Midterm 1 Learning Guide</h1>
<p class="front__lead">Lectures 1 to 10, for working on paper. Each lesson's answers start on a new page after it.</p>
{contents(pages)}
<h2>How to use this guide</h2>{how}</section>
{parts}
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
            check=True, capture_output=True, timeout=120,
        )


def pdf_text():
    if not shutil.which("pdftotext"):
        sys.exit("build_print.py needs pdftotext (brew install poppler) to number the contents page.")
    out = subprocess.run(["pdftotext", str(PDF_OUT), "-"], check=True, capture_output=True, text=True).stdout
    return out.split("\f")[:-1]


def locate(sheets):
    """Find each part's eyebrow, in order, as a whole line. The contents is page 1."""
    wanted = []
    for _, _, keys in DAYS:
        for k in keys:
            if k.startswith("lesson"):
                n = k.split("-")[1]
                wanted += [(k, f"lesson {n}"), (f"{k}-answers", f"lesson {n} answers")]
            elif k == "exam":
                wanted += [("exam", "practice exam"), ("exam-solutions", "practice exam solutions")]
            else:
                wanted.append((k, EYEBROW[k].lower()))
    # Parts appear in guide order, which matches the plan's order.
    pages, at = {}, 1
    for key, line in wanted:
        for i in range(at, len(sheets)):
            if line in (ln.strip().lower() for ln in sheets[i].splitlines()):
                pages[key], at = i + 1, i
                break
        else:
            sys.exit(f"could not find {key!r} in the PDF")
    return pages


def check(page_html, sheets):
    n_q = page_html.count('<article class="pq">')
    n_a = page_html.count('<div class="pa">')
    n_pic = page_html.count('<figure class="pic"')
    assert n_q == QUESTIONS + EXAM_PROBLEMS, f"{n_q} questions"
    assert n_a == QUESTIONS + EXAM_PROBLEMS, f"{n_a} answers"
    assert n_pic == PICTURES, f"{n_pic} pictures"
    text = "\f".join(sheets)
    assert "PICTURE FAILED" not in text, "a picture did not draw"
    assert "<button" not in page_html.split("<script>")[0], "web controls reached the page"


chrome = find_chrome()
first = document({})
make_pdf(chrome, first)
pages = locate(pdf_text())
final = document(pages)
make_pdf(chrome, final)
sheets = pdf_text()
assert locate(sheets) == pages, "numbering the contents moved the pages"
check(final, sheets)
print(f"{len(sheets)} pages, {PDF_OUT.stat().st_size // 1024} KB: {PDF_OUT}")
for key, page in pages.items():
    print(f"  {key:<16} p. {page}")
