#!/usr/bin/env node
/**
 * SuperSwarm-Bench v1 — Publication Chart Renderer (Wave-5: Roundtable + L-12 Berserk 12w)
 *
 * Zero external npm dependencies (Node 24 built-in WebSocket/fetch + Headless Chrome CDP).
 * Reads canonical benchmark JSONs from ../results/ and renders 3 pure-white (#FFFFFF)
 * publication charts into ../../../docs/screens/:
 *   1. bench-01-4dim-overview.png
 *   2. bench-02-speedup-crossover.png
 *   3. bench-03-rework-resilience-goodput.png
 *
 * Usage:
 *   node benchmarks/superswarm-bench-v1/scripts/render_bench_charts.mjs
 */

import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import process from "node:process";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BENCH_ROOT = path.resolve(__dirname, "..");
const REPO_ROOT = path.resolve(BENCH_ROOT, "..", "..");
const RESULTS_DIR = path.join(BENCH_ROOT, "results");
const OUT_DIR = path.join(REPO_ROOT, "docs", "screens");
const CHROME_BIN = process.env.CHROME_BIN || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

const FONT_SANS = `-apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Helvetica Neue", Arial, sans-serif`;
const FONT_MONO = `ui-monospace, "SF Mono", Menlo, Monaco, Consolas, monospace`;

const COLORS = {
  bg: "#FFFFFF",
  card: "#F9FAFB",
  border: "#E5E7EB",
  borderStrong: "#D1D5DB",
  ink: "#111827",
  inkSub: "#4B5563",
  inkMute: "#6B7280",
  singleFill: "#94A3B8",
  singleSoft: "#F1F5F9",
  singleText: "#334155",
  nativeFill: "#F59E0B",
  nativeSoft: "#FFFBEB",
  nativeText: "#92400E",
  superFill: "#2563EB",
  superVer: "#93C5FD",
  superSoft: "#EFF6FF",
  superText: "#1D4ED8",
  berserkFill: "#0D9488",
  berserkVer: "#5EEAD4",
  berserkSoft: "#F0FDFA",
  berserkBorder: "#99F6E4",
  berserkText: "#0F766E",
  ok: "#059669",
  okSoft: "#ECFDF5",
  okBorder: "#A7F3D0",
  okText: "#065F46",
  coordTax: "#FECACA",
  coordText: "#B91C1C",
};

function esc(v) {
  return String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function fmt(n, d = 1) {
  const f = 10 ** d;
  return (Math.round((Number(n) + Number.EPSILON) * f) / f).toFixed(d);
}

function fmtInt(n) {
  return Math.round(Number(n)).toLocaleString("en-US");
}

function readPngDims(filePath) {
  const buf = fs.readFileSync(filePath);
  if (buf.length < 24 || buf[0] !== 137 || buf[1] !== 80) return null;
  return { width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) };
}

class ChromeCDP {
  constructor() {
    this.proc = null;
    this.ws = null;
    this.userDataDir = null;
    this.nextId = 1;
    this.pending = new Map();
  }

