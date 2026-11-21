/* Runs in the print page. Mounts each simulator off-screen, moves it to the state
   the guide's picture showed, and keeps only the drawing. The controls never reach
   the page, so the print version cannot drift from what the simulators draw. */
(function () {
  const mount = (conf) => {
    const host = document.createElement('div');
    host.dataset.conf = JSON.stringify(conf);
    window.mountWidget(host);
    return host;
  };
  const svg = (host) => host.querySelector('.w__draw svg').outerHTML;
  const toStep = (host, k) => {
    const range = host.querySelector('.step__range');
    range.value = k === undefined ? range.max : k;
    range.dispatchEvent(new Event('input'));
    return host;
  };
  const panel = (label, drawing) => ({ label, drawing });

  /* Which state each picture shows. Anything not listed runs to its last step. */
  const STATES = {
    /* The first state: nodes in topological order, with incoming-edge counts. */
    topo: (host) => [panel('', svg(host))],
    analyze: (host) => [panel('', svg(host))],
    twotrees: (host) => [panel('', svg(host))],
    /* The text checks the swap against the picture, so show both orders. */
    lateness: (host) => {
      const before = svg(host);
      host.querySelector('.btn--primary').click();
      return [panel('Before: i, then j', before), panel('After the swap: j, then i', svg(host))];
    },
    /* The step that finds e', then the step that swaps it out. */
    cut: (host) => [
      panel("Spanning tree T, cost 21. The dashed edge b-e is e'.", svg(toStep(host, 3))),
      panel("T' = T + b-c - b-e, cost 18", svg(toStep(host, 4))),
    ],
  };
  /* The legends the simulators give on screen, reworded so none relies on colour. */
  const NOTES = {
    gs: "Thick lines are the final matches, dashed lines were traded away, dotted lines were rejected. Crossed-out names are offers already made; on a student's list, bold is the final partner.",
    topo: 'in: k is the number of edges coming into that node before any are removed.',
    intervals: 'Filled bars are the shows taken. Dashed bars are the shows skipped.',
    lateness: "The tick on each row is that job's deadline. +k means k late.",
    dijkstra: "The number under each node is its final distance. Thick edges are each node's prev edge.",
    mst: 'Thick edges are in the MST. Dotted edges were skipped because they would close a cycle.',
    uf: 'The filled node is the representative. Arrows point toward it.',
  };

  /* Drawn a little under screen size, so small graphs do not fill the page. */
  function sized(drawing) {
    const box = document.createElement('div');
    box.innerHTML = drawing;
    const s = box.firstElementChild;
    s.style.width = `${Math.round(s.viewBox.baseVal.width * 0.9)}px`;
    return box.innerHTML;
  }

  /* Pictures for the worksheet's own walk-throughs, drawn the same way as the rest. */
  const DRAWN = {
    /* Rows by depth, with tree edges solid and every other edge dashed. */
    tree(spec) {
      const g = C.graph(spec.edges);
      const run = spec.mode === 'bfs' ? C.bfs(g, spec.start) : C.dfs(g, spec.start);
      const lay = treeLayout(g, run.tree, spec.start, spec.mode === 'bfs' ? 'L' : 'd');
      const inTree = new Set(run.tree.map(([a, b]) => C.ekey(a, b)));
      const nodes = g.nodes.map((v) => ({ id: v, x: lay.pos[v].x, y: lay.pos[v].y, cls: v === spec.start ? 'current' : '' }));
      const edges = g.edges.map((e) => ({ a: e.a, b: e.b, cls: inTree.has(C.ekey(e.a, e.b)) ? 'tree' : 'nontree' }));
      return draw({ w: lay.w, h: lay.h, nodes, edges, extra: lay.extra, free: true });
    },
    /* Fixed positions, as for weighted graphs. Named edges are drawn thick. */
    free(spec) {
      const g = C.graph(spec.edges, { directed: !!spec.directed });
      const thick = new Set(spec.thick || []);
      const nodes = g.nodes.map((v) => ({ id: v, x: spec.pos[v][0], y: spec.pos[v][1], sub: spec.sub ? spec.sub[v] : undefined }));
      const edges = g.edges.map((e) => ({ a: e.a, b: e.b, w: e.w, arrow: !!spec.directed, cls: thick.has(`${e.a}${spec.directed ? '>' : '-'}${e.b}`) ? 'tree' : '' }));
      return draw({ w: spec.w, h: spec.h, nodes, edges, free: true });
    },
    /* Left to right in the given order, so forward edges arc over the top. */
    line(spec) {
      const g = C.graph(spec.edges, { directed: true });
      const gap = 92;
      const x = Object.fromEntries(spec.order.map((n, i) => [n, 44 + i * gap]));
      const nodes = spec.order.map((n) => ({ id: n, x: x[n], y: 130 }));
      const edges = g.edges.map((e) => {
        const dist = spec.order.indexOf(e.b) - spec.order.indexOf(e.a);
        return { a: e.a, b: e.b, arrow: true, bend: dist === 1 ? 0 : -(18 + dist * gap * 0.2) };
      });
      return draw({ w: 88 + gap * (spec.order.length - 1), h: 170, nodes, edges, free: true });
    },
  };

  document.querySelectorAll('.pic').forEach((fig) => {
    const slot = fig.querySelector('.pic__draw');
    if (fig.dataset.drawn) {
      try {
        const spec = JSON.parse(fig.dataset.drawn);
        const box = document.createElement('div');
        box.innerHTML = DRAWN[spec.kind](spec);
        slot.innerHTML = `<div class="pic__panel">${sized(box.querySelector('svg').outerHTML)}</div>`;
      } catch (e) {
        slot.textContent = `PICTURE FAILED: ${fig.dataset.drawn}: ${e.message}`;
      }
      return;
    }
    const conf = JSON.parse(fig.dataset.conf);
    try {
      const host = mount(conf);
      const panels = STATES[conf.w] ? STATES[conf.w](host) : [panel('', svg(toStep(host)))];
      slot.innerHTML = panels
        .map((p) => `<div class="pic__panel">${p.label ? `<div class="pic__label">${p.label}</div>` : ''}${sized(p.drawing)}</div>`)
        .join('');
      if (NOTES[conf.w]) slot.insertAdjacentHTML('beforeend', `<div class="pic__note">${NOTES[conf.w]}</div>`);
    } catch (e) {
      slot.textContent = `PICTURE FAILED: ${conf.w}: ${e.message}`;
    }
  });
})();
