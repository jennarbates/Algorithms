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

  /* Drawn at 0.8 of screen size, so small graphs do not fill the page. */
  function sized(drawing) {
    const box = document.createElement('div');
    box.innerHTML = drawing;
    const s = box.firstElementChild;
    s.style.width = `${Math.round(s.viewBox.baseVal.width * 0.8)}px`;
    return box.innerHTML;
  }

  document.querySelectorAll('.pic').forEach((fig) => {
    const conf = JSON.parse(fig.dataset.conf);
    const slot = fig.querySelector('.pic__draw');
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