  async launch() {
    this.userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), "ss-bench-chart-"));
    const args = [
      "--headless=new", "--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage",
      "--hide-scrollbars", "--mute-audio", "--force-device-scale-factor=1",
      "--remote-debugging-port=0", `--user-data-dir=${this.userDataDir}`, "about:blank",
    ];
    this.proc = spawn(CHROME_BIN, args, { stdio: ["ignore", "pipe", "pipe"] });
    const port = await new Promise((resolve, reject) => {
      let buf = "";
      const timer = setTimeout(() => reject(new Error("Chrome CDP launch timeout")), 20000);
      const onData = (chunk) => {
        buf += chunk.toString("utf8");
        const m = buf.match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)\//);
        if (m) { clearTimeout(timer); resolve(Number(m[1])); }
      };
      this.proc.stderr.on("data", onData);
      this.proc.stdout.on("data", onData);
      this.proc.once("exit", (code) => { clearTimeout(timer); reject(new Error(`Chrome exited (${code})`)); });
    });

    let pageWsUrl = null;
    for (let i = 0; i < 30; i += 1) {
      try {
        const res = await fetch(`http://127.0.0.1:${port}/json/list`);
        const targets = await res.json();
        const page = targets.find((t) => t.type === "page" && t.webSocketDebuggerUrl);
        if (page) { pageWsUrl = page.webSocketDebuggerUrl; break; }
      } catch {}
      await new Promise((r) => setTimeout(r, 100));
    }
    if (!pageWsUrl) throw new Error("Failed to discover Chrome page WebSocket URL");

    await new Promise((resolve, reject) => {
      const ws = new WebSocket(pageWsUrl);
      this.ws = ws;
      ws.addEventListener("open", () => resolve());
      ws.addEventListener("error", (err) => reject(err));
      ws.addEventListener("message", (ev) => {
        const msg = JSON.parse(typeof ev.data === "string" ? ev.data : ev.data.toString("utf8"));
        if (msg.id && this.pending.has(msg.id)) {
          const { res, rej } = this.pending.get(msg.id);
          this.pending.delete(msg.id);
          if (msg.error) rej(new Error(`CDP ${msg.error.code}: ${msg.error.message}`));
          else res(msg.result);
        }
      });
    });
    await this.send("Page.enable");
    await this.send("Runtime.enable");
  }

  send(method, params = {}) {
    const id = this.nextId++;
    return new Promise((res, rej) => {
      this.pending.set(id, { res, rej });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  async renderHtmlToPng(html, width, height, outPath) {
    await this.send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
    await this.send("Page.navigate", { url: "about:blank" });
    await new Promise((r) => setTimeout(r, 30));
    const tree = await this.send("Page.getFrameTree");
    await this.send("Page.setDocumentContent", { frameId: tree.frameTree.frame.id, html });
    await this.send("Runtime.evaluate", {
      expression: `(async () => {
        if (document.fonts && document.fonts.ready) await document.fonts.ready;
        await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
        return true;
      })()`,
      awaitPromise: true,
    });
    const { data } = await this.send("Page.captureScreenshot", {
      format: "png",
      clip: { x: 0, y: 0, width, height, scale: 1 },
    });
    fs.writeFileSync(outPath, Buffer.from(data, "base64"));
    const dims = readPngDims(outPath);
    const bytes = fs.statSync(outPath).size;
    console.log(`[CHART] ${path.basename(outPath)} -> ${dims.width}x${dims.height}, ${(bytes / 1024).toFixed(1)} KB`);
  }

  async close() {
    try { if (this.ws) this.ws.close(); } catch {}
    try { if (this.proc) this.proc.kill("SIGKILL"); } catch {}
    try { if (this.userDataDir) fs.rmSync(this.userDataDir, { recursive: true, force: true }); } catch {}
  }
}

function sharedCss(width, height) {
  return `
  *{box-sizing:border-box;margin:0;padding:0}
  body{width:${width}px;height:${height}px;background:${COLORS.bg};color:${COLORS.ink};font-family:${FONT_SANS};overflow:hidden;padding:22px 30px 18px;-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
  .frame{height:100%;display:flex;flex-direction:column;justify-content:space-between;gap:12px}
  .header{display:flex;align-items:flex-start;justify-content:space-between;gap:14px;padding-bottom:11px;border-bottom:2px solid ${COLORS.border}}
  .h-left{display:flex;flex-direction:column;gap:4px;min-width:0}
  .kicker-row{display:flex;align-items:center;gap:8px;flex-wrap:nowrap}
  .kicker{font-family:${FONT_MONO};font-size:12.5px;font-weight:800;letter-spacing:0.03em;color:${COLORS.superText};background:${COLORS.superSoft};border:1.5px solid #BFDBFE;padding:3px 10px;border-radius:999px;white-space:nowrap}
  .meta-tag{font-family:${FONT_MONO};font-size:12.5px;font-weight:700;color:${COLORS.inkSub};background:#F3F4F6;padding:3px 10px;border-radius:999px;white-space:nowrap}
  h1{font-size:26px;font-weight:900;color:${COLORS.ink};line-height:1.15;letter-spacing:-0.02em;white-space:nowrap}
  .sub{font-size:14px;font-weight:600;color:${COLORS.inkSub};line-height:1.3}
  .legend{display:flex;align-items:center;gap:8px;flex-shrink:0;background:${COLORS.card};border:1.5px solid ${COLORS.border};border-radius:10px;padding:7px 12px;margin-top:2px;white-space:nowrap}
  .leg-item{display:inline-flex;align-items:center;gap:5px;font-size:13px;font-weight:800;color:${COLORS.ink};white-space:nowrap}
  .leg-dot{width:11px;height:11px;border-radius:3px;display:inline-block;flex-shrink:0}
  .leg-sep{width:1px;height:14px;background:${COLORS.borderStrong}}
  .dot-s{background:${COLORS.singleFill}}
  .dot-n{background:${COLORS.nativeFill}}
  .dot-u{background:${COLORS.superFill}}
  .dot-b{background:${COLORS.berserkFill}}
  .dot-v{background:${COLORS.superVer}}
  .dot-c{background:${COLORS.coordTax};border:1px solid #F87171}
  .footer{display:flex;align-items:center;justify-content:space-between;padding-top:8px;border-top:1.5px solid ${COLORS.border};font-size:12.5px;font-weight:600;color:${COLORS.inkMute}}
  .footer strong{color:${COLORS.ink};font-weight:800}
  `;
}

function legendHtml(includeBerserk = true, extra = "") {
  return `<div class="legend">
    <span class="leg-item"><span class="leg-dot dot-s"></span>Single</span>
    <span class="leg-sep"></span>
    <span class="leg-item"><span class="leg-dot dot-n"></span>Native /swarm</span>
    <span class="leg-sep"></span>
    <span class="leg-item"><span class="leg-dot dot-u"></span>SuperSwarm 6w</span>
    ${includeBerserk ? `<span class="leg-sep"></span><span class="leg-item"><span class="leg-dot dot-b"></span>Berserk 12w</span>` : ""}
    ${extra}
  </div>`;
}

// ───────────────────────── Chart 1: 4-Dimension Scorecard (Roundtable + Berserk 12w, 1400×860) ─────────────────────────

function buildChart01Html(d12, d3, d4) {
  const s2 = d12.dim1_scaling_crossover.scales["S-2"].arms;
  const m6 = d12.dim1_scaling_crossover.scales["M-6"].arms;
  const l12 = d12.dim1_scaling_crossover.scales["L-12"].arms;
  const b12 = l12.arm_c_superswarm_berserk_12w;
  const stress = d12.dim2_conflict_stress;

  const l12SingleProd = l12.arm_a_single.telemetry.productive_tool_share_pct;
  const l12SingleCoord = l12.arm_a_single.telemetry.coordination_tool_share_pct;
  const l12NativeProd = l12.arm_b_native_swarm.telemetry.productive_tool_share_pct;
  const l12NativeCoord = l12.arm_b_native_swarm.telemetry.coordination_tool_share_pct;
  const l12SuperProd = l12.arm_c_superswarm.telemetry.productive_tool_share_pct;
  const l12SuperCoord = l12.arm_c_superswarm.telemetry.coordination_tool_share_pct;
  const coordDeltaPp = Number((l12NativeCoord - l12SuperCoord).toFixed(1));

  const abL12 = d4.controlled_ab_goodput.by_scale["L-12"];
  const r3aOff = d3.dim3a_rework_convergence.summary.context_pack_off;
  const r3aOn = d3.dim3a_rework_convergence.summary.context_pack_on;
  const r3aDelta = d3.dim3a_rework_convergence.summary.delta;
  const r3b = d3.dim3b_fault_injection;

  const solo = d4.cohorts.solo_single_agent_coding;
  const nat = d4.cohorts.native_single_session_swarm;
  const sup = d4.cohorts.superswarm_multi_session_fleet;
  const totalRuns = solo.sample_size + nat.sample_size + sup.sample_size;
  const cmp = d4.cross_cohort_comparisons;

  const maxBurst = sup.median_metrics.effective_output_tokens_per_min;
  const pctBurst = (v) => Math.max(9, Math.round((v / maxBurst) * 100));

  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><style>
  ${sharedCss(1400, 860)}
  .grid-2x2{flex:1;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:13px;min-height:0}
  .card{background:${COLORS.card};border:1.5px solid ${COLORS.border};border-radius:14px;padding:13px 16px;display:flex;flex-direction:column;justify-content:space-between;gap:8px;min-height:0;overflow:hidden}
  .c-head{display:flex;align-items:center;justify-content:space-between;gap:8px}
  .c-title-wrap{display:flex;flex-direction:column;gap:2px;min-width:0}
  .dim-badge{font-family:${FONT_MONO};font-size:11.5px;font-weight:800;color:${COLORS.inkSub};text-transform:uppercase;letter-spacing:0.04em}
  .c-title{font-size:17px;font-weight:900;color:${COLORS.ink};line-height:1.18;white-space:nowrap}
  .kpi-pill{display:flex;flex-direction:column;align-items:flex-end;background:${COLORS.bg};border:1.5px solid ${COLORS.border};border-radius:10px;padding:4px 10px;flex-shrink:0}
  .kpi-pill.blue{background:${COLORS.superSoft};border-color:#BFDBFE}
  .kpi-pill.teal{background:${COLORS.berserkSoft};border-color:${COLORS.berserkBorder}}
  .kpi-pill.green{background:${COLORS.okSoft};border-color:${COLORS.okBorder}}
  .kpi-val{font-family:${FONT_MONO};font-size:20px;font-weight:900;line-height:1.1;color:${COLORS.super}}
  .kpi-pill.teal .kpi-val{color:${COLORS.berserkText}}
  .kpi-pill.green .kpi-val{color:${COLORS.ok}}
  .kpi-lbl{font-size:11px;font-weight:700;color:${COLORS.inkSub};white-space:nowrap}
  table.mini{width:100%;border-collapse:collapse;font-size:13px;background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:10px;overflow:hidden}
  table.mini th{background:#F3F4F6;padding:6px 6px;font-weight:800;font-size:12px;color:${COLORS.inkSub};text-align:center;border-bottom:1px solid ${COLORS.border}}
  table.mini th:first-child{text-align:left;padding-left:10px}
  table.mini td{padding:6px 6px;text-align:center;font-family:${FONT_MONO};font-weight:700;color:${COLORS.ink};border-bottom:1px solid #F3F4F6}
  table.mini tr:last-child td{border-bottom:0}
  table.mini td:first-child{text-align:left;padding-left:10px;font-family:${FONT_SANS};font-weight:800}
  .win-s{background:${COLORS.singleSoft};color:${COLORS.singleText}!important;font-weight:900!important}
  .win-n{background:${COLORS.nativeSoft};color:${COLORS.nativeText}!important;font-weight:900!important}
  .win-u{background:${COLORS.superSoft};color:${COLORS.superText}!important;font-weight:900!important}
  .win-b{background:${COLORS.berserkSoft};color:${COLORS.berserkText}!important;font-weight:900!important}
  .sub-note{display:block;font-size:10.5px;font-weight:700;color:${COLORS.inkMute};margin-top:1px}
  .stack-rows{display:flex;flex-direction:column;gap:8px}
  .s-row{display:flex;flex-direction:column;gap:3px}
  .s-top{display:flex;align-items:center;justify-content:space-between;font-size:13px;font-weight:800;white-space:nowrap}
  .s-lbl{display:inline-flex;align-items:center;gap:6px}
  .s-nums{font-family:${FONT_MONO};font-size:12.5px}
  .s-track{height:21px;border-radius:6px;overflow:hidden;display:flex;background:#F3F4F6;border:1px solid ${COLORS.border}}
  .s-prod{display:flex;align-items:center;justify-content:center;font-family:${FONT_MONO};font-size:11.5px;font-weight:800;color:#FFFFFF}
  .s-coord{display:flex;align-items:center;justify-content:center;font-family:${FONT_MONO};font-size:11.5px;font-weight:800;background:${COLORS.coordTax};color:${COLORS.coordText}}
  .b12-strip{background:${COLORS.berserkSoft};border:1.5px solid ${COLORS.berserkBorder};border-radius:8px;padding:5px 10px;font-size:12.5px;font-weight:800;color:${COLORS.berserkText};display:flex;align-items:center;justify-content:space-between;white-space:nowrap}
  .d3-split{display:grid;grid-template-columns:1.22fr 0.78fr;gap:10px;align-items:stretch}
  .d3-box{background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:10px;padding:8px 11px;display:flex;flex-direction:column;justify-content:space-between;gap:5px}
  .d3-sub{font-size:12px;font-weight:800;color:${COLORS.inkSub};border-bottom:1px solid #F3F4F6;padding-bottom:4px;white-space:nowrap}
  .d3-row{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:12.5px;font-weight:700;white-space:nowrap}
  .d3-k{color:${COLORS.inkSub}}
  .d3-v{font-family:${FONT_MONO};color:${COLORS.ink};font-weight:800}
  .d3-delta{font-family:${FONT_MONO};font-size:11px;font-weight:900;color:${COLORS.okText};background:${COLORS.okSoft};padding:1px 6px;border-radius:999px;margin-left:5px}
  .d3-3way{display:flex;flex-direction:column;gap:5px}
  .d3-trow{display:flex;align-items:center;justify-content:space-between;padding:5px 8px;border-radius:7px;font-size:12px;font-weight:800;white-space:nowrap}
  .t-s{background:${COLORS.singleSoft};color:${COLORS.singleText}}
  .t-n{background:${COLORS.nativeSoft};color:${COLORS.nativeText}}
  .t-u{background:${COLORS.okSoft};color:${COLORS.okText};border:1px solid ${COLORS.okBorder}}
  .b-rows{display:flex;flex-direction:column;gap:7px}
  .b-row{display:flex;flex-direction:column;gap:3px}
  .b-top{display:flex;align-items:center;justify-content:space-between;font-size:13px;font-weight:800;white-space:nowrap}
  .b-track{height:21px;background:#EEF2F6;border-radius:6px;overflow:hidden;display:flex;align-items:center}
  .b-fill{height:100%;border-radius:6px;display:flex;align-items:center;padding-left:8px;font-family:${FONT_MONO};font-size:12px;font-weight:800;color:#FFFFFF;white-space:nowrap}
  .b-out{font-family:${FONT_MONO};font-size:12px;font-weight:800;color:${COLORS.ink};margin-left:8px;white-space:nowrap}
  .audit-note{background:${COLORS.superSoft};border:1.5px solid #BFDBFE;border-radius:8px;padding:6px 10px;font-size:12px;font-weight:700;color:${COLORS.superText};line-height:1.32}
  .card-foot{font-size:12px;font-weight:700;color:${COLORS.inkSub};background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:8px;padding:5px 10px;display:flex;align-items:center;justify-content:space-between;gap:8px;white-space:nowrap}
  .card-foot strong{color:${COLORS.ink}}
  </style></head><body>
  <div class="frame">
    <div class="header">
      <div class="h-left">
        <div class="kicker-row">
          <span class="kicker">SUPERSWARM-BENCH v1</span>
          <span class="meta-tag">Pinned ${esc(d12.model)}</span>
          <span class="meta-tag">Zero Simulated Data · Incl. L-12 Berserk 12w</span>
        </div>
        <h1>4-Dimension Empirical Scorecard: Single vs Native /swarm vs SuperSwarm</h1>
        <div class="sub">Controlled S-2 / M-6 / L-12 trials (incl. 12w pipelined Berserk), 5-case rework A/B, 30/30 fault injection &amp; n=${totalRuns} production corpus</div>
      </div>
      ${legendHtml(true)}
    </div>

    <div class="grid-2x2">
      <!-- DIM 1: CROSSOVER + BERSERK 12W -->
      <div class="card">
        <div class="c-head">
          <div class="c-title-wrap">
            <span class="dim-badge">Dimension 1 · Speedup Crossover</span>
            <div class="c-title">Wall-Clock E2E Time (S-2 / M-6 / L-12 + Berserk 12w)</div>
          </div>
          <div class="kpi-pill teal">
            <span class="kpi-val">${fmt(b12.speedup_vs_single, 2)}×</span>
            <span class="kpi-lbl">L-12 Berserk 12w (${fmt(b12.wall_clock_sec)}s)</span>
          </div>
        </div>
        <table class="mini">
          <thead>
            <tr>
              <th>Scale</th>
              <th style="color:${COLORS.singleText}">Single (1w)</th>
              <th style="color:${COLORS.nativeText}">Native (unguarded)</th>
              <th style="color:${COLORS.superText}">SuperSwarm 6w</th>
              <th style="color:${COLORS.berserkText}">Berserk 12w</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>S-2 <span class="sub-note">2 mods</span></td>
              <td class="win-s">${fmt(s2.arm_a_single.wall_clock_sec)}s ★<span class="sub-note">1.00×</span></td>
              <td>${fmt(s2.arm_b_native_swarm.wall_clock_sec)}s<span class="sub-note">0.83× · 2w</span></td>
              <td>${fmt(s2.arm_c_superswarm.wall_clock_sec)}s<span class="sub-note">0.60× · guarded</span></td>
              <td style="color:${COLORS.inkMute}">—<span class="sub-note">use Single</span></td>
            </tr>
            <tr>
              <td>M-6 <span class="sub-note">6 mods</span></td>
              <td>${fmt(m6.arm_a_single.wall_clock_sec)}s<span class="sub-note">1.00×</span></td>
              <td class="win-n">${fmt(m6.arm_b_native_swarm.wall_clock_sec)}s ★<span class="sub-note">1.03× · 3w</span></td>
              <td>${fmt(m6.arm_c_superswarm.wall_clock_sec)}s<span class="sub-note">266s+25s ver</span></td>
              <td style="color:${COLORS.inkMute}">—<span class="sub-note">inflection</span></td>
            </tr>
            <tr>
              <td>L-12 <span class="sub-note">12 mods</span></td>
              <td>${fmt(l12.arm_a_single.wall_clock_sec)}s<span class="sub-note">1.00×</span></td>
              <td class="win-n">${fmt(l12.arm_b_native_swarm.wall_clock_sec)}s<span class="sub-note">1.40× no gate</span></td>
              <td class="win-u">${fmt(l12.arm_c_superswarm.wall_clock_sec)}s<span class="sub-note">1.08× · 6wt+ver</span></td>
              <td class="win-b">${fmt(b12.wall_clock_sec)}s ★<span class="sub-note">1.35× · 237s build</span></td>
            </tr>
          </tbody>
        </table>
        <div class="card-foot">
          <span><strong>Berserk 12w:</strong> 12 coders <strong>${fmt(b12.last_coder_done_sec)}s</strong> (-43.8s vs Native) · E2E w/ 2 verifiers <strong>${fmt(b12.wall_clock_sec)}s</strong> (-19.9% vs 6w)</span>
        </div>
      </div>

      <!-- DIM 2: CONTROLLED L-12 TAX + STRESS -->
      <div class="card">
        <div class="c-head">
          <div class="c-title-wrap">
            <span class="dim-badge">Dimension 2 · Apples-to-Apples L-12 Quality &amp; Stress</span>
            <div class="c-title">Controlled L-12 Tool Split &amp; 6-Way Conflict Stress</div>
          </div>
          <div class="kpi-pill green">
            <span class="kpi-val">-${fmt(coordDeltaPp)} pp</span>
            <span class="kpi-lbl">L-12 coord tax vs Native</span>
          </div>
        </div>
        <div class="stack-rows">
          <div class="s-row">
            <div class="s-top">
              <span class="s-lbl"><span class="leg-dot dot-s"></span>Single Agent (1w serial)</span>
              <span class="s-nums">${fmt(l12SingleProd)}% prod · ${fmt(l12SingleCoord)}% coord · GP ${fmt(abL12.arm_a_single.effective_work_goodput_pct)}%</span>
            </div>
            <div class="s-track">
              <div class="s-prod" style="width:${l12SingleProd}%;background:${COLORS.singleFill}">${fmt(l12SingleProd)}% Productive</div>
              <div class="s-coord" style="width:${l12SingleCoord}%">${fmt(l12SingleCoord)}%</div>
            </div>
          </div>
          <div class="s-row">
            <div class="s-top">
              <span class="s-lbl"><span class="leg-dot dot-n"></span>Native /swarm (6w shared tree)</span>
              <span class="s-nums">${fmt(l12NativeProd)}% prod · <span style="color:${COLORS.coordText}">${fmt(l12NativeCoord)}% coord</span> · GP ${fmt(abL12.arm_b_native_swarm.effective_work_goodput_pct)}%</span>
            </div>
            <div class="s-track">
              <div class="s-prod" style="width:${l12NativeProd}%;background:${COLORS.nativeFill}">${fmt(l12NativeProd)}% Prod</div>
              <div class="s-coord" style="width:${l12NativeCoord}%">${fmt(l12NativeCoord)}% Coord Tax</div>
            </div>
          </div>
          <div class="s-row">
            <div class="s-top">
              <span class="s-lbl"><span class="leg-dot dot-u"></span>SuperSwarm 6w (6 worktrees + Verifier)</span>
              <span class="s-nums">${fmt(l12SuperProd)}% prod · ${fmt(l12SuperCoord)}% coord · <strong style="color:${COLORS.ok}">GP ${fmt(abL12.arm_c_superswarm.effective_work_goodput_pct)}% ★</strong></span>
            </div>
            <div class="s-track">
              <div class="s-prod" style="width:${l12SuperProd}%;background:${COLORS.superFill}">${fmt(l12SuperProd)}% Productive</div>
              <div class="s-coord" style="width:${l12SuperCoord}%">${fmt(l12SuperCoord)}%</div>
            </div>
          </div>
        </div>
        <div class="b12-strip">
          <span>⚡ Berserk 12w: GP <strong>${fmt(b12.telemetry.effective_work_goodput_pct)}%</strong> · <strong>${fmt(abL12.arm_c_superswarm_berserk_12w.effective_output_tokens_per_min / 1000, 1)}k tok/m</strong> · 100% sleep</span>
          <span>Stress: <strong>1.87×</strong> (${fmt(stress.superswarm_guarded.build_and_merge_sec)}s vs ${fmt(stress.unguarded_shared_tree.wall_clock_sec)}s)</span>
        </div>
      </div>

      <!-- DIM 3: REWORK + RESILIENCE -->
      <div class="card">
        <div class="c-head">
          <div class="c-title-wrap">
            <span class="dim-badge">Dimension 3 · Rework Convergence &amp; Fault Resilience</span>
            <div class="c-title">context-pack A/B (5 Cases) &amp; 30/30 Fault Survival</div>
          </div>
          <div class="kpi-pill green">
            <span class="kpi-val">${r3b.total_survived_or_detected}/${r3b.total_trials}</span>
            <span class="kpi-lbl">${fmt(r3b.overall_survival_detection_pct, 0)}% fault survival</span>
          </div>
        </div>
        <div class="d3-split">
          <div class="d3-box">
            <div class="d3-sub">Dim 3A · Rework A/B (OFF vs SuperSwarm context-pack ON)</div>
            <div class="d3-row"><span class="d3-k">Inspect [STALE] First (Drift Caught)</span><span class="d3-v">${r3aOff.read_stale_helper_first_count}/5 → ${r3aOn.read_stale_helper_first_count}/5<span class="d3-delta">100%</span></span></div>
            <div class="d3-row"><span class="d3-k">Pre-Edit Exploration Calls</span><span class="d3-v">${fmt(r3aOff.mean_pre_first_edit_tool_calls, 2)} → ${fmt(r3aOn.mean_pre_first_edit_tool_calls, 2)}<span class="d3-delta">-${fmt(r3aDelta.pre_first_edit_reduction_pct)}%</span></span></div>
            <div class="d3-row"><span class="d3-k">Rework Output Tokens</span><span class="d3-v">${fmtInt(r3aOff.mean_output_tokens)} → ${fmtInt(r3aOn.mean_output_tokens)}<span class="d3-delta">-${fmt(r3aDelta.output_tokens_reduction_pct)}%</span></span></div>
            <div class="d3-row"><span class="d3-k">Mean Wall-Clock Latency</span><span class="d3-v">${fmt(r3aOff.mean_wall_clock_sec)}s → ${fmt(r3aOn.mean_wall_clock_sec)}s<span class="d3-delta">-${fmt(r3aDelta.wall_clock_reduction_pct)}%</span></span></div>
          </div>
          <div class="d3-box">
            <div class="d3-sub">Dim 3B · 3-Way Fault Guardrails</div>
            <div class="d3-3way">
              <div class="d3-trow t-s"><span>Single Agent</span><span>0/6 auto</span></div>
              <div class="d3-trow t-n"><span>Native /swarm</span><span>0/6 SHA</span></div>
              <div class="d3-trow t-u"><span>SuperSwarm</span><span>30/30 (100%)</span></div>
            </div>
            <div style="font-size:11px;font-weight:700;color:${COLORS.inkMute}">F1–F6 median: 164–784 ms</div>
          </div>
        </div>
        <div class="card-foot">
          <span><strong>3A note:</strong> Both 5/5 Pass@1 on 2-mod fixtures; ON dropped pre-edit fails 5→0 &amp; cut tools -${fmt(r3aDelta.tool_calls_total_reduction_pct)}%.</span>
        </div>
      </div>

      <!-- DIM 4: NET BURST THROUGHPUT + ANTI-FLUFF FOOTNOTE (NO HETEROGENEOUS PROD% COMPARISON!) -->
      <div class="card">
        <div class="c-head">
          <div class="c-title-wrap">
            <span class="dim-badge">Dimension 4 · Net Effective Burst Throughput (n=${totalRuns})</span>
            <div class="c-title">Real Production Burst Output (Chatter Already Stripped)</div>
          </div>
          <div class="kpi-pill blue">
            <span class="kpi-val">${fmt(cmp.effective_output_throughput_vs_solo.superswarm_fleet_x, 2)}×</span>
            <span class="kpi-lbl">Solo (${fmt(cmp.effective_output_throughput_vs_solo.fleet_vs_native_x, 2)}× Native)</span>
          </div>
        </div>
        <div class="b-rows">
          <div class="b-row">
            <div class="b-top">
              <span class="s-lbl"><span class="leg-dot dot-s"></span>Single Agent (n=${solo.sample_size} runs)</span>
              <span class="s-nums">${fmt(solo.median_metrics.productive_tool_calls_per_min, 2)} prod calls/min · Sleep ${fmt(solo.sleep_discipline.pooled_zero_token_sleep_coverage_pct)}%</span>
            </div>
            <div class="b-track">
              <div class="b-fill" style="width:${pctBurst(solo.median_metrics.effective_output_tokens_per_min)}%;background:${COLORS.singleFill}">1.00×</div>
              <span class="b-out">${fmtInt(solo.median_metrics.effective_output_tokens_per_min)} eff tok/min</span>
            </div>
          </div>
          <div class="b-row">
            <div class="b-top">
              <span class="s-lbl"><span class="leg-dot dot-n"></span>Native /swarm (n=${nat.sample_size} · ${nat.total_workers}w)</span>
              <span class="s-nums">${fmt(nat.median_metrics.productive_tool_calls_per_min, 2)} prod calls/min · Sleep ${fmt(nat.sleep_discipline.pooled_zero_token_sleep_coverage_pct)}% (${nat.sleep_discipline.shell_sleep_calls} shell sleeps)</span>
            </div>
            <div class="b-track">
              <div class="b-fill" style="width:${pctBurst(nat.median_metrics.effective_output_tokens_per_min)}%;background:${COLORS.nativeFill}">${fmt(cmp.effective_output_throughput_vs_solo.native_swarm_x, 2)}×</div>
              <span class="b-out">${fmtInt(nat.median_metrics.effective_output_tokens_per_min)} eff tok/min</span>
            </div>
          </div>
          <div class="b-row">
            <div class="b-top">
              <span class="s-lbl"><span class="leg-dot dot-u"></span>SuperSwarm Fleet (n=${sup.sample_size} · ${sup.total_workers}+${sup.total_meta_workers}w)</span>
              <span class="s-nums"><strong>${fmt(sup.median_metrics.productive_tool_calls_per_min, 2)} prod calls/min (${fmt(cmp.productive_tool_throughput_vs_solo.superswarm_fleet_x, 2)}×)</strong> · Sleep <strong>${fmt(sup.sleep_discipline.pooled_zero_token_sleep_coverage_pct)}%</strong></span>
            </div>
            <div class="b-track">
              <div class="b-fill" style="width:100%;background:${COLORS.superFill}">${fmt(cmp.effective_output_throughput_vs_solo.superswarm_fleet_x, 2)}× Solo · ${fmt(cmp.effective_output_throughput_vs_solo.fleet_vs_native_x, 2)}× Native · ${fmtInt(sup.median_metrics.effective_output_tokens_per_min)} eff tok/min</div>
            </div>
          </div>
        </div>
        <div class="audit-note">
          <strong>Anti-fluff audit:</strong> Net eff tok/min already deducts board chatter &amp; retries (median GP <strong>${fmt(sup.median_metrics.effective_work_goodput_pct)}%</strong>, L-12 controlled <strong>${fmt(abL12.arm_c_superswarm.effective_work_goodput_pct)}%</strong>) · <strong>${sup.sleep_discipline.shell_sleep_calls}</strong> vs ${nat.sleep_discipline.shell_sleep_calls} shell sleeps · @all <strong>${fmt(sup.board_discipline.at_all_spam_ratio_pct, 2)}%</strong> · pooled cache <strong>${fmt(sup.pooled_metrics.prompt_cache_hit_pct)}%</strong> (cold slice coord ${fmt(cmp.cold_start_slice_coord_cache_delta_vs_solo_pp)} pp).
        </div>
      </div>
    </div>

    <div class="footer">
      <span><strong>SuperSwarm-Bench v1</strong> · Fixtures, prompts, sanitized logs &amp; raw metrics open-sourced in <strong>benchmarks/superswarm-bench-v1/</strong></span>
      <span>Zero fabricated numbers · Pure-white publication chart</span>
    </div>
  </div></body></html>`;
}

// ───────────────────────── Chart 2: 3-Scale Crossover (w/ 4th L-12 Berserk 12w Bar) + Tool Split (1400×860) ─────────────────────────

function buildChart02Html(d12, d4) {
  const scales = ["S-2", "M-6", "L-12"];
  const labels = { "S-2": "S-2 (2 Modules)", "M-6": "M-6 (6 Modules)", "L-12": "L-12 (12 Modules)" };
  const abScales = d12.dim1_scaling_crossover.scales;
  const gpScales = d4.controlled_ab_goodput.by_scale;
  const stress = d12.dim2_conflict_stress;
  const b12 = abScales["L-12"].arms.arm_c_superswarm_berserk_12w;
  const abB12 = gpScales["L-12"].arm_c_superswarm_berserk_12w;

  const svgW = 650, svgH = 382;
  const padL = 52, padR = 12, padT = 36, padB = 50;
  const plotW = svgW - padL - padR;
  const plotH = svgH - padT - padB;
  const maxY = 440;
  const yOf = (v) => padT + plotH - (v / maxY) * plotH;

  let gridSvg = "";
  for (const tick of [0, 100, 200, 300, 400]) {
    const y = yOf(tick);
    gridSvg += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${svgW - padR}" y2="${y.toFixed(1)}" stroke="${tick === 0 ? "#9CA3AF" : "#E5E7EB"}" stroke-width="${tick === 0 ? 1.5 : 1}"/>`;
    gridSvg += `<text x="${padL - 8}" y="${(y + 4.5).toFixed(1)}" text-anchor="end" fill="${COLORS.inkMute}" font-family="${FONT_MONO}" font-size="12.5" font-weight="700">${tick}s</text>`;
  }

  let barsSvg = "";
  const centers = [padL + plotW * 0.16, padL + plotW * 0.47, padL + plotW * 0.81];
  const barW = 38;
  const gap = 7;

  const drawSolidBar = (x, val, fill, topTxt, subTxt, topColor = COLORS.ink) => {
    const y = yOf(val);
    const h = yOf(0) - y;
    barsSvg += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW}" height="${h.toFixed(1)}" rx="4" fill="${fill}"/>`;
    barsSvg += `<text x="${(x + barW / 2).toFixed(1)}" y="${(y - 19).toFixed(1)}" text-anchor="middle" fill="${topColor}" font-family="${FONT_MONO}" font-size="12" font-weight="800">${topTxt}</text>`;
    barsSvg += `<text x="${(x + barW / 2).toFixed(1)}" y="${(y - 5).toFixed(1)}" text-anchor="middle" fill="${COLORS.inkSub}" font-family="${FONT_MONO}" font-size="11" font-weight="700">${subTxt}</text>`;
  };

  const drawStackedBar = (x, total, lowerVal, lowerFill, upperFill, strokeCol, topTxt, subTxt, topColor) => {
    const yTot = yOf(total);
    const yLow = yOf(lowerVal);
    const hLow = yOf(0) - yLow;
    const hUp = Math.max(4, yLow - yTot);
    barsSvg += `<rect x="${x.toFixed(1)}" y="${yLow.toFixed(1)}" width="${barW}" height="${hLow.toFixed(1)}" rx="4" fill="${lowerFill}"/>`;
    barsSvg += `<rect x="${x.toFixed(1)}" y="${yTot.toFixed(1)}" width="${barW}" height="${hUp.toFixed(1)}" rx="4" fill="${upperFill}" stroke="${strokeCol}" stroke-width="1"/>`;
    barsSvg += `<text x="${(x + barW / 2).toFixed(1)}" y="${(yTot - 19).toFixed(1)}" text-anchor="middle" fill="${topColor}" font-family="${FONT_MONO}" font-size="12" font-weight="900">${topTxt}</text>`;
    barsSvg += `<text x="${(x + barW / 2).toFixed(1)}" y="${(yTot - 5).toFixed(1)}" text-anchor="middle" fill="${topColor}" font-family="${FONT_MONO}" font-size="11" font-weight="800">${subTxt}</text>`;
    if (hLow >= 30) {
      barsSvg += `<text x="${(x + barW / 2).toFixed(1)}" y="${(yLow + 17).toFixed(1)}" text-anchor="middle" fill="#FFFFFF" font-family="${FONT_MONO}" font-size="10.5" font-weight="800">${fmt(lowerVal, 0)}s</text>`;
    }
  };

  scales.forEach((sc, idx) => {
    const arms = abScales[sc].arms;
    const gx = centers[idx];
    const has4 = sc === "L-12" && Boolean(arms.arm_c_superswarm_berserk_12w);
    const gGap = has4 ? gap : 11;
    const totalW = has4 ? (barW * 4 + gGap * 3) : (barW * 3 + gGap * 2);
    const x0 = gx - totalW / 2;

    drawSolidBar(x0, arms.arm_a_single.wall_clock_sec, COLORS.singleFill, `${fmt(arms.arm_a_single.wall_clock_sec)}s`, "1.00×");
    drawSolidBar(x0 + (barW + gGap), arms.arm_b_native_swarm.wall_clock_sec, COLORS.nativeFill, `${fmt(arms.arm_b_native_swarm.wall_clock_sec)}s`, `${fmt(arms.arm_b_native_swarm.speedup_vs_single, 2)}×`);
    drawStackedBar(
      x0 + 2 * (barW + gGap),
      arms.arm_c_superswarm.wall_clock_sec,
      arms.arm_c_superswarm.coding_and_merge_sec,
      COLORS.superFill,
      COLORS.superVer,
      COLORS.superFill,
      `${fmt(arms.arm_c_superswarm.wall_clock_sec)}s`,
      `${fmt(arms.arm_c_superswarm.speedup_vs_single, 2)}×`,
      COLORS.superText,
    );
    if (has4) {
      drawStackedBar(
        x0 + 3 * (barW + gGap),
        b12.wall_clock_sec,
        b12.last_coder_done_sec,
        COLORS.berserkFill,
        COLORS.berserkVer,
        COLORS.berserkFill,
        `${fmt(b12.wall_clock_sec)}s`,
        `${fmt(b12.speedup_vs_single, 2)}× ★`,
        COLORS.berserkText,
      );
    }

    barsSvg += `<text x="${gx.toFixed(1)}" y="${(yOf(0) + 22).toFixed(1)}" text-anchor="middle" fill="${COLORS.ink}" font-family="${FONT_SANS}" font-size="14" font-weight="900">${labels[sc]}</text>`;
    const hint = sc === "S-2" ? "Solo wins (spawn tax)" : sc === "M-6" ? "6w build 266s < Solo 268s" : "12w Berserk 291.6s (237s build)";
    const hintCol = sc === "L-12" ? COLORS.berserkText : COLORS.inkMute;
    barsSvg += `<text x="${gx.toFixed(1)}" y="${(yOf(0) + 40).toFixed(1)}" text-anchor="middle" fill="${hintCol}" font-family="${FONT_SANS}" font-size="11.5" font-weight="800">${hint}</text>`;
  });

  const splitGroupsHtml = scales.map((sc) => {
    const arms = abScales[sc].arms;
    const gps = gpScales[sc];
    const items = [
      { label: "Single Agent", dot: "dot-s", prod: arms.arm_a_single.telemetry.productive_tool_share_pct, coord: arms.arm_a_single.telemetry.coordination_tool_share_pct, fill: COLORS.singleFill, gp: gps.arm_a_single.effective_work_goodput_pct },
      { label: "Native /swarm", dot: "dot-n", prod: arms.arm_b_native_swarm.telemetry.productive_tool_share_pct, coord: arms.arm_b_native_swarm.telemetry.coordination_tool_share_pct, fill: COLORS.nativeFill, gp: gps.arm_b_native_swarm.effective_work_goodput_pct },
      { label: "SuperSwarm 6w", dot: "dot-u", prod: arms.arm_c_superswarm.telemetry.productive_tool_share_pct, coord: arms.arm_c_superswarm.telemetry.coordination_tool_share_pct, fill: COLORS.superFill, gp: gps.arm_c_superswarm.effective_work_goodput_pct },
    ];
    return `<div class="sp-group">
      <div class="sp-ghead">
        <span>${labels[sc]}</span>
        <span class="sp-gp">Goodput: Single ${fmt(items[0].gp)}% · Native ${fmt(items[1].gp)}% · <strong style="color:${COLORS.superText}">Super 6w ${fmt(items[2].gp)}%</strong></span>
      </div>
      ${items.map((it) => `
      <div class="sp-row">
        <span class="sp-name"><span class="leg-dot ${it.dot}"></span>${it.label}</span>
        <div class="sp-bar">
          <div class="sp-p" style="width:${it.prod}%;background:${it.fill}">${fmt(it.prod)}%</div>
          <div class="sp-c" style="width:${it.coord}%">${it.coord >= 10 ? fmt(it.coord) + "%" : ""}</div>
        </div>
      </div>`).join("")}
    </div>`;
  }).join("");

  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><style>
  ${sharedCss(1400, 860)}
  .main{flex:1;display:grid;grid-template-columns:1.06fr 0.94fr;gap:15px;min-height:0}
  .panel{background:${COLORS.card};border:1.5px solid ${COLORS.border};border-radius:15px;padding:14px 16px;display:flex;flex-direction:column;justify-content:space-between;gap:9px;min-height:0;overflow:hidden}
  .p-head{display:flex;align-items:center;justify-content:space-between;gap:8px}
  .p-title{font-size:17px;font-weight:900;color:${COLORS.ink};white-space:nowrap}
  .p-pill{font-family:${FONT_MONO};font-size:11.5px;font-weight:800;padding:4px 9px;border-radius:999px;background:${COLORS.bg};border:1px solid ${COLORS.border};color:${COLORS.inkSub};white-space:nowrap}
  .p-pill.hi{background:${COLORS.okSoft};border-color:${COLORS.okBorder};color:${COLORS.okText}}
  .svg-box{background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:11px;padding:6px 6px 6px;display:flex;flex-direction:column;align-items:center;justify-content:center;flex:1}
  .sub-leg{display:flex;align-items:center;gap:12px;font-size:11.5px;font-weight:700;color:${COLORS.inkSub};padding-top:4px;white-space:nowrap}
  .sub-leg span{display:inline-flex;align-items:center;gap:5px}
  .sp-wrap{display:flex;flex-direction:column;gap:10px;flex:1;justify-content:center}
  .sp-group{background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:10px;padding:9px 12px;display:flex;flex-direction:column;gap:6px}
  .sp-ghead{display:flex;align-items:center;justify-content:space-between;font-size:12.5px;font-weight:900;color:${COLORS.ink}}
  .sp-gp{font-family:${FONT_MONO};font-size:11.5px;font-weight:700;color:${COLORS.inkMute}}
  .sp-row{display:flex;align-items:center;gap:8px}
  .sp-name{width:126px;font-size:12px;font-weight:800;color:${COLORS.ink};display:inline-flex;align-items:center;gap:6px;flex-shrink:0}
  .sp-bar{flex:1;height:18px;border-radius:5px;overflow:hidden;display:flex;background:#F3F4F6;border:1px solid ${COLORS.border}}
  .sp-p{display:flex;align-items:center;justify-content:center;font-family:${FONT_MONO};font-size:11px;font-weight:800;color:#FFFFFF}
  .sp-c{display:flex;align-items:center;justify-content:center;font-family:${FONT_MONO};font-size:11px;font-weight:800;background:${COLORS.coordTax};color:${COLORS.coordText}}
  .b12-box{background:${COLORS.berserkSoft};border:1.5px solid ${COLORS.berserkBorder};border-radius:9px;padding:7px 11px;font-size:12px;font-weight:800;color:${COLORS.berserkText};display:flex;align-items:center;justify-content:space-between;white-space:nowrap}
  .stress-note{background:${COLORS.superSoft};border:1.5px solid #BFDBFE;border-radius:9px;padding:6px 11px;font-size:12px;font-weight:700;color:${COLORS.superText};display:flex;align-items:center;justify-content:space-between;white-space:nowrap}
  .guide-bar{display:grid;grid-template-columns:repeat(3,1fr);gap:13px;flex-shrink:0}
  .g-card{border-radius:11px;padding:8px 12px;border:1.5px solid ${COLORS.border};display:flex;flex-direction:column;gap:2px}
  .g-s{background:${COLORS.singleSoft}}
  .g-n{background:${COLORS.nativeSoft};border-color:#FDE68A}
  .g-u{background:${COLORS.berserkSoft};border-color:${COLORS.berserkBorder}}
  .g-h{font-size:13px;font-weight:900}
  .g-s .g-h{color:${COLORS.singleText}}
  .g-n .g-h{color:${COLORS.nativeText}}
  .g-u .g-h{color:${COLORS.berserkText}}
  .g-b{font-size:12px;font-weight:700;color:${COLORS.inkSub};line-height:1.28}
  </style></head><body>
  <div class="frame">
    <div class="header">
      <div class="h-left">
        <div class="kicker-row">
          <span class="kicker">DIMENSIONS 1 &amp; 2</span>
          <span class="meta-tag">3-Scale Crossover + L-12 Berserk 12w</span>
          <span class="meta-tag">100% Pass@1 · 0 Merge Conflicts</span>
        </div>
        <h1>Speedup Crossover, Berserk 12w Pipelining &amp; Coordination Tax Split</h1>
        <div class="sub">Stopwatch includes worktree prep (0.66s), build, SHA-256 off_limits check, cold-start verification &amp; E2E integration exit 0</div>
      </div>
      ${legendHtml(true, `<span class="leg-sep"></span><span class="leg-item"><span class="leg-dot dot-c"></span>Coord Tax</span>`)}
    </div>

    <div class="main">
      <div class="panel">
        <div class="p-head">
          <div class="p-title">Wall-Clock Time to E2E Green (Lower is Faster)</div>
          <span class="p-pill">Exact Stopwatch Seconds</span>
        </div>
        <div class="svg-box">
          <svg width="${svgW}" height="${svgH}" viewBox="0 0 ${svgW} ${svgH}">
            ${gridSvg}
            ${barsSvg}
          </svg>
          <div class="sub-leg">
            <span><span class="leg-dot dot-u"></span>6w Build + <span class="leg-dot dot-v"></span>Verifier</span>
            <span><span class="leg-dot dot-b"></span>12w Coders (${fmt(b12.last_coder_done_sec, 0)}s) + <span class="leg-dot" style="background:${COLORS.berserkVer};border:1px solid ${COLORS.berserkFill}"></span>Pipelined Ver+Merge (${fmt(b12.wall_clock_sec - b12.last_coder_done_sec, 0)}s)</span>
          </div>
        </div>
      </div>

      <div class="panel">
        <div class="p-head">
          <div class="p-title">Controlled Prod vs Coord Tool Share</div>
          <span class="p-pill hi">L-12 6w Tax: -38.3 pp (10.1% vs 48.4%)</span>
        </div>
        <div class="sp-wrap">${splitGroupsHtml}</div>
        <div class="b12-box">
          <span><strong>L-12 Berserk 12w:</strong> <strong>${fmt(abB12.effective_output_tokens_per_min / 1000, 1)}k eff tok/m</strong> (${fmt(abB12.effective_output_tokens_per_min / gpScales["L-12"].arm_a_single.effective_output_tokens_per_min, 2)}× Solo) · GP <strong>${fmt(abB12.effective_work_goodput_pct)}%</strong></span>
          <span>100% sleep · +2.9% tok vs 6w</span>
        </div>
        <div class="stress-note">
          <span><strong>Dim 2 Stress (6w):</strong> ${fmt(stress.superswarm_guarded.build_and_merge_sec)}s vs ${fmt(stress.unguarded_shared_tree.wall_clock_sec)}s (<strong>${fmt(stress.unguarded_shared_tree.wall_clock_sec / stress.superswarm_guarded.build_and_merge_sec, 2)}×</strong> build+merge)</span>
          <span>Prod: <strong>${fmt(stress.superswarm_guarded.telemetry.productive_tool_share_pct)}%</strong> vs ${fmt(stress.unguarded_shared_tree.telemetry.productive_tool_share_pct)}%</span>
        </div>
      </div>
    </div>

    <div class="guide-bar">
      <div class="g-card g-s">
        <div class="g-h">Single Agent (1–3 Modules)</div>
        <div class="g-b">Fastest on small tasks (S-2: 107.6s) and thriftiest total tokens (5.3k out/mod).</div>
      </div>
      <div class="g-card g-n">
        <div class="g-h">Native /swarm (Medium Unguarded)</div>
        <div class="g-b">Fast unguarded shared tree (L-12: 281.0s), but pays 48.4% coord tax with 0/6 SHA or fault guardrails.</div>
      </div>
      <div class="g-card g-u">
        <div class="g-h">SuperSwarm 6w / Berserk 12w (≥6 Mods or 24h Burn)</div>
        <div class="g-b">Berserk 12w hits 291.6s (1.35× Solo, 41.8k eff tok/m) WITH 12 worktrees, SHA-256 gate &amp; 2 pipelined cold verifiers.</div>
      </div>
    </div>
  </div></body></html>`;
}

// ───────────────────────── Chart 3: Dim 3 Rework + Resilience + Dim 4 SSOT Audit Appendix (1400×860) ─────────────────────────

function buildChart03Html(d12, d3, d4) {
  const r3aOff = d3.dim3a_rework_convergence.summary.context_pack_off;
  const r3aOn = d3.dim3a_rework_convergence.summary.context_pack_on;
  const r3aDelta = d3.dim3a_rework_convergence.summary.delta;
  const r3b = d3.dim3b_fault_injection;

  const solo = d4.cohorts.solo_single_agent_coding;
  const nat = d4.cohorts.native_single_session_swarm;
  const sup = d4.cohorts.superswarm_multi_session_fleet;
  const totalRuns = solo.sample_size + nat.sample_size + sup.sample_size;
  const cmp = d4.cross_cohort_comparisons;
  const abL12 = d4.controlled_ab_goodput.by_scale["L-12"];

  const faultShort = [
    { id: "F1", label: "429 Quota Wall → Worker Hot-Swap" },
    { id: "F2", label: "429 Wall → Bench Subject Lock" },
    { id: "F3", label: "Off-Limits 1B Tamper → Reject" },
    { id: "F4", label: "Rework Loop R4 → Circuit Breaker" },
    { id: "F5", label: "Stale SHA + Dead-End + Redact" },
    { id: "F6", label: "Parent auto-heal Dual Routing" },
  ];

  const faultRowsHtml = r3b.scenarios.map((sc, i) => {
    const meta = faultShort[i] || { id: sc.fault_id.slice(0, 2), label: sc.name };
    const latPct = Math.min(100, Math.max(18, Math.round((sc.median_latency_ms / 850) * 100)));
    return `<div class="f-row">
      <div class="f-top">
        <span class="f-name"><span class="f-id">${meta.id}</span>${esc(meta.label)}</span>
        <span class="f-pass">${sc.survived_or_detected}/${sc.trials} PASS</span>
      </div>
      <div class="f-bar-row">
        <div class="f-track"><div class="f-fill" style="width:${latPct}%"></div></div>
        <span class="f-ms">${fmt(sc.median_latency_ms, 1)} ms</span>
      </div>
    </div>`;
  }).join("");

  const maxBurst = sup.median_metrics.effective_output_tokens_per_min;
  const bPct = (v) => Math.max(10, Math.round((v / maxBurst) * 100));

  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><style>
  ${sharedCss(1400, 860)}
  .cols{flex:1;display:grid;grid-template-columns:1fr 0.96fr 1.16fr;gap:15px;min-height:0}
  .col{background:${COLORS.card};border:1.5px solid ${COLORS.border};border-radius:15px;padding:15px 17px;display:flex;flex-direction:column;justify-content:space-between;gap:9px;min-height:0}
  .c-top{display:flex;flex-direction:column;gap:3px}
  .c-k{font-family:${FONT_MONO};font-size:11.5px;font-weight:800;color:${COLORS.inkSub};text-transform:uppercase;letter-spacing:0.04em}
  .c-h{font-size:18px;font-weight:900;color:${COLORS.ink};line-height:1.2}
  .c-badge-row{display:flex;align-items:center;gap:8px;margin-top:4px}
  .pill-ok{font-family:${FONT_MONO};font-size:12px;font-weight:800;color:${COLORS.okText};background:${COLORS.okSoft};border:1px solid ${COLORS.okBorder};padding:3px 9px;border-radius:999px}
  .pill-blue{font-family:${FONT_MONO};font-size:12px;font-weight:800;color:${COLORS.superText};background:${COLORS.superSoft};border:1px solid #BFDBFE;padding:3px 9px;border-radius:999px}
  .rw-list{display:flex;flex-direction:column;gap:10px}
  .rw-card{background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:10px;padding:9px 11px;display:flex;flex-direction:column;gap:5px}
  .rw-head{display:flex;align-items:center;justify-content:space-between;font-size:13px;font-weight:800;color:${COLORS.ink}}
  .rw-delta{font-family:${FONT_MONO};font-size:12px;font-weight:900;color:${COLORS.okText};background:${COLORS.okSoft};padding:2px 8px;border-radius:999px;white-space:nowrap}
  .rw-pair{display:flex;flex-direction:column;gap:4px}
  .rw-line{display:flex;align-items:center;gap:8px}
  .rw-tag{width:34px;font-family:${FONT_MONO};font-size:11.5px;font-weight:800;color:${COLORS.inkSub}}
  .rw-track{flex:1;height:15px;background:#F3F4F6;border-radius:5px;overflow:hidden}
  .rw-bar-off{height:100%;background:${COLORS.singleFill};border-radius:5px}
  .rw-bar-on{height:100%;background:${COLORS.superFill};border-radius:5px}
  .rw-val{width:82px;text-align:right;font-family:${FONT_MONO};font-size:12px;font-weight:800;color:${COLORS.ink};white-space:nowrap}
  .f-list{display:flex;flex-direction:column;gap:8px}
  .f-row{background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:10px;padding:7px 10px;display:flex;flex-direction:column;gap:5px}
  .f-top{display:flex;align-items:center;justify-content:space-between;font-size:12px;font-weight:800;color:${COLORS.ink}}
  .f-name{display:inline-flex;align-items:center;gap:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .f-id{font-family:${FONT_MONO};font-size:11px;font-weight:900;background:${COLORS.ink};color:#FFFFFF;padding:1px 6px;border-radius:5px}
  .f-pass{font-family:${FONT_MONO};font-size:11px;font-weight:900;color:${COLORS.okText};background:${COLORS.okSoft};padding:1px 7px;border-radius:999px;flex-shrink:0}
  .f-bar-row{display:flex;align-items:center;gap:8px}
  .f-track{flex:1;height:9px;background:#EEF2F6;border-radius:999px;overflow:hidden}
  .f-fill{height:100%;background:${COLORS.ok};border-radius:999px}
  .f-ms{width:62px;text-align:right;font-family:${FONT_MONO};font-size:11.5px;font-weight:800;color:${COLORS.inkSub}}
  .burst-box{background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:10px;padding:9px 11px;display:flex;flex-direction:column;gap:7px}
  .b-sub{font-size:12px;font-weight:800;color:${COLORS.inkSub}}
  .b-item{display:flex;flex-direction:column;gap:3px}
  .b-itop{display:flex;justify-content:space-between;font-size:12.5px;font-weight:800}
  .b-tr{height:19px;background:#EEF2F6;border-radius:6px;overflow:hidden;display:flex;align-items:center}
  .b-fl{height:100%;border-radius:6px;display:flex;align-items:center;padding-left:8px;font-family:${FONT_MONO};font-size:11.5px;font-weight:800;color:#FFFFFF;white-space:nowrap}
  table.g3{width:100%;border-collapse:collapse;background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:10px;overflow:hidden;font-size:12px}
  table.g3 th{background:#F3F4F6;padding:6px 5px;font-weight:800;text-align:center;border-bottom:1px solid ${COLORS.border}}
  table.g3 th:first-child{text-align:left;padding-left:8px;color:${COLORS.inkSub}}
  table.g3 td{padding:6px 5px;text-align:center;font-family:${FONT_MONO};font-weight:700;color:${COLORS.ink};border-bottom:1px solid #F3F4F6}
  table.g3 tr:last-child td{border-bottom:0}
  table.g3 td:first-child{text-align:left;padding-left:8px;font-family:${FONT_SANS};font-weight:800;color:${COLORS.inkSub}}
  .hi-u{background:${COLORS.superSoft};color:${COLORS.superText}!important;font-weight:900!important}
  .warn-c{background:#FFF7ED;color:#C2410C!important;font-weight:900!important}
  .mini-note{font-size:11.5px;font-weight:700;color:${COLORS.inkMute};line-height:1.34}
  .honest-strip{background:#FFFBEB;border:1.5px solid #FDE68A;border-radius:11px;padding:9px 15px;font-size:13px;font-weight:700;color:#78350F;line-height:1.35}
  .honest-strip strong{color:#92400E;font-weight:900}
  </style></head><body>
  <div class="frame">
    <div class="header">
      <div class="h-left">
        <div class="kicker-row">
          <span class="kicker">DIMENSIONS 3 &amp; 4</span>
          <span class="meta-tag">Rework A/B · 30/30 Resilience · n=${totalRuns} Full SSOT Audit</span>
        </div>
        <h1>Rework Convergence, Fault Guardrails &amp; Full 3-Way Production Audit</h1>
        <div class="sub">What happens when handoffs drift, quotas hit 429, core files get tampered, and multi-session fleets run at full burst</div>
      </div>
      ${legendHtml(false)}
    </div>

    <div class="cols">
      <!-- PANEL A: DIM 3A -->
      <div class="col">
        <div class="c-top">
          <span class="c-k">Dim 3A · Stale-Handoff Rework A/B</span>
          <div class="c-h">context-pack OFF vs ON (5 Cases)</div>
          <div class="c-badge-row">
            <span class="pill-ok">5/5 Drift Caught First</span>
            <span class="pill-blue">0/5 Pre-Edit Fail Runs</span>
          </div>
        </div>
        <div class="rw-list">
          <div class="rw-card">
            <div class="rw-head"><span>Inspect [STALE] Helper First (Drift Caught)</span><span class="rw-delta">+100 pp</span></div>
            <div class="rw-pair">
              <div class="rw-line"><span class="rw-tag">OFF</span><div class="rw-track"><div class="rw-bar-off" style="width:3%"></div></div><span class="rw-val">0/5 (0%)</span></div>
              <div class="rw-line"><span class="rw-tag" style="color:${COLORS.superText}">ON</span><div class="rw-track"><div class="rw-bar-on" style="width:100%"></div></div><span class="rw-val" style="color:${COLORS.superText}">5/5 (100%)</span></div>
            </div>
          </div>
          <div class="rw-card">
            <div class="rw-head"><span>Pre-First-Edit Exploration Calls</span><span class="rw-delta">-${fmt(r3aDelta.pre_first_edit_reduction_pct)}%</span></div>
            <div class="rw-pair">
              <div class="rw-line"><span class="rw-tag">OFF</span><div class="rw-track"><div class="rw-bar-off" style="width:100%"></div></div><span class="rw-val">${fmt(r3aOff.mean_pre_first_edit_tool_calls, 2)}</span></div>
              <div class="rw-line"><span class="rw-tag" style="color:${COLORS.superText}">ON</span><div class="rw-track"><div class="rw-bar-on" style="width:${Math.round((r3aOn.mean_pre_first_edit_tool_calls / r3aOff.mean_pre_first_edit_tool_calls) * 100)}%"></div></div><span class="rw-val" style="color:${COLORS.superText}">${fmt(r3aOn.mean_pre_first_edit_tool_calls, 2)}</span></div>
            </div>
          </div>
          <div class="rw-card">
            <div class="rw-head"><span>Mean Output / Reasoning Tokens</span><span class="rw-delta">-${fmt(r3aDelta.output_tokens_reduction_pct)}%</span></div>
            <div class="rw-pair">
              <div class="rw-line"><span class="rw-tag">OFF</span><div class="rw-track"><div class="rw-bar-off" style="width:100%"></div></div><span class="rw-val">${fmtInt(r3aOff.mean_output_tokens)}</span></div>
              <div class="rw-line"><span class="rw-tag" style="color:${COLORS.superText}">ON</span><div class="rw-track"><div class="rw-bar-on" style="width:${Math.round((r3aOn.mean_output_tokens / r3aOff.mean_output_tokens) * 100)}%"></div></div><span class="rw-val" style="color:${COLORS.superText}">${fmtInt(r3aOn.mean_output_tokens)}</span></div>
            </div>
          </div>
          <div class="rw-card">
            <div class="rw-head"><span>Mean Wall-Clock Latency</span><span class="rw-delta">-${fmt(r3aDelta.wall_clock_reduction_pct)}%</span></div>
            <div class="rw-pair">
              <div class="rw-line"><span class="rw-tag">OFF</span><div class="rw-track"><div class="rw-bar-off" style="width:100%"></div></div><span class="rw-val">${fmt(r3aOff.mean_wall_clock_sec)}s</span></div>
              <div class="rw-line"><span class="rw-tag" style="color:${COLORS.superText}">ON</span><div class="rw-track"><div class="rw-bar-on" style="width:${Math.round((r3aOn.mean_wall_clock_sec / r3aOff.mean_wall_clock_sec) * 100)}%"></div></div><span class="rw-val" style="color:${COLORS.superText}">${fmt(r3aOn.mean_wall_clock_sec)}s</span></div>
            </div>
          </div>
        </div>
        <div class="mini-note">Honest note: Both arms hit 5/5 Pass@1 on 2-mod fixtures; ON caught drifted helpers on Turn 1, eliminated 5/5 pre-edit fail runs &amp; cut total tools -${fmt(r3aDelta.tool_calls_total_reduction_pct)}%.</div>
      </div>

      <!-- PANEL B: DIM 3B -->
      <div class="col">
        <div class="c-top">
          <span class="c-k">Dim 3B · Deterministic Fault Injection</span>
          <div class="c-h">6 Fault Classes × 5 Trials = ${r3b.total_survived_or_detected}/${r3b.total_trials}</div>
          <div class="c-badge-row">
            <span class="pill-ok">100.0% Survival / Detection</span>
            <span class="pill-blue">Sub-Second Gates</span>
          </div>
        </div>
        <div class="f-list">${faultRowsHtml}</div>
        <div class="mini-note">3-way comparison: <strong>Single Agent (0/6)</strong> &amp; <strong>Native /swarm (0/6)</strong> lack automated SHA gates, rework circuit breakers &amp; 429 routing; <strong>SuperSwarm enforces 6/6</strong>.</div>
      </div>

      <!-- PANEL C: DIM 4 FULL SSOT AUDIT -->
      <div class="col">
        <div class="c-top">
          <span class="c-k">Dim 4 · Production Corpus Audit (n=${totalRuns})</span>
          <div class="c-h">Net Burst Output &amp; SSOT Telemetry</div>
          <div class="c-badge-row">
            <span class="pill-blue">${fmt(cmp.effective_output_throughput_vs_solo.superswarm_fleet_x, 2)}× Solo Net Burst</span>
            <span class="pill-ok">${fmt(cmp.effective_output_throughput_vs_solo.fleet_vs_native_x, 2)}× Native</span>
          </div>
        </div>
        <div class="burst-box">
          <div class="b-sub">Median Net Effective Output (eff_tok / min, chatter stripped)</div>
          <div class="b-item">
            <div class="b-itop"><span>Single Agent (n=${solo.sample_size})</span><span>${fmtInt(solo.median_metrics.effective_output_tokens_per_min)} tok/m</span></div>
            <div class="b-tr"><div class="b-fl" style="width:${bPct(solo.median_metrics.effective_output_tokens_per_min)}%;background:${COLORS.singleFill}">1.0×</div></div>
          </div>
          <div class="b-item">
            <div class="b-itop"><span>Native /swarm (n=${nat.sample_size})</span><span>${fmtInt(nat.median_metrics.effective_output_tokens_per_min)} tok/m</span></div>
            <div class="b-tr"><div class="b-fl" style="width:${bPct(nat.median_metrics.effective_output_tokens_per_min)}%;background:${COLORS.nativeFill}">${fmt(cmp.effective_output_throughput_vs_solo.native_swarm_x, 2)}×</div></div>
          </div>
          <div class="b-item">
            <div class="b-itop"><span style="color:${COLORS.superText}">SuperSwarm Fleet (n=${sup.sample_size})</span><span style="color:${COLORS.superText}">${fmtInt(sup.median_metrics.effective_output_tokens_per_min)} tok/m</span></div>
            <div class="b-tr"><div class="b-fl" style="width:100%;background:${COLORS.superFill}">${fmt(cmp.effective_output_throughput_vs_solo.superswarm_fleet_x, 2)}× Solo · ${fmt(cmp.effective_output_throughput_vs_solo.fleet_vs_native_x, 2)}× Native</div></div>
          </div>
        </div>
        <table class="g3">
          <thead>
            <tr>
              <th>SSOT Audit Metric</th>
              <th style="color:${COLORS.singleText}">Single</th>
              <th style="color:${COLORS.nativeText}">Native</th>
              <th style="color:${COLORS.superText}">SuperSwarm</th>
            </tr>
          </thead>
          <tbody>
            <tr><td>Median Goodput (GP)</td><td>${fmt(solo.median_metrics.effective_work_goodput_pct)}%</td><td>${fmt(nat.median_metrics.effective_work_goodput_pct)}%</td><td class="hi-u">${fmt(sup.median_metrics.effective_work_goodput_pct)}% (L12 ${fmt(abL12.arm_c_superswarm.effective_work_goodput_pct)}%)</td></tr>
            <tr><td>Data-Plane Tool %*</td><td>${fmt(solo.median_metrics.productive_tool_call_share_pct)}%</td><td>${fmt(nat.median_metrics.productive_tool_call_share_pct)}%</td><td class="hi-u">${fmt(sup.median_metrics.productive_tool_call_share_pct)}% (L12 ${fmt(abL12.arm_c_superswarm.productive_tool_call_share_pct)}%)</td></tr>
            <tr><td>Zero-Token Sleep</td><td>${fmt(solo.sleep_discipline.pooled_zero_token_sleep_coverage_pct)}%</td><td>${fmt(nat.sleep_discipline.pooled_zero_token_sleep_coverage_pct)}%</td><td class="hi-u">${fmt(sup.sleep_discipline.pooled_zero_token_sleep_coverage_pct)}% (${sup.sleep_discipline.shell_sleep_calls} vs ${nat.sleep_discipline.shell_sleep_calls})</td></tr>
            <tr><td>@all Spam Ratio</td><td>N/A</td><td>${fmt(nat.board_discipline.at_all_spam_ratio_pct, 2)}%</td><td class="hi-u">${fmt(sup.board_discipline.at_all_spam_ratio_pct, 2)}% ★</td></tr>
            <tr><td>Coord Cache Hit</td><td>${fmt(solo.median_metrics.per_agent_cache_hit_pct)}%</td><td>${fmt(nat.median_metrics.per_slice_coord_cache_hit_pct)}%</td><td class="warn-c">${fmt(sup.median_metrics.per_slice_coord_cache_hit_pct)}% (${fmt(cmp.cold_start_slice_coord_cache_delta_vs_solo_pp)} pp)</td></tr>
          </tbody>
        </table>
        <div class="mini-note">*Scope note: n=${sup.sample_size} heterogeneous multi-session campaigns (~38.8w avg incl. ${sup.total_meta_workers}w monitor/verifier seats; span 51.2%–76.8%) vs linear single-thread tasks.</div>
      </div>
    </div>

    <div class="honest-strip">
      <strong>Honest Costs Disclosed:</strong> (1) Multi-session slice coordinators pay a <strong>${fmt(cmp.cold_start_slice_coord_cache_delta_vs_solo_pp, 2)} pp cold-start cache tax</strong> (${fmt(sup.median_metrics.per_slice_coord_cache_hit_pct)}% vs Solo ${fmt(solo.median_metrics.per_agent_cache_hit_pct)}%; pooled recovers to ${fmt(sup.pooled_metrics.prompt_cache_hit_pct)}%). (2) Controlled L-12 SuperSwarm spends <strong>${fmt(abL12.arm_c_superswarm.output_tokens_per_resolved_module / 1000, 1)}k (6w) / ${fmt(abL12.arm_c_superswarm_berserk_12w.output_tokens_per_resolved_module / 1000, 1)}k (12w) out/mod</strong> vs Native ${fmt(abL12.arm_b_native_swarm.output_tokens_per_resolved_module / 1000, 1)}k &amp; Single ${fmt(abL12.arm_a_single.output_tokens_per_resolved_module / 1000, 1)}k to fund worktrees, SHA gates &amp; independent verification.
    </div>
  </div></body></html>`;
}

async function main() {
  const d12 = JSON.parse(fs.readFileSync(path.join(RESULTS_DIR, "dim1_dim2_ab_results.json"), "utf8"));
  const d3 = JSON.parse(fs.readFileSync(path.join(RESULTS_DIR, "dim3_rework_resilience.json"), "utf8"));
  const d4 = JSON.parse(fs.readFileSync(path.join(RESULTS_DIR, "dim4_goodput_corpus.json"), "utf8"));

  fs.mkdirSync(OUT_DIR, { recursive: true });
  const cdp = new ChromeCDP();
  await cdp.launch();
  try {
    await cdp.renderHtmlToPng(buildChart01Html(d12, d3, d4), 1400, 860, path.join(OUT_DIR, "bench-01-4dim-overview.png"));
    await cdp.renderHtmlToPng(buildChart02Html(d12, d4), 1400, 860, path.join(OUT_DIR, "bench-02-speedup-crossover.png"));
    await cdp.renderHtmlToPng(buildChart03Html(d12, d3, d4), 1400, 860, path.join(OUT_DIR, "bench-03-rework-resilience-goodput.png"));
  } finally {
    await cdp.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
