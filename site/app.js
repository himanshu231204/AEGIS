(() => {
  'use strict';

  const REPO_BLOB = 'https://github.com/himanshu231204/mutex-ai/blob/main/docs/';

  // Keep in step with docs/README.md. tests/site/test_site.py checks this.
  const HANDBOOK_SECTIONS = [
    {
      title: 'Contributing and planning',
      docs: [
        ['Development guide', 'development.md'],
        ['Agentic coding setup', 'agentic-coding.md'],
        ['VS Code development setup', 'vscode.md'],
        ['Project governance', 'governance.md'],
        ['Glossary', 'glossary.md'],
        ['Implementation roadmap', 'roadmap.md'],
        ['Contributor backlog', 'contributor-backlog.md'],
        ['Architecture decision log', 'decisions.md'],
      ],
    },
    {
      title: 'Architecture and agents',
      docs: [
        ['Architecture overview', 'architecture.md'],
        ['High-level design', 'high-level-design.md'],
        ['Low-level design (ADK & A2A)', 'low-level-design.md'],
        ['Red, Blue and Purple teams', 'teams.md'],
        ['Defining an ADK agent', 'agent-definition.md'],
        ['ADK package layout', 'agent-layout.md'],
        ['Graph workflows', 'graph-workflows.md'],
        ['A2A communication contract', 'a2a.md'],
        ['Security finding to verified fix', 'tools.md'],
        ['Agent API and MCP contracts', 'api.md'],
      ],
    },
    {
      title: 'Data and execution',
      docs: [
        ['PostgreSQL persistence design', 'database.md'],
        ['Entity relationships (ERD)', 'erd.md'],
        ['Case service', 'case-service.md'],
        ['Context and memory', 'context-memory.md'],
        ['Read-only connector manager', 'connector-manager.md'],
        ['Model routing with LiteLLM', 'model-routing.md'],
        ['Central authorization policy', 'policy.md'],
        ['Distributed execution supervisor', 'supervisor.md'],
        ['Cancellation and effects', 'distributed-execution.md'],
        ['Agent safety & guardrails', 'agent-safety.md'],
      ],
    },
    {
      title: 'Quality and release',
      docs: [
        ['Production readiness', 'production-readiness.md'],
        ['Testing strategy', 'testing-strategy.md'],
        ['QA Agent Toolkit', 'qa-agent-toolkit.md'],
        ['Decision harness', 'decision-harness.md'],
        ['PostgreSQL callback cost', 'callback-benchmark.md'],
        ['Dependency and build integrity', 'dependency-security.md'],
        ['Release process', 'release-process.md'],
      ],
    },
    {
      title: 'Operations and security',
      docs: [
        ['Integration guide', 'integration-guide.md'],
        ['Integration Platform high-level design', 'integration-platform-hld.md'],
        ['Integration Platform low-level design', 'integration-platform-lld.md'],
        ['Configuration reference', 'configuration-reference.md'],
        ['Deployment guide', 'deployment.md'],
        ['Threat model', 'threat-model.md'],
        ['Secrets management', 'secrets-management.md'],
        ['Data governance', 'data-governance.md'],
        ['Observability', 'observability.md'],
        ['Service objectives and agreements', 'slo-sla.md'],
        ['Incident response', 'incident-response.md'],
        ['Response and remediation', 'operations.md'],
        ['Disaster recovery', 'disaster-recovery.md'],
        ['Troubleshooting', 'troubleshooting.md'],
      ],
    },
  ];

  // The plugins that mutex_ai/safety.py requires, in their enforced order.
  const MANDATORY_GUARDS = [
    'Scope',
    'Model Guard',
    'Tool Guard',
    'Event Guard',
    'Recovery',
    'Metrics',
  ];

  let agents = [];
  let selectedId = 'B1';
  let activeFilter = 'all';

  /* ---------- Theme ---------- */
  const themeBtn = document.getElementById('theme-toggle');
  if (themeBtn) {
    themeBtn.addEventListener('click', () => {
      const root = document.documentElement;
      const next = root.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
      root.setAttribute('data-theme', next);
      try {
        localStorage.setItem('mutex-ai-theme', next);
      } catch (_err) {}
    });
  }

  /* ---------- Navigation / Views ---------- */
  const views = ['overview', 'fleet', 'docs'];

  function showView(name) {
    const target = views.includes(name) ? name : 'overview';
    views.forEach((v) => {
      const section = document.getElementById(`view-${v}`);
      if (section) section.classList.toggle('active', v === target);
    });
    document.querySelectorAll('[data-nav]').forEach((el) => {
      el.classList.toggle('active', el.getAttribute('data-nav') === target && el.classList.contains('nav-link'));
    });
    window.scrollTo({ top: 0, behavior: 'instant' });
  }

  // Links change the hash themselves, so the Back button works.
  function showCurrentView() {
    showView(window.location.hash.replace(/^#/, ''));
  }

  window.addEventListener('hashchange', showCurrentView);
  showCurrentView();

  /* ---------- Copy Quickstart ---------- */
  const copyBtn = document.getElementById('copy-cmd');
  const cmdEl = document.getElementById('quickstart-cmd');
  if (copyBtn && cmdEl) {
    copyBtn.addEventListener('click', async () => {
      const text = cmdEl.textContent.trim();
      const label = copyBtn.querySelector('.copy-label');
      try {
        await navigator.clipboard.writeText(text);
        if (label) label.textContent = 'Copied';
      } catch (_err) {
        const range = document.createRange();
        range.selectNodeContents(cmdEl);
        const sel = window.getSelection();
        if (sel) {
          sel.removeAllRanges();
          sel.addRange(range);
        }
        if (label) label.textContent = 'Selected';
      }
      setTimeout(() => {
        if (label) label.textContent = 'Copy';
      }, 1600);
    });
  }

  /* ---------- Helpers ---------- */
  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function matchesFilter(agent) {
    if (activeFilter === 'all') return true;
    if (activeFilter === 'operations' || activeFilter === 'lab') return agent.zone === activeFilter;
    if (activeFilter === 'workflow' || activeFilter === 'llm') return agent.kind === activeFilter;
    return true;
  }

  function createAgentButton(agent) {
    const isCoord = agent.delegates && agent.delegates.length > 0;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'agent-node';
    if (isCoord) btn.classList.add('is-coord');
    if (agent.id === selectedId) btn.classList.add('selected');
    if (!matchesFilter(agent)) btn.classList.add('dimmed');
    btn.setAttribute('data-agent-id', agent.id);
    btn.setAttribute('aria-pressed', String(agent.id === selectedId));
    btn.innerHTML = `
      <div class="agent-top">
        <span class="agent-id">${escapeHtml(agent.id)}</span>
        <span class="agent-kind">${escapeHtml(agent.kind)}</span>
      </div>
      <div class="agent-name">${escapeHtml(agent.name)}</div>
    `;
    btn.addEventListener('click', () => {
      selectAgent(agent.id);
    });
    return btn;
  }

  function renderInspector() {
    const panel = document.getElementById('agent-inspector');
    if (!panel) return;
    const agent = agents.find((a) => a.id === selectedId) || agents[0];
    if (!agent) {
      panel.innerHTML = '<p class="side-note">Could not load <code>docs/agent-registry.json</code>.</p>';
      return;
    }

    const toolsHtml = (agent.tools || [])
      .map((t) => `<span class="code-chip">${escapeHtml(t)}</span>`)
      .join('');
    const keysHtml = (agent.session_keys || [])
      .map((k) => `<span class="code-chip">${escapeHtml(k)}</span>`)
      .join('');
    const delegatesHtml =
      agent.delegates && agent.delegates.length > 0
        ? `<div class="insp-section">
             <div class="insp-label">Delegates to</div>
             <div class="chip-row">${agent.delegates
               .map((d) => `<button type="button" class="code-chip" data-jump="${escapeHtml(d)}">${escapeHtml(d)}</button>`)
               .join('')}</div>
           </div>`
        : '';

    const guardsHtml = MANDATORY_GUARDS.map(
      (g) => `<li><span class="guard-check" aria-hidden="true">✓</span><span>${escapeHtml(g)}</span></li>`
    ).join('');

    panel.innerHTML = `
      <h2 class="insp-title">${escapeHtml(agent.id)} · ${escapeHtml(agent.name)}</h2>
      <div class="insp-badges">
        <span class="tag tag-accent">${escapeHtml(agent.kind)}</span>
        <span class="tag">${escapeHtml(agent.zone)}</span>
        <span class="tag mono">${escapeHtml(agent.skill)}</span>
      </div>

      <div class="insp-section">
        <div class="insp-label">Typed MCP tools</div>
        <div class="chip-row">${toolsHtml || '<span class="muted-sm">None</span>'}</div>
      </div>

      <div class="insp-section">
        <div class="insp-label">Session keys</div>
        <div class="chip-row">${keysHtml || '<span class="muted-sm">None</span>'}</div>
      </div>

      <div class="insp-section">
        <div class="insp-label">Contract flow</div>
        <div class="flow-row">
          <span class="code-chip">${escapeHtml(agent.input)}</span>
          <span aria-hidden="true">→</span>
          <span class="code-chip">${escapeHtml(agent.output)}</span>
        </div>
      </div>

      ${delegatesHtml}

      <div class="insp-section">
        <div class="insp-label">Mandatory runtime guards</div>
        <ul class="guard-list">${guardsHtml}</ul>
      </div>
    `;

    panel.querySelectorAll('[data-jump]').forEach((el) => {
      el.addEventListener('click', () => {
        selectAgent(el.getAttribute('data-jump'));
      });
    });
  }

  // Rendering replaces the buttons, so return focus to the selected one.
  function selectAgent(id) {
    selectedId = id;
    renderFleet();
    const node = document.querySelector(`[data-agent-id="${CSS.escape(id)}"]`);
    if (node) node.focus();
  }

  function renderFleet() {
    const opsRoot = document.getElementById('ops-root');
    const branchBlue = document.getElementById('branch-blue');
    const branchPurple = document.getElementById('branch-purple');
    const labStack = document.getElementById('lab-stack');
    if (!opsRoot || !branchBlue || !branchPurple || !labStack) return;

    opsRoot.innerHTML = '';
    branchBlue.innerHTML = '';
    branchPurple.innerHTML = '';
    labStack.innerHTML = '';

    agents.forEach((a) => {
      const node = createAgentButton(a);
      if (a.id === 'C0') opsRoot.appendChild(node);
      else if (a.id.startsWith('B')) branchBlue.appendChild(node);
      else if (a.id.startsWith('P')) branchPurple.appendChild(node);
      else if (a.id.startsWith('R')) labStack.appendChild(node);
    });

    renderInspector();
  }

  document.querySelectorAll('#zone-filters .pill').forEach((pill) => {
    pill.addEventListener('click', () => {
      activeFilter = pill.getAttribute('data-filter') || 'all';
      document.querySelectorAll('#zone-filters .pill').forEach((p) => {
        p.classList.toggle('active', p === pill);
      });
      renderFleet();
    });
  });

  async function loadRegistry() {
    try {
      const res = await fetch('data/agent-registry.json');
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data.agents)) {
          agents = data.agents;
          renderFleet();
          return;
        }
      }
    } catch (_err) {}
    const panel = document.getElementById('agent-inspector');
    if (panel) {
      panel.innerHTML = '<p class="side-note">Run <code>make site</code> to preview with the agent registry.</p>';
    }
  }

  /* ---------- Handbook Search ---------- */
  function renderHandbook(query = '') {
    const container = document.getElementById('handbook-list');
    if (!container) return;
    const q = query.trim().toLowerCase();
    container.innerHTML = '';

    let matched = 0;
    HANDBOOK_SECTIONS.forEach((section) => {
      const docs = section.docs.filter(
        ([title, file]) =>
          !q || title.toLowerCase().includes(q) || file.toLowerCase().includes(q) || section.title.toLowerCase().includes(q)
      );
      if (docs.length === 0) return;
      matched += docs.length;

      const card = document.createElement('div');
      card.className = 'handbook-cat';
      card.innerHTML = `
        <h3>${escapeHtml(section.title)}</h3>
        <ul>
          ${docs
            .map(
              ([title, file]) =>
                `<li><a href="${REPO_BLOB}${encodeURIComponent(file)}" target="_blank" rel="noopener noreferrer">${escapeHtml(title)}</a></li>`
            )
            .join('')}
        </ul>
      `;
      container.appendChild(card);
    });

    if (matched === 0) {
      container.innerHTML = `<div class="handbook-cat"><p class="side-note">No handbook pages match "<strong>${escapeHtml(query)}</strong>".</p></div>`;
    }
  }

  const searchInput = document.getElementById('docs-search');
  if (searchInput) {
    searchInput.addEventListener('input', (e) => renderHandbook(e.target.value));
  }

  /* ---------- Interactive 64s Explainer Player ---------- */
  function initExplainer() {
    const shell = document.getElementById('player-shell');
    const frame = document.getElementById('player-frame');
    const overlay = document.getElementById('player-overlay');
    const playBtn = document.getElementById('player-play');
    const fsBtn = document.getElementById('player-fs');
    const scrub = document.getElementById('player-scrub');
    const tc = document.getElementById('player-tc');
    const chBox = document.getElementById('player-chapters');
    if (!shell || !frame || !playBtn || !scrub || !tc || !chBox) return;

    const DURATION = 64.0;
    const SCENES = [
      { label: '1. Hook', t: 0 },
      { label: '2. Separation', t: 6 },
      { label: '3. Integration & Use', t: 14 },
      { label: '4. 17 Roles', t: 23 },
      { label: '5. 6 Plugins', t: 33 },
      { label: '6. Gateway & PG', t: 43 },
      { label: '7. Preview Status', t: 52 },
      { label: '8. Try Locally', t: 58 },
    ];

    const pills = SCENES.map((s) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'chapter-pill';
      btn.textContent = s.label;
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        render(s.t);
        if (overlay) overlay.classList.add('hidden');
      });
      chBox.appendChild(btn);
      return { ...s, el: btn };
    });

    let curT = 21.5;
    let playing = false;
    let rafId = 0;
    let lastTs = 0;

    function fmt(sec) {
      const s = Math.max(0, Math.min(DURATION, Math.floor(sec)));
      return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
    }

    function fit() {
      const w = shell.clientWidth || 960;
      frame.style.transform = `scale(${w / 1920})`;
    }
    window.addEventListener('resize', fit);
    if (typeof ResizeObserver === 'function') {
      new ResizeObserver(fit).observe(shell);
    }
    fit();

    function render(t) {
      curT = Math.max(0, Math.min(DURATION, t));
      try {
        if (frame.contentWindow && typeof frame.contentWindow.seek === 'function') {
          frame.contentWindow.seek(curT);
        }
      } catch (_err) {}
      scrub.value = String(curT);
      tc.textContent = `${fmt(curT)} / 01:04`;
      let activeIdx = 0;
      for (let i = 0; i < pills.length; i += 1) {
        if (curT >= pills[i].t) activeIdx = i;
      }
      pills.forEach((p, idx) => p.el.classList.toggle('active', idx === activeIdx));
    }

    function setPlaying(next) {
      playing = next;
      playBtn.textContent = playing ? 'Pause' : 'Play';
      if (overlay) overlay.classList.toggle('hidden', playing);
      if (playing) {
        if (curT >= DURATION - 0.1) curT = 0;
        lastTs = performance.now();
        rafId = requestAnimationFrame(tick);
      } else if (rafId) {
        cancelAnimationFrame(rafId);
        rafId = 0;
      }
    }

    function tick(now) {
      if (!playing) return;
      const dt = (now - lastTs) / 1000;
      lastTs = now;
      const nextT = curT + dt;
      if (nextT >= DURATION) {
        render(DURATION);
        setPlaying(false);
        return;
      }
      render(nextT);
      rafId = requestAnimationFrame(tick);
    }

    frame.addEventListener('load', () => {
      fit();
      render(curT);
    });
    shell.addEventListener('click', () => setPlaying(!playing));
    playBtn.addEventListener('click', () => setPlaying(!playing));
    scrub.addEventListener('input', (e) => {
      render(parseFloat(e.target.value));
      if (overlay) overlay.classList.add('hidden');
    });
    if (fsBtn) {
      fsBtn.addEventListener('click', () => {
        if (document.fullscreenElement) {
          document.exitFullscreen?.();
        } else {
          shell.requestFullscreen?.();
        }
      });
    }

    document.querySelectorAll('[data-jump-explainer]').forEach((link) => {
      link.addEventListener('click', (e) => {
        e.preventDefault();
        showView('overview');
        const target = document.getElementById('explainer');
        if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        if (!playing) setPlaying(true);
      });
    });
  }

  renderHandbook();
  loadRegistry();
  initExplainer();
})();
