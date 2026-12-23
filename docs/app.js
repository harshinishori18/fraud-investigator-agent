const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const pct = v => v == null ? "n/a" : Math.round(v * 100) + "%";
const D = window.CASE_DATA;
const WORD = {BLOCK: "Blocked", APPROVE: "Approved", ESCALATE: "Referred to a person"};

/* Banknote-style engraving: layered rosettes that lean toward the cursor. */
(() => {
  const c = $("#engraving"), x = c.getContext("2d");
  let W, H, mx = 0, my = 0, tx = 0, ty = 0, visible = true;
  function size() {
    const d = Math.min(devicePixelRatio || 1, 2), r = c.getBoundingClientRect();
    W = r.width; H = r.height; c.width = W * d; c.height = H * d; x.setTransform(d, 0, 0, d, 0, 0);
    if (calm) draw(0);
  }
  function rosette(cx, cy, R, amp, k, turns, phase, color) {
    x.strokeStyle = color; x.beginPath();
    for (let i = 0; i <= 600; i++) {
      const a = i / 600 * Math.PI * 2, r = R + amp * Math.sin(k * a + phase) + amp * .35 * Math.sin(turns * a - phase * 2);
      const px = cx + r * Math.cos(a), py = cy + r * Math.sin(a) * (.92 + my * .14);
      i ? x.lineTo(px, py) : x.moveTo(px, py);
    }
    x.stroke();
  }
  function draw(t) {
    mx += (tx - mx) * .05; my += (ty - my) * .05;
    x.clearRect(0, 0, W, H); x.lineWidth = .7;
    const narrow = W < 860;
    const cx = W * (narrow ? .72 : .76) + mx * 30, cy = narrow ? 120 : H * .5 + my * 30;
    const R = narrow ? W * .34 : Math.min(W * .27, H * .52), time = t / 9000;
    [[1, .12, 14, 5], [.76, .14, 11, 7], [.52, .16, 9, 4], [.29, .2, 7, 3]].forEach(([s, a, k, n], ring) => {
      for (let j = 0; j < 9; j++)
        rosette(cx - mx * ring * 14, cy - my * ring * 14, R * s, R * a, k, n,
          j * .7 + (ring % 2 ? -time : time) + mx * 1.5,
          ring === 2 ? "rgba(200,170,110,.34)" : "rgba(169,211,196,.24)");
    });
    if (!calm && visible) requestAnimationFrame(draw);
  }
  new IntersectionObserver(([e]) => { const was = visible; visible = e.isIntersecting; if (visible && !was && !calm) requestAnimationFrame(draw); }).observe(c);
  addEventListener("resize", size);
  $(".hero").addEventListener("pointermove", e => { tx = e.clientX / innerWidth - .5; ty = e.clientY / innerHeight - .5; });
  size(); if (!calm) requestAnimationFrame(draw);
})();

const describe = c => {
  const h = c.history, g = c.graph;
  return {
    payment: `${c.tx.amount} from ${c.tx.account} to ${c.tx.payee}`,
    memo: c.tx.memo,
    history: h.previous_payments ? `${h.previous_payments} earlier payments, average ${h.average_amount}, largest ${h.largest_amount}` : "No earlier payments",
    device: h.previous_payments ? (h.current_device_seen_before ? "Used by this account before" : "New for this account") : "Nothing to compare with",
    links: `${g.accounts_on_this_device_24h} account(s) on the device, ${g.accounts_paying_this_payee_24h} paying the payee`,
    score: `${c.score} out of 1`
  };
};

