# CS 311 Midterm 1 Learning Guide

The study guide for lectures 1 to 10 as one page: ten lessons, a math toolkit, a
proof cheat sheet and a 12-problem practice exam. Answers stay hidden until you
ask for them, and the guide's algorithms run step by step.

| Part | What it does |
| --- | --- |
| Questions | 116 questions with hidden answers. Mark each one "Got it" or "Review later"; flagged ones collect in a review queue. |
| Simulators | Gale-Shapley, Big-O bounds, BFS, DFS, the bipartite test, topological sort, interval scheduling, lateness, Dijkstra, Kruskal, Prim, the cut property and union-find. Most can quiz you on the next step. |
| Flashcards | 43 cards: definitions, running times and proof patterns. |
| Practice exam | A 2-hour timer, a box for your answers, locked solutions and self-scoring. |

Progress and exam answers stay in the reader's browser.

## Running it

```bash
npm run build
npm test
```

`npm run build` writes the single-file `dist/index.html` that `../site/build.sh`
publishes at `/midterm-guide/`. It needs Python 3 and no packages. `npm test`
holds the simulators to the traces and answers printed in the guide.

## Printing it

```bash
npm run print
```

`npm run print` writes `dist/midterm-guide-print.pdf`, the whole guide for working
on paper. Each lesson's answers start on a new page after it, the simulators become
the pictures they replaced, and the first page is a contents table laid out as a
four-day plan. It needs Google Chrome to make the PDF and `pdftotext` (from poppler)
to number the contents, and it stops with an error if a question, answer or picture
goes missing. The PDF is not published with the site.

## Layout

```
doc.xml            the guide's text, exported from the source document
build.py           turns doc.xml into the page and places each simulator
build_print.py     reuses build.py to make the print PDF
src/core.js        the algorithms, with no DOM, so test.js can run them
src/widgets.js     draws the simulators
src/app.js         routing, progress, flashcards, review queue, exam
src/style.css      the same tokens as ../graphs
src/print.js       moves each simulator to its picture's state for the PDF
src/print.css      the print layout, on top of style.css
test.js            checks the engines against the guide
```

To change the wording, edit `doc.xml` and rebuild. `build.py` stops with an error
if any question ends up without an answer.
