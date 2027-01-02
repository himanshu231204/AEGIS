/* Behavior of the handbook pages rendered by scripts/build_site_docs.py. */
(() => {
  'use strict';

  const root = document.documentElement;

  // The page list starts open for readers without JavaScript. On a phone it
  // would push the guide off screen, so close it there.
  const nav = document.querySelector('.doc-nav');
  const narrow = window.matchMedia('(max-width: 900px)');
  const fitNav = () => {
    nav.open = !narrow.matches;
  };
  fitNav();
  narrow.addEventListener('change', fitNav);
  const current = nav.querySelector('[aria-current]');
  if (current && !narrow.matches) {
    nav.scrollTop = current.offsetTop - nav.clientHeight / 2;
  }

  // Without Mermaid, for example offline, readers still see the diagram source.
  const diagrams = [...document.querySelectorAll('pre.mermaid')];
  const sources = diagrams.map((node) => node.textContent);

  async function drawDiagrams() {
    if (!window.mermaid || diagrams.length === 0) return;
    window.mermaid.initialize({
      startOnLoad: false,
      securityLevel: 'strict',
      theme: root.getAttribute('data-theme') === 'light' ? 'default' : 'dark',
    });
    diagrams.forEach((node, i) => {
      node.removeAttribute('data-processed');
      node.textContent = sources[i];
    });
    await window.mermaid.run({ nodes: diagrams, suppressErrors: true });
  }

  document.getElementById('theme-toggle').addEventListener('click', () => {
    const next = root.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
    root.setAttribute('data-theme', next);
    try {
      localStorage.setItem('mutex-ai-theme', next);
    } catch (e) {}
    drawDiagrams();
  });

  drawDiagrams();
})();