/* Method: one case record that fills in as you scroll. */
(() => {
  const c = D && (D.cases.find(c => c.truth && c.path === "llm") || D.cases[0]);
  const v = c ? describe(c) : {};
  const rows = [["Payment", v.payment, 0], ["Memo", v.memo, 0], ["History", v.history, 1], ["Device", v.device, 1],
    ["Links", v.links, 2], ["Risk score", v.score, 3], ["Decision", c && WORD[c.decision], 4]];
  $("#record").innerHTML = `<header><span>Case record</span><span>${esc(c ? c.id : "no data yet")}</span></header><dl>` +
    rows.map(([t, val, s]) => `<div class="row" data-s="${s}"><dt>${t}</dt><dd>${esc(val || "Run export_site.py")}</dd></div>`).join("") + "</dl>";
  const set = s => {
    $$(".steps li").forEach(el => el.classList.toggle("now", +el.dataset.s === s));
    $$(".row").forEach(el => el.classList.toggle("on", +el.dataset.s <= s));
  };
  set(0);
  const line = () => {
    const mark = innerHeight * (innerWidth <= 860 ? .6 : .5);
    let s = 0;
    $$(".steps li").forEach(el => { if (el.getBoundingClientRect().top < mark) s = +el.dataset.s; });
    set(s);
  };
  addEventListener("scroll", line, {passive: true}); line();
})();

/* Results: only the numbers in your own files. */
(() => {
  if (!D) return;
  const NAMES = {rules_only: "Rules only", ml_only: "Model score only", full: "AI agent", full_with_guard: "AI agent with memo guard",
    no_graph: "Without the link graph", no_policy: "Without policy search", no_ml: "Without the model score",
    v1_llm_agent: "AI agent, version 1", v2_hybrid: "Hybrid, version 2"};
  const meter = (v, bad) => `<div class="meter ${bad ? "bad" : ""}"><i><b style="width:${(v || 0) * 100}%"></b></i>${pct(v)}</div>`;
  const table = (title, o) => Object.keys(o).length ? `<div class="cell"><h3>${title}</h3><div class="scroll"><table><tr><th>Method</th><th>Precision</th><th>Fraud caught</th><th>Genuine payments blocked</th></tr>` +
    Object.entries(o).map(([k, m]) => `<tr><td>${esc(NAMES[k] || k)}</td><td>${m.precision?.toFixed(2) ?? "n/a"}</td><td>${meter(m.recall)}</td><td>${meter(m.genuine_blocked, true)}</td></tr>`).join("") + "</table></div></div>" : "";
  const big = (v, text, dark) => `<div class="cell six ${dark ? "dark" : ""}"><div class="figure">${v}</div><p>${text}</p></div>`;
  const v1 = D.v2.v1_llm_agent || D.first.full, v2 = D.v2.v2_hybrid;
  let h = "";
  if (v1 && v2) {
    $("#summary").textContent = `On the same new cases, version 1 blocked ${pct(v1.genuine_blocked)} of genuine payments and caught ${pct(v1.recall)} of fraud. Version 2 blocked ${pct(v2.genuine_blocked)} and caught ${pct(v2.recall)}.`;
    h += big(pct(v1.genuine_blocked), "Genuine payments blocked by the AI-only agent (version 1)") +
         big(pct(v2.genuine_blocked), "Genuine payments blocked by the hybrid (version 2)", true);
  } else if (v1) {
    $("#summary").textContent = `The AI agent caught ${pct(v1.recall)} of fraud and blocked ${pct(v1.genuine_blocked)} of genuine payments.`;
    h += big(pct(v1.recall), "Fraud caught by the AI agent", true) + big(pct(v1.genuine_blocked), "Genuine payments it blocked");
  }
  $("#grid").innerHTML = h + table("Version 1 and version 2 on new cases", D.v2) + table("Simple baselines, first test", D.simple) +
    table("Removing one source of evidence, first test", D.first) + table("Hiding instruction-like memos, first test", D.guard);
})();

/* Case review console. */
(() => {
  if (!D || !D.cases.length) return;
  // shuffled so that the list order does not give away the answer
  const cases = D.cases.map(c => [Math.random(), c]).sort((a, b) => a[0] - b[0]).map(a => a[1]);
  const answers = new Map();
  let at = 0;
  function render() {
    const c = cases[at], v = describe(c), guess = answers.get(c.id), done = guess !== undefined;
    $("#queue").innerHTML = cases.map((k, i) => `<button data-i="${i}" aria-current="${i === at}">Case ${esc(k.id)}<span>${answers.has(k.id) ? "Reviewed" : ""}</span></button>`).join("");
    const labels = {payment: "Payment", history: "Account history", device: "Device", links: "Links in 24 hours", score: "Model risk score", memo: "Memo from the payer"};
    $("#detail").innerHTML = `<h3>Case ${esc(c.id)}</h3><dl>${Object.entries(labels).map(([k, t]) => `<div><dt>${t}</dt><dd>${esc(v[k])}</dd></div>`).join("")}</dl>
      <div class="actions"><button class="button dark quiet" data-g="1" ${done ? "disabled" : ""}>Mark as fraud</button><button class="button dark quiet" data-g="0" ${done ? "disabled" : ""}>Mark as genuine</button></div>` +
      (done ? `<div class="verdict ${esc(c.decision)}" aria-live="polite"><h3>${WORD[c.decision] || esc(c.decision)}</h3>
        <p>This payment was ${c.truth ? "fraud" : "genuine"}. Your call was ${guess === c.truth ? "correct" : "incorrect"}.</p>
        <p>${esc(String(c.reason ?? "").replace(/^./, m => m.toUpperCase()))}</p>
        <p class="small">${c.path === "code" ? "Decided by code without an AI call." : "Reviewed by the AI." + (c.tools ? " Evidence consulted: " + esc(c.tools.replaceAll(" > ", ", ").replaceAll("_", " ")) + "." : "")}</p>
        <div class="actions"><button class="button dark quiet" id="next">Next case</button></div></div>` : "");
    const scored = cases.filter(k => answers.has(k.id));
    $("#you").textContent = scored.filter(k => answers.get(k.id) === k.truth).length + "/" + scored.length;
    $("#bot").textContent = scored.filter(k => (k.decision === "APPROVE" ? 0 : 1) === k.truth).length + "/" + scored.length;
  }
  $("#cases").addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    if (b.dataset.i) at = +b.dataset.i;
    else if (b.dataset.g) answers.set(cases[at].id, +b.dataset.g);
    else if (b.id === "next") at = (at + 1) % cases.length;
    const top = $("#queue").scrollTop; render(); $("#queue").scrollTop = top;
  });
  render();
})();

/* Shared-device demonstration (rule P1: three or more accounts in 24 hours). */
(() => {
  let n = 1;
  const svg = $("#graph");
  function render() {
    const alert = n >= 3, pts = Array.from({length: n}, (_, i) => {
      const a = -Math.PI / 2 + i * Math.PI * 2 / n;
      return [260 + 170 * Math.cos(a), 220 + 165 * Math.sin(a)];
    });
    svg.classList.toggle("alert", alert);
    svg.innerHTML = `<circle cx="260" cy="220" r="${alert ? 96 : 70}" fill="${alert ? "#a9874f1f" : "#2f7d6814"}"/>` +
      pts.map(([x, y]) => `<line x1="260" y1="220" x2="${x}" y2="${y}"/>`).join("") +
      `<rect x="232" y="176" width="56" height="88" rx="9" fill="#0b2b26"/><text x="260" y="225" text-anchor="middle" fill="#fff">Device</text>` +
      pts.map(([x, y], i) => `<circle cx="${x}" cy="${y}" r="31" fill="#fbfcfb" stroke="${alert ? "#a9874f" : "#2f7d68"}" stroke-width="2"/><text x="${x}" y="${y + 5}" text-anchor="middle" fill="#10231f">A${i + 1}</text>`).join("");
    $("#state").textContent = alert ? `${n} accounts on one device. The shared device rule applies: block.` : `${n} account${n > 1 ? "s" : ""} on the device. The shared device rule does not apply.`;
    $("#add").disabled = n >= 6; $("#remove").disabled = n <= 1;
  }
  $("#add").onclick = () => { n++; render(); };
  $("#remove").onclick = () => { n--; render(); };
  render();
})();
