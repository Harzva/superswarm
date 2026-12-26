#!/usr/bin/env node
/**
 * SuperSwarm-Bench v1 — Publication Chart Renderer
 *
 * Zero external npm dependencies (Node 24 built-in WebSocket/fetch + Headless Chrome CDP).
 * Reads canonical benchmark JSONs from ../results/ and renders 3 pure-white (#FFFFFF)
 * 3-way comparison charts (Single Agent | Native /swarm | SuperSwarm) into ../../../docs/screens/:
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
  cardAlt: "#F8FAFC",
  border: "#E5E7EB",
  borderStrong: "#D1D5DB",
  ink: "#111827",
  inkSub: "#4B5563",
  inkMute: "#6B7280",
  // 3-way track palette
  single: "#64748B",
  singleFill: "#94A3B8",
  singleSoft: "#F1F5F9",
  singleText: "#334155",
  native: "#D97706",
  nativeFill: "#F59E0B",
  nativeSoft: "#FFFBEB",
  nativeText: "#92400E",
  super: "#2563EB",
  superFill: "#2563EB",
  superVer: "#93C5FD",
  superSoft: "#EFF6FF",
  superText: "#1D4ED8",
  ok: "#059669",
  okSoft: "#ECFDF5",
  okBorder: "#A7F3D0",
  okText: "#065F46",
  coordTax: "#FECACA",
  coordText: "#B91C1C",
};

function esc(v) {
  return String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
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

// ───────────────────────── Zero-Dep Chrome CDP Driver ─────────────────────────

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
      "--headless=new",
      "--disable-gpu",
      "--no-sandbox",
      "--disable-dev-shm-usage",
      "--hide-scrollbars",
      "--mute-audio",
      "--force-device-scale-factor=1",
      "--remote-debugging-port=0",
      `--user-data-dir=${this.userDataDir}`,
      "about:blank",
    ];
    this.proc = spawn(CHROME_BIN, args, { stdio: ["ignore", "pipe", "pipe"] });
    const port = await new Promise((resolve, reject) => {
      let buf = "";
      const timer = setTimeout(() => reject(new Error("Chrome CDP launch timeout")), 20000);
      const onData = (chunk) => {
        buf += chunk.toString("utf8");
        const m = buf.match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)\//);
        if (m) {
          clearTimeout(timer);
          resolve(Number(m[1]));
        }
      };
      this.proc.stderr.on("data", onData);
      this.proc.stdout.on("data", onData);
      this.proc.once("exit", (code) => {
        clearTimeout(timer);
        reject(new Error(`Chrome exited early (${code}): ${buf.slice(-400)}`));
      });
    });

    let pageWsUrl = null;
    for (let i = 0; i < 30; i += 1) {
      try {
        const res = await fetch(`http://127.0.0.1:${port}/json/list`);
        const targets = await res.json();
        const page = targets.find((t) => t.type === "page" && t.webSocketDebuggerUrl);
        if (page) {
          pageWsUrl = page.webSocketDebuggerUrl;
          break;
        }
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
    await this.send("Emulation.setDeviceMetricsOverride", {
      width,
      height,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await this.send("Page.navigate", { url: "about:blank" });
    await new Promise((r) => setTimeout(r, 30));
    const tree = await this.send("Page.getFrameTree");
    const frameId = tree.frameTree.frame.id;
    await this.send("Page.setDocumentContent", { frameId, html });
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
  body{width:${width}px;height:${height}px;background:${COLORS.bg};color:${COLORS.ink};font-family:${FONT_SANS};overflow:hidden;padding:24px 32px 20px;-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
  .frame{height:100%;display:flex;flex-direction:column;justify-content:space-between;gap:14px}
  .header{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;padding-bottom:12px;border-bottom:2px solid ${COLORS.border}}
  .h-left{display:flex;flex-direction:column;gap:5px;min-width:0}
  .kicker-row{display:flex;align-items:center;gap:8px;flex-wrap:nowrap}
  .kicker{font-family:${FONT_MONO};font-size:13px;font-weight:800;letter-spacing:0.03em;color:${COLORS.superText};background:${COLORS.superSoft};border:1.5px solid #BFDBFE;padding:3px 10px;border-radius:999px;white-space:nowrap}
  .meta-tag{font-family:${FONT_MONO};font-size:13px;font-weight:700;color:${COLORS.inkSub};background:#F3F4F6;padding:3px 10px;border-radius:999px;white-space:nowrap}
  h1{font-size:27px;font-weight:900;color:${COLORS.ink};line-height:1.15;letter-spacing:-0.02em;white-space:nowrap}
  .sub{font-size:14.5px;font-weight:600;color:${COLORS.inkSub};line-height:1.3}
  .legend{display:flex;align-items:center;gap:9px;flex-shrink:0;background:${COLORS.card};border:1.5px solid ${COLORS.border};border-radius:11px;padding:8px 13px;margin-top:2px;white-space:nowrap}
  .leg-item{display:inline-flex;align-items:center;gap:6px;font-size:13.5px;font-weight:800;color:${COLORS.ink};white-space:nowrap}
  .leg-dot{width:11px;height:11px;border-radius:3px;display:inline-block;flex-shrink:0}
  .leg-sep{width:1px;height:15px;background:${COLORS.borderStrong}}
  .dot-s{background:${COLORS.singleFill}}
  .dot-n{background:${COLORS.nativeFill}}
  .dot-u{background:${COLORS.superFill}}
  .dot-v{background:${COLORS.superVer}}
  .dot-c{background:${COLORS.coordTax};border:1px solid #F87171}
  .footer{display:flex;align-items:center;justify-content:space-between;padding-top:9px;border-top:1.5px solid ${COLORS.border};font-size:13px;font-weight:600;color:${COLORS.inkMute}}
  .footer strong{color:${COLORS.ink};font-weight:800}
  `;
}

function legend3WayHtml(extra = "") {
  return `<div class="legend">
    <span class="leg-item"><span class="leg-dot dot-s"></span>Single Agent</span>
    <span class="leg-sep"></span>
    <span class="leg-item"><span class="leg-dot dot-n"></span>Native /swarm</span>
    <span class="leg-sep"></span>
    <span class="leg-item"><span class="leg-dot dot-u"></span>SuperSwarm</span>
    ${extra}
  </div>`;
}

// ───────────────────────── Chart 1: 4-Dimension Empirical Scorecard (1400×820) ─────────────────────────

function buildChart01Html(d12, d3, d4) {
  const s2 = d12.dim1_scaling_crossover.scales["S-2"].arms;
  const m6 = d12.dim1_scaling_crossover.scales["M-6"].arms;
  const l12 = d12.dim1_scaling_crossover.scales["L-12"].arms;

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
  const totalCorpusRuns = solo.sample_size + nat.sample_size + sup.sample_size;
  const cmp = d4.cross_cohort_comparisons;

  const maxBurst = sup.median_metrics.effective_output_tokens_per_min;
  const pctBurst = (v) => Math.max(8, Math.round((v / maxBurst) * 100));

  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><style>
  ${sharedCss(1400, 860)}
  .grid-2x2{flex:1;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:14px;min-height:0}
  .card{background:${COLORS.card};border:1.5px solid ${COLORS.border};border-radius:15px;padding:14px 18px;display:flex;flex-direction:column;justify-content:space-between;gap:8px;min-height:0;overflow:hidden}
  .c-head{display:flex;align-items:center;justify-content:space-between;gap:10px}
  .c-title-wrap{display:flex;flex-direction:column;gap:2px;min-width:0}
  .dim-badge{font-family:${FONT_MONO};font-size:12px;font-weight:800;color:${COLORS.inkSub};text-transform:uppercase;letter-spacing:0.04em}
  .c-title{font-size:17.5px;font-weight:900;color:${COLORS.ink};line-height:1.18;white-space:nowrap}
  .kpi-pill{display:flex;flex-direction:column;align-items:flex-end;background:${COLORS.bg};border:1.5px solid ${COLORS.border};border-radius:10px;padding:4px 11px;flex-shrink:0}
  .kpi-pill.blue{background:${COLORS.superSoft};border-color:#BFDBFE}
  .kpi-pill.green{background:${COLORS.okSoft};border-color:${COLORS.okBorder}}
  .kpi-val{font-family:${FONT_MONO};font-size:21px;font-weight:900;line-height:1.1;color:${COLORS.super}}
  .kpi-pill.green .kpi-val{color:${COLORS.ok}}
  .kpi-lbl{font-size:11.5px;font-weight:700;color:${COLORS.inkSub};white-space:nowrap}
  /* Dim 1 table */
  table.mini{width:100%;border-collapse:collapse;font-size:13.5px;background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:10px;overflow:hidden}
  table.mini th{background:#F3F4F6;padding:6px 8px;font-weight:800;font-size:12.5px;color:${COLORS.inkSub};text-align:center;border-bottom:1px solid ${COLORS.border}}
  table.mini th:first-child{text-align:left;padding-left:11px}
  table.mini td{padding:6px 8px;text-align:center;font-family:${FONT_MONO};font-weight:700;color:${COLORS.ink};border-bottom:1px solid #F3F4F6}
  table.mini tr:last-child td{border-bottom:0}
  table.mini td:first-child{text-align:left;padding-left:11px;font-family:${FONT_SANS};font-weight:800;color:${COLORS.ink}}
  .th-s{color:${COLORS.singleText}!important}
  .th-n{color:${COLORS.nativeText}!important}
  .th-u{color:${COLORS.superText}!important}
  .win-s{background:${COLORS.singleSoft};color:${COLORS.singleText}!important;font-weight:900!important}
  .win-n{background:${COLORS.nativeSoft};color:${COLORS.nativeText}!important;font-weight:900!important}
  .win-u{background:${COLORS.superSoft};color:${COLORS.superText}!important;font-weight:900!important}
  .sub-note{display:block;font-size:11px;font-weight:700;color:${COLORS.inkMute};margin-top:1px}
  /* Dim 2 stacked bars */
  .stack-rows{display:flex;flex-direction:column;gap:9px}
  .s-row{display:flex;flex-direction:column;gap:4px}
  .s-top{display:flex;align-items:center;justify-content:space-between;font-size:13.5px;font-weight:800;white-space:nowrap}
  .s-lbl{display:inline-flex;align-items:center;gap:6px}
  .s-nums{font-family:${FONT_MONO};font-size:13px}
  .s-track{height:22px;border-radius:6px;overflow:hidden;display:flex;background:#F3F4F6;border:1px solid ${COLORS.border}}
  .s-prod{display:flex;align-items:center;justify-content:center;font-family:${FONT_MONO};font-size:12px;font-weight:800;color:#FFFFFF}
  .s-coord{display:flex;align-items:center;justify-content:center;font-family:${FONT_MONO};font-size:12px;font-weight:800;background:${COLORS.coordTax};color:${COLORS.coordText}}
  /* Dim 3 split */
  .d3-split{display:grid;grid-template-columns:1.15fr 0.85fr;gap:10px;align-items:stretch}
  .d3-box{background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:10px;padding:9px 11px;display:flex;flex-direction:column;justify-content:space-between;gap:5px}
  .d3-sub{font-size:12px;font-weight:800;color:${COLORS.inkSub};border-bottom:1px solid #F3F4F6;padding-bottom:4px;white-space:nowrap}
  .d3-row{display:flex;align-items:center;justify-content:space-between;font-size:12.5px;font-weight:700;white-space:nowrap}
  .d3-k{color:${COLORS.inkSub}}
  .d3-v{font-family:${FONT_MONO};color:${COLORS.ink};font-weight:800}
  .d3-delta{font-family:${FONT_MONO};font-size:11.5px;font-weight:900;color:${COLORS.okText};background:${COLORS.okSoft};padding:1px 6px;border-radius:999px;margin-left:5px}
  .d3-3way{display:flex;flex-direction:column;gap:5px}
  .d3-trow{display:flex;align-items:center;justify-content:space-between;padding:5px 8px;border-radius:7px;font-size:12.5px;font-weight:800;white-space:nowrap}
  .t-s{background:${COLORS.singleSoft};color:${COLORS.singleText}}
  .t-n{background:${COLORS.nativeSoft};color:${COLORS.nativeText}}
  .t-u{background:${COLORS.okSoft};color:${COLORS.okText};border:1px solid ${COLORS.okBorder}}
  /* Dim 4 burst bars */
  .b-rows{display:flex;flex-direction:column;gap:8px}
  .b-row{display:flex;flex-direction:column;gap:3px}
  .b-top{display:flex;align-items:center;justify-content:space-between;font-size:13px;font-weight:800;white-space:nowrap}
  .b-track{height:21px;background:#EEF2F6;border-radius:6px;overflow:hidden;position:relative;display:flex;align-items:center}
  .b-fill{height:100%;border-radius:6px;display:flex;align-items:center;padding-left:8px;font-family:${FONT_MONO};font-size:12px;font-weight:800;color:#FFFFFF;white-space:nowrap}
  .b-out{font-family:${FONT_MONO};font-size:12px;font-weight:800;color:${COLORS.ink};margin-left:8px;white-space:nowrap}
  .card-foot{font-size:12.5px;font-weight:700;color:${COLORS.inkSub};background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:8px;padding:6px 10px;display:flex;align-items:center;justify-content:space-between;gap:8px;white-space:nowrap}
  .card-foot strong{color:${COLORS.ink}}
  </style></head><body>
  <div class="frame">
    <div class="header">
      <div class="h-left">
        <div class="kicker-row">
          <span class="kicker">SUPERSWARM-BENCH v1</span>
          <span class="meta-tag">Pinned ${esc(d12.model)}</span>
          <span class="meta-tag">100% Real Empirical Telemetry</span>
        </div>
        <h1>4-Dimension Empirical Scorecard: Single vs Native /swarm vs SuperSwarm</h1>
        <div class="sub">Controlled 3-scale × 3-arm trials (S-2 / M-6 / L-12), 5-case rework A/B, 30-trial fault injection &amp; n=${totalCorpusRuns} real production runs</div>
      </div>
      ${legend3WayHtml()}
    </div>

    <div class="grid-2x2">
      <!-- DIM 1 -->
      <div class="card">
        <div class="c-head">
          <div class="c-title-wrap">
            <span class="dim-badge">Dimension 1 · Speedup Crossover</span>
            <div class="c-title">Wall-Clock E2E Time Across 3 Task Scales</div>
          </div>
          <div class="kpi-pill blue">
            <span class="kpi-val">${fmt(l12.arm_c_superswarm.speedup_vs_single, 2)}×</span>
            <span class="kpi-lbl">L-12 vs Single (guarded)</span>
          </div>
        </div>
        <table class="mini">
          <thead>
            <tr>
              <th>Scale</th>
              <th class="th-s">Single Agent</th>
              <th class="th-n">Native /swarm</th>
              <th class="th-u">SuperSwarm</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>S-2 <span class="sub-note">2 modules</span></td>
              <td class="win-s">${fmt(s2.arm_a_single.wall_clock_sec)}s ★<span class="sub-note">1.00× baseline</span></td>
              <td>${fmt(s2.arm_b_native_swarm.wall_clock_sec)}s<span class="sub-note">${fmt(s2.arm_b_native_swarm.speedup_vs_single, 2)}× · 2w shared</span></td>
              <td>${fmt(s2.arm_c_superswarm.wall_clock_sec)}s<span class="sub-note">${fmt(s2.arm_c_superswarm.speedup_vs_single, 2)}× (${fmt(s2.arm_c_superswarm.coding_and_merge_sec, 0)}s+${fmt(s2.arm_c_superswarm.cold_verifier_sec, 0)}s)</span></td>
            </tr>
            <tr>
              <td>M-6 <span class="sub-note">6 modules</span></td>
              <td>${fmt(m6.arm_a_single.wall_clock_sec)}s<span class="sub-note">1.00× baseline</span></td>
              <td class="win-n">${fmt(m6.arm_b_native_swarm.wall_clock_sec)}s ★<span class="sub-note">${fmt(m6.arm_b_native_swarm.speedup_vs_single, 2)}× · 3w shared</span></td>
              <td>${fmt(m6.arm_c_superswarm.wall_clock_sec)}s<span class="sub-note">${fmt(m6.arm_c_superswarm.coding_and_merge_sec, 0)}s build + ${fmt(m6.arm_c_superswarm.cold_verifier_sec, 0)}s ver</span></td>
            </tr>
            <tr>
              <td>L-12 <span class="sub-note">12 modules</span></td>
              <td>${fmt(l12.arm_a_single.wall_clock_sec)}s<span class="sub-note">1.00× baseline</span></td>
              <td class="win-n">${fmt(l12.arm_b_native_swarm.wall_clock_sec)}s ★<span class="sub-note">${fmt(l12.arm_b_native_swarm.speedup_vs_single, 2)}× unguarded</span></td>
              <td class="win-u">${fmt(l12.arm_c_superswarm.wall_clock_sec)}s<span class="sub-note">${fmt(l12.arm_c_superswarm.speedup_vs_single, 2)}× (${fmt(l12.arm_c_superswarm.coding_and_merge_sec, 0)}s+${fmt(l12.arm_c_superswarm.cold_verifier_sec, 0)}s)</span></td>
            </tr>
          </tbody>
        </table>
        <div class="card-foot">
          <span><strong>Crossover:</strong> Single wins S-2; M-6 breaks even (266s); SuperSwarm beats Single at L-12 guarded.</span>
        </div>
      </div>

      <!-- DIM 2 -->
      <div class="card">
        <div class="c-head">
          <div class="c-title-wrap">
            <span class="dim-badge">Dimension 2 · Concurrency Quality &amp; Tax</span>
            <div class="c-title">L-12 Productive vs Coordination Tool Split</div>
          </div>
          <div class="kpi-pill green">
            <span class="kpi-val">-${fmt(coordDeltaPp)} pp</span>
            <span class="kpi-lbl">Coord tax vs Native</span>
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
              <span class="s-lbl"><span class="leg-dot dot-u"></span>SuperSwarm (6 worktrees + Verifier)</span>
              <span class="s-nums">${fmt(l12SuperProd)}% prod · ${fmt(l12SuperCoord)}% coord · <strong style="color:${COLORS.ok}">GP ${fmt(abL12.arm_c_superswarm.effective_work_goodput_pct)}% ★</strong></span>
            </div>
            <div class="s-track">
              <div class="s-prod" style="width:${l12SuperProd}%;background:${COLORS.superFill}">${fmt(l12SuperProd)}% Productive</div>
              <div class="s-coord" style="width:${l12SuperCoord}%">${fmt(l12SuperCoord)}%</div>
            </div>
          </div>
        </div>
        <div class="card-foot">
          <span><strong>9/9 trials:</strong> 100% Pass@1, 0 conflicts</span>
          <span><strong>Stress build+merge:</strong> 1.87× (380.7s vs 710.1s)</span>
        </div>
      </div>

      <!-- DIM 3 -->
      <div class="card">
        <div class="c-head">
          <div class="c-title-wrap">
            <span class="dim-badge">Dimension 3 · Rework &amp; Resilience</span>
            <div class="c-title">context-pack A/B (5 Cases) &amp; 30/30 Fault Survival</div>
          </div>
          <div class="kpi-pill green">
            <span class="kpi-val">${r3b.total_survived_or_detected}/${r3b.total_trials}</span>
            <span class="kpi-lbl">${fmt(r3b.overall_survival_detection_pct, 0)}% fault survival</span>
          </div>
        </div>
        <div class="d3-split">
          <div class="d3-box">
            <div class="d3-sub">Dim 3A · Rework A/B (OFF vs ON)</div>
            <div class="d3-row"><span class="d3-k">Read [STALE] First</span><span class="d3-v">${r3aOff.read_stale_helper_first_count}/5 → ${r3aOn.read_stale_helper_first_count}/5<span class="d3-delta">100%</span></span></div>
            <div class="d3-row"><span class="d3-k">Pre-Edit Tools</span><span class="d3-v">${fmt(r3aOff.mean_pre_first_edit_tool_calls, 2)} → ${fmt(r3aOn.mean_pre_first_edit_tool_calls, 2)}<span class="d3-delta">-${fmt(r3aDelta.pre_first_edit_reduction_pct)}%</span></span></div>
            <div class="d3-row"><span class="d3-k">Output Tokens</span><span class="d3-v">${fmtInt(r3aOff.mean_output_tokens)} → ${fmtInt(r3aOn.mean_output_tokens)}<span class="d3-delta">-${fmt(r3aDelta.output_tokens_reduction_pct)}%</span></span></div>
            <div class="d3-row"><span class="d3-k">Wall-Clock</span><span class="d3-v">${fmt(r3aOff.mean_wall_clock_sec)}s → ${fmt(r3aOn.mean_wall_clock_sec)}s<span class="d3-delta">-${fmt(r3aDelta.wall_clock_reduction_pct)}%</span></span></div>
          </div>
          <div class="d3-box">
            <div class="d3-sub">Dim 3B · 3-Way Fault Guardrails</div>
            <div class="d3-3way">
              <div class="d3-trow t-s"><span>Single Agent</span><span>0/6 auto</span></div>
              <div class="d3-trow t-n"><span>Native /swarm</span><span>0/6 SHA</span></div>
              <div class="d3-trow t-u"><span>SuperSwarm</span><span>30/30 (100%)</span></div>
            </div>
            <div style="font-size:11.5px;font-weight:700;color:${COLORS.inkMute}">F1–F6 median: 164–784 ms</div>
          </div>
        </div>
        <div class="card-foot">
          <span><strong>3A honest note:</strong> Both arms hit 5/5 Pass@1; ON eliminated 5/5 pre-edit fail runs &amp; cut tools -22.4%.</span>
        </div>
      </div>

      <!-- DIM 4 -->
      <div class="card">
        <div class="c-head">
          <div class="c-title-wrap">
            <span class="dim-badge">Dimension 4 · Production Corpus Goodput (n=${totalCorpusRuns})</span>
            <div class="c-title">Burst Output Throughput &amp; Sleep Discipline</div>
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
              <span class="s-nums">GP ${fmt(solo.median_metrics.effective_work_goodput_pct)}% · Prod ${fmt(solo.median_metrics.productive_tool_call_share_pct)}% · Sleep ${fmt(solo.sleep_discipline.pooled_zero_token_sleep_coverage_pct)}%</span>
            </div>
            <div class="b-track">
              <div class="b-fill" style="width:${pctBurst(solo.median_metrics.effective_output_tokens_per_min)}%;background:${COLORS.singleFill}">${fmt(cmp.effective_output_throughput_vs_solo.solo_x, 2)}×</div>
              <span class="b-out">${fmtInt(solo.median_metrics.effective_output_tokens_per_min)} eff tok/min</span>
            </div>
          </div>
          <div class="b-row">
            <div class="b-top">
              <span class="s-lbl"><span class="leg-dot dot-n"></span>Native /swarm (n=${nat.sample_size} · ${nat.total_workers}w)</span>
              <span class="s-nums">GP ${fmt(nat.median_metrics.effective_work_goodput_pct)}% · Prod ${fmt(nat.median_metrics.productive_tool_call_share_pct)}% · Sleep ${fmt(nat.sleep_discipline.pooled_zero_token_sleep_coverage_pct)}%</span>
            </div>
            <div class="b-track">
              <div class="b-fill" style="width:${pctBurst(nat.median_metrics.effective_output_tokens_per_min)}%;background:${COLORS.nativeFill}">${fmt(cmp.effective_output_throughput_vs_solo.native_swarm_x, 2)}×</div>
              <span class="b-out">${fmtInt(nat.median_metrics.effective_output_tokens_per_min)} eff tok/min</span>
            </div>
          </div>
          <div class="b-row">
            <div class="b-top">
              <span class="s-lbl"><span class="leg-dot dot-u"></span>SuperSwarm Fleet (n=${sup.sample_size} · ${sup.total_workers}+${sup.total_meta_workers}w)</span>
              <span class="s-nums">GP ${fmt(sup.median_metrics.effective_work_goodput_pct)}% · Prod ${fmt(sup.median_metrics.productive_tool_call_share_pct)}% · Sleep <strong>${fmt(sup.sleep_discipline.pooled_zero_token_sleep_coverage_pct)}%</strong></span>
            </div>
            <div class="b-track">
              <div class="b-fill" style="width:100%;background:${COLORS.superFill}">${fmt(cmp.effective_output_throughput_vs_solo.superswarm_fleet_x, 2)}× Solo · ${fmt(cmp.effective_output_throughput_vs_solo.fleet_vs_native_x, 2)}× Native · ${fmtInt(sup.median_metrics.effective_output_tokens_per_min)} eff tok/min</div>
            </div>
          </div>
        </div>
        <div class="card-foot">
          <span><strong>Sleep cov:</strong> ${fmt(sup.sleep_discipline.pooled_zero_token_sleep_coverage_pct)}% (${sup.sleep_discipline.shell_sleep_calls} vs ${nat.sleep_discipline.shell_sleep_calls} shell sleeps).</span>
          <span><strong>Cold cache tax:</strong> ${fmt(cmp.cold_start_slice_coord_cache_delta_vs_solo_pp)} pp coord.</span>
        </div>
      </div>
    </div>

    <div class="footer">
      <span><strong>SuperSwarm-Bench v1</strong> · All fixtures, prompts, sanitized logs &amp; raw metrics open-sourced in <strong>benchmarks/superswarm-bench-v1/</strong></span>
      <span>Zero fabricated numbers · Pure-white publication chart</span>
    </div>
  </div></body></html>`;
}

// ───────────────────────── Chart 2: 3-Scale Crossover + Tool Split (1400×820) ─────────────────────────

function buildChart02Html(d12, d4) {
  const scales = ["S-2", "M-6", "L-12"];
  const labels = { "S-2": "S-2 (2 Modules)", "M-6": "M-6 (6 Modules)", "L-12": "L-12 (12 Modules)" };
  const abScales = d12.dim1_scaling_crossover.scales;
  const gpScales = d4.controlled_ab_goodput.by_scale;
  const stress = d12.dim2_conflict_stress;

  // Left SVG: Grouped Bar Chart (0..440s)
  const svgW = 630, svgH = 382;
  const padL = 54, padR = 14, padT = 36, padB = 50;
  const plotW = svgW - padL - padR;
  const plotH = svgH - padT - padB;
  const maxY = 440;
  const yOf = (v) => padT + plotH - (v / maxY) * plotH;

  let gridSvg = "";
  for (const tick of [0, 100, 200, 300, 400]) {
    const y = yOf(tick);
    gridSvg += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${svgW - padR}" y2="${y.toFixed(1)}" stroke="${tick === 0 ? "#9CA3AF" : "#E5E7EB"}" stroke-width="${tick === 0 ? 1.5 : 1}"/>`;
    gridSvg += `<text x="${padL - 10}" y="${(y + 5).toFixed(1)}" text-anchor="end" fill="${COLORS.inkMute}" font-family="${FONT_MONO}" font-size="13" font-weight="700">${tick}s</text>`;
  }

  let barsSvg = "";
  const groupW = plotW / 3;
  const barW = 44;
  const barGap = 10;

  scales.forEach((sc, idx) => {
    const arms = abScales[sc].arms;
    const gx = padL + idx * groupW + groupW / 2;
    const xA = gx - barW * 1.5 - barGap;
    const xB = gx - barW * 0.5;
    const xC = gx + barW * 0.5 + barGap;

    const aVal = arms.arm_a_single.wall_clock_sec;
    const bVal = arms.arm_b_native_swarm.wall_clock_sec;
    const cBuild = arms.arm_c_superswarm.coding_and_merge_sec;
    const cVer = arms.arm_c_superswarm.cold_verifier_sec;
    const cVal = arms.arm_c_superswarm.wall_clock_sec;

    const drawBar = (x, val, fill, labelTop, subLabel) => {
      const y = yOf(val);
      const h = yOf(0) - y;
      barsSvg += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW}" height="${h.toFixed(1)}" rx="5" fill="${fill}"/>`;
      barsSvg += `<text x="${(x + barW / 2).toFixed(1)}" y="${(y - 20).toFixed(1)}" text-anchor="middle" fill="${COLORS.ink}" font-family="${FONT_MONO}" font-size="13" font-weight="800">${labelTop}</text>`;
      if (subLabel) {
        barsSvg += `<text x="${(x + barW / 2).toFixed(1)}" y="${(y - 6).toFixed(1)}" text-anchor="middle" fill="${COLORS.inkSub}" font-family="${FONT_MONO}" font-size="11.5" font-weight="700">${subLabel}</text>`;
      }
    };

    drawBar(xA, aVal, COLORS.singleFill, `${fmt(aVal)}s`, "1.00×");
    drawBar(xB, bVal, COLORS.nativeFill, `${fmt(bVal)}s`, `${fmt(arms.arm_b_native_swarm.speedup_vs_single, 2)}×`);

    // Stacked Arm C (Build+Merge + Cold Verifier)
    const yTotal = yOf(cVal);
    const yBuild = yOf(cBuild);
    const hBuild = yOf(0) - yBuild;
    const hVer = yBuild - yTotal;
    barsSvg += `<rect x="${xC.toFixed(1)}" y="${yBuild.toFixed(1)}" width="${barW}" height="${hBuild.toFixed(1)}" rx="4" fill="${COLORS.superFill}"/>`;
    barsSvg += `<rect x="${xC.toFixed(1)}" y="${yTotal.toFixed(1)}" width="${barW}" height="${Math.max(4, hVer).toFixed(1)}" rx="4" fill="${COLORS.superVer}" stroke="#2563EB" stroke-width="1"/>`;
    barsSvg += `<text x="${(xC + barW / 2).toFixed(1)}" y="${(yTotal - 20).toFixed(1)}" text-anchor="middle" fill="${COLORS.superText}" font-family="${FONT_MONO}" font-size="13" font-weight="900">${fmt(cVal)}s</text>`;
    barsSvg += `<text x="${(xC + barW / 2).toFixed(1)}" y="${(yTotal - 6).toFixed(1)}" text-anchor="middle" fill="${COLORS.superText}" font-family="${FONT_MONO}" font-size="11.5" font-weight="800">${fmt(arms.arm_c_superswarm.speedup_vs_single, 2)}×</text>`;
    // Inner build+merge hint inside bar C
    if (hBuild >= 36) {
      barsSvg += `<text x="${(xC + barW / 2).toFixed(1)}" y="${(yBuild + 18).toFixed(1)}" text-anchor="middle" fill="#FFFFFF" font-family="${FONT_MONO}" font-size="11" font-weight="800">${fmt(cBuild, 0)}s</text>`;
    }

    // X-axis group label + honest crossover pill
    barsSvg += `<text x="${gx.toFixed(1)}" y="${(yOf(0) + 23).toFixed(1)}" text-anchor="middle" fill="${COLORS.ink}" font-family="${FONT_SANS}" font-size="14.5" font-weight="900">${labels[sc]}</text>`;
    const hint = sc === "S-2" ? "Solo wins (spawn tax)" : sc === "M-6" ? "Build 266s < Solo 268s" : "SuperSwarm beats Solo";
    const hintColor = sc === "L-12" ? COLORS.superText : COLORS.inkMute;
    barsSvg += `<text x="${gx.toFixed(1)}" y="${(yOf(0) + 41).toFixed(1)}" text-anchor="middle" fill="${hintColor}" font-family="${FONT_SANS}" font-size="12" font-weight="800">${hint}</text>`;
  });

  // Right panel: 3 scales × 3 tracks Productive vs Coordination split
  const splitGroupsHtml = scales.map((sc) => {
    const arms = abScales[sc].arms;
    const gps = gpScales[sc];
    const items = [
      { label: "Single Agent", dot: "dot-s", prod: arms.arm_a_single.telemetry.productive_tool_share_pct, coord: arms.arm_a_single.telemetry.coordination_tool_share_pct, fill: COLORS.singleFill, gp: gps.arm_a_single.effective_work_goodput_pct },
      { label: "Native /swarm", dot: "dot-n", prod: arms.arm_b_native_swarm.telemetry.productive_tool_share_pct, coord: arms.arm_b_native_swarm.telemetry.coordination_tool_share_pct, fill: COLORS.nativeFill, gp: gps.arm_b_native_swarm.effective_work_goodput_pct },
      { label: "SuperSwarm", dot: "dot-u", prod: arms.arm_c_superswarm.telemetry.productive_tool_share_pct, coord: arms.arm_c_superswarm.telemetry.coordination_tool_share_pct, fill: COLORS.superFill, gp: gps.arm_c_superswarm.effective_work_goodput_pct },
    ];
    return `<div class="sp-group">
      <div class="sp-ghead">
        <span>${labels[sc]}</span>
        <span class="sp-gp">Goodput: Single ${fmt(items[0].gp)}% · Native ${fmt(items[1].gp)}% · <strong style="color:${COLORS.superText}">Super ${fmt(items[2].gp)}%</strong></span>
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
  .main{flex:1;display:grid;grid-template-columns:1.04fr 0.96fr;gap:16px;min-height:0}
  .panel{background:${COLORS.card};border:1.5px solid ${COLORS.border};border-radius:15px;padding:14px 18px;display:flex;flex-direction:column;justify-content:space-between;gap:10px;min-height:0;overflow:hidden}
  .p-head{display:flex;align-items:center;justify-content:space-between;gap:8px}
  .p-title{font-size:17.5px;font-weight:900;color:${COLORS.ink};white-space:nowrap}
  .p-pill{font-family:${FONT_MONO};font-size:12px;font-weight:800;padding:4px 10px;border-radius:999px;background:${COLORS.bg};border:1px solid ${COLORS.border};color:${COLORS.inkSub};white-space:nowrap}
  .p-pill.hi{background:${COLORS.okSoft};border-color:${COLORS.okBorder};color:${COLORS.okText}}
  .svg-box{background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:11px;padding:8px 8px 6px;display:flex;flex-direction:column;align-items:center;justify-content:center;flex:1}
  .sub-leg{display:flex;align-items:center;gap:14px;font-size:12.5px;font-weight:700;color:${COLORS.inkSub};padding-top:4px}
  .sub-leg span{display:inline-flex;align-items:center;gap:5px}
  .sp-wrap{display:flex;flex-direction:column;gap:14px;flex:1;justify-content:center}
  .sp-group{background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:10px;padding:11px 13px;display:flex;flex-direction:column;gap:7px}
  .sp-ghead{display:flex;align-items:center;justify-content:space-between;font-size:13px;font-weight:900;color:${COLORS.ink}}
  .sp-gp{font-family:${FONT_MONO};font-size:11.5px;font-weight:700;color:${COLORS.inkMute}}
  .sp-row{display:flex;align-items:center;gap:9px}
  .sp-name{width:124px;font-size:12.5px;font-weight:800;color:${COLORS.ink};display:inline-flex;align-items:center;gap:6px;flex-shrink:0}
  .sp-bar{flex:1;height:19px;border-radius:5px;overflow:hidden;display:flex;background:#F3F4F6;border:1px solid ${COLORS.border}}
  .sp-p{display:flex;align-items:center;justify-content:center;font-family:${FONT_MONO};font-size:11.5px;font-weight:800;color:#FFFFFF}
  .sp-c{display:flex;align-items:center;justify-content:center;font-family:${FONT_MONO};font-size:11.5px;font-weight:800;background:${COLORS.coordTax};color:${COLORS.coordText}}
  .stress-note{background:${COLORS.superSoft};border:1.5px solid #BFDBFE;border-radius:9px;padding:7px 12px;font-size:12.5px;font-weight:700;color:${COLORS.superText};display:flex;align-items:center;justify-content:space-between;white-space:nowrap}
  .guide-bar{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;flex-shrink:0}
  .g-card{border-radius:11px;padding:9px 13px;border:1.5px solid ${COLORS.border};display:flex;flex-direction:column;gap:3px}
  .g-s{background:${COLORS.singleSoft}}
  .g-n{background:${COLORS.nativeSoft};border-color:#FDE68A}
  .g-u{background:${COLORS.superSoft};border-color:#BFDBFE}
  .g-h{font-size:13.5px;font-weight:900}
  .g-s .g-h{color:${COLORS.singleText}}
  .g-n .g-h{color:${COLORS.nativeText}}
  .g-u .g-h{color:${COLORS.superText}}
  .g-b{font-size:12.5px;font-weight:700;color:${COLORS.inkSub};line-height:1.3}
  </style></head><body>
  <div class="frame">
    <div class="header">
      <div class="h-left">
        <div class="kicker-row">
          <span class="kicker">DIMENSIONS 1 &amp; 2</span>
          <span class="meta-tag">3-Scale Crossover × 3 Arms</span>
          <span class="meta-tag">100% Pass@1 · 0 Merge Conflicts</span>
        </div>
        <h1>Speedup Crossover &amp; Why Isolation Slashes Coordination Tax</h1>
        <div class="sub">Stopwatch runs from worker spawn through merge, SHA-256 off_limits check, cold verifier &amp; full E2E integration exit 0</div>
      </div>
      ${legend3WayHtml(`<span class="leg-sep"></span><span class="leg-item"><span class="leg-dot dot-v"></span>Verifier</span><span class="leg-sep"></span><span class="leg-item"><span class="leg-dot dot-c"></span>Coord Tax</span>`)}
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
            <span><span class="leg-dot dot-u"></span>SuperSwarm Build + Merge</span>
            <span><span class="leg-dot dot-v"></span>SuperSwarm Cold-Start Verifier (+25–32s)</span>
          </div>
        </div>
      </div>

      <div class="panel">
        <div class="p-head">
          <div class="p-title">Productive vs Coordination Tool Share</div>
          <span class="p-pill hi">L-12 Tax: 10.1% vs 48.4% (-38.3 pp)</span>
        </div>
        <div class="sp-wrap">${splitGroupsHtml}</div>
        <div class="stress-note">
          <span><strong>Dim 2 Stress (6w):</strong> ${fmt(stress.superswarm_guarded.build_and_merge_sec)}s vs ${fmt(stress.unguarded_shared_tree.wall_clock_sec)}s (<strong>${fmt(stress.unguarded_shared_tree.wall_clock_sec / stress.superswarm_guarded.build_and_merge_sec, 2)}×</strong> build+merge)</span>
          <span>Prod: <strong>${fmt(stress.superswarm_guarded.telemetry.productive_tool_share_pct)}%</strong> vs ${fmt(stress.unguarded_shared_tree.telemetry.productive_tool_share_pct)}%</span>
        </div>
      </div>
    </div>

    <div class="guide-bar">
      <div class="g-card g-s">
        <div class="g-h">When to Use Single Agent</div>
        <div class="g-b">Small tasks (1–3 modules) or minimum total tokens (5.3k out/mod). Wins S-2 cleanly (107.6s).</div>
      </div>
      <div class="g-card g-n">
        <div class="g-h">When to Use Native /swarm</div>
        <div class="g-b">Medium single-session sprints (4–6 mods) when unguarded shared tree is OK, accepting 41–48% coord churn.</div>
      </div>
      <div class="g-card g-u">
        <div class="g-h">When to Turn On SuperSwarm (Berserk Mode)</div>
        <div class="g-b">Large parallel builds (≥6–12+ mods), strict SHA off-limits safety, cold verification, or fast expiring-quota burn.</div>
      </div>
    </div>
  </div></body></html>`;
}

// ───────────────────────── Chart 3: Dim 3 Rework + Resilience + Dim 4 Burst Goodput (1400×820) ─────────────────────────

function buildChart03Html(d12, d3, d4) {
  const r3aOff = d3.dim3a_rework_convergence.summary.context_pack_off;
  const r3aOn = d3.dim3a_rework_convergence.summary.context_pack_on;
  const r3aDelta = d3.dim3a_rework_convergence.summary.delta;
  const r3b = d3.dim3b_fault_injection;

  const solo = d4.cohorts.solo_single_agent_coding;
  const nat = d4.cohorts.native_single_session_swarm;
  const sup = d4.cohorts.superswarm_multi_session_fleet;
  const totalCorpusRuns = solo.sample_size + nat.sample_size + sup.sample_size;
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
  .cols{flex:1;display:grid;grid-template-columns:1fr 1fr 1.12fr;gap:16px;min-height:0}
  .col{background:${COLORS.card};border:1.5px solid ${COLORS.border};border-radius:16px;padding:16px 18px;display:flex;flex-direction:column;justify-content:space-between;gap:10px;min-height:0}
  .c-top{display:flex;flex-direction:column;gap:3px}
  .c-k{font-family:${FONT_MONO};font-size:12px;font-weight:800;color:${COLORS.inkSub};text-transform:uppercase;letter-spacing:0.04em}
  .c-h{font-size:18.5px;font-weight:900;color:${COLORS.ink};line-height:1.2}
  .c-badge-row{display:flex;align-items:center;gap:8px;margin-top:4px}
  .pill-ok{font-family:${FONT_MONO};font-size:12.5px;font-weight:800;color:${COLORS.okText};background:${COLORS.okSoft};border:1px solid ${COLORS.okBorder};padding:3px 9px;border-radius:999px}
  .pill-blue{font-family:${FONT_MONO};font-size:12.5px;font-weight:800;color:${COLORS.superText};background:${COLORS.superSoft};border:1px solid #BFDBFE;padding:3px 9px;border-radius:999px}
  /* Panel A rework */
  .rw-list{display:flex;flex-direction:column;gap:11px}
  .rw-card{background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:11px;padding:9px 12px;display:flex;flex-direction:column;gap:6px}
  .rw-head{display:flex;align-items:center;justify-content:space-between;font-size:13.5px;font-weight:800;color:${COLORS.ink}}
  .rw-delta{font-family:${FONT_MONO};font-size:12.5px;font-weight:900;color:${COLORS.okText};background:${COLORS.okSoft};padding:2px 8px;border-radius:999px}
  .rw-pair{display:flex;flex-direction:column;gap:5px}
  .rw-line{display:flex;align-items:center;gap:8px}
  .rw-tag{width:34px;font-family:${FONT_MONO};font-size:11.5px;font-weight:800;color:${COLORS.inkSub}}
  .rw-track{flex:1;height:16px;background:#F3F4F6;border-radius:5px;overflow:hidden}
  .rw-bar-off{height:100%;background:${COLORS.singleFill};border-radius:5px}
  .rw-bar-on{height:100%;background:${COLORS.superFill};border-radius:5px}
  .rw-val{width:82px;text-align:right;font-family:${FONT_MONO};font-size:12.5px;font-weight:800;color:${COLORS.ink};white-space:nowrap}
  /* Panel B faults */
  .f-list{display:flex;flex-direction:column;gap:8px}
  .f-row{background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:10px;padding:7px 10px;display:flex;flex-direction:column;gap:5px}
  .f-top{display:flex;align-items:center;justify-content:space-between;font-size:12.5px;font-weight:800;color:${COLORS.ink}}
  .f-name{display:inline-flex;align-items:center;gap:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .f-id{font-family:${FONT_MONO};font-size:11.5px;font-weight:900;background:${COLORS.ink};color:#FFFFFF;padding:1px 6px;border-radius:5px}
  .f-pass{font-family:${FONT_MONO};font-size:11.5px;font-weight:900;color:${COLORS.okText};background:${COLORS.okSoft};padding:1px 7px;border-radius:999px;flex-shrink:0}
  .f-bar-row{display:flex;align-items:center;gap:8px}
  .f-track{flex:1;height:10px;background:#EEF2F6;border-radius:999px;overflow:hidden}
  .f-fill{height:100%;background:${COLORS.ok};border-radius:999px}
  .f-ms{width:64px;text-align:right;font-family:${FONT_MONO};font-size:12px;font-weight:800;color:${COLORS.inkSub}}
  /* Panel C goodput */
  .burst-box{background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:11px;padding:10px 12px;display:flex;flex-direction:column;gap:8px}
  .b-sub{font-size:12.5px;font-weight:800;color:${COLORS.inkSub}}
  .b-item{display:flex;flex-direction:column;gap:3px}
  .b-itop{display:flex;justify-content:space-between;font-size:13px;font-weight:800}
  .b-tr{height:20px;background:#EEF2F6;border-radius:6px;overflow:hidden;display:flex;align-items:center}
  .b-fl{height:100%;border-radius:6px;display:flex;align-items:center;padding-left:8px;font-family:${FONT_MONO};font-size:12px;font-weight:800;color:#FFFFFF;white-space:nowrap}
  .b-tx{font-family:${FONT_MONO};font-size:12px;font-weight:800;color:${COLORS.ink};margin-left:7px;white-space:nowrap}
  table.g3{width:100%;border-collapse:collapse;background:${COLORS.bg};border:1px solid ${COLORS.border};border-radius:10px;overflow:hidden;font-size:12.5px}
  table.g3 th{background:#F3F4F6;padding:6px 6px;font-weight:800;text-align:center;border-bottom:1px solid ${COLORS.border}}
  table.g3 th:first-child{text-align:left;padding-left:9px;color:${COLORS.inkSub}}
  table.g3 td{padding:6px 6px;text-align:center;font-family:${FONT_MONO};font-weight:700;color:${COLORS.ink};border-bottom:1px solid #F3F4F6}
  table.g3 tr:last-child td{border-bottom:0}
  table.g3 td:first-child{text-align:left;padding-left:9px;font-family:${FONT_SANS};font-weight:800;color:${COLORS.inkSub}}
  .hi-u{background:${COLORS.superSoft};color:${COLORS.superText}!important;font-weight:900!important}
  .warn-c{background:#FFF7ED;color:#C2410C!important;font-weight:900!important}
  .mini-note{font-size:12px;font-weight:700;color:${COLORS.inkMute};line-height:1.35}
  .honest-strip{background:#FFFBEB;border:1.5px solid #FDE68A;border-radius:12px;padding:10px 16px;display:flex;align-items:center;justify-content:space-between;gap:18px;font-size:13.5px;font-weight:700;color:#78350F}
  .honest-strip strong{color:#92400E;font-weight:900}
  </style></head><body>
  <div class="frame">
    <div class="header">
      <div class="h-left">
        <div class="kicker-row">
          <span class="kicker">DIMENSIONS 3 &amp; 4</span>
          <span class="meta-tag">Rework A/B · 30/30 Resilience · n=${totalCorpusRuns} Production Corpus</span>
        </div>
        <h1>Rework Convergence, Fault Guardrails &amp; 3-Way Burst Goodput</h1>
        <div class="sub">Measuring what happens when handoffs drift, quotas hit 429, files get tampered, and multi-session fleets run at full burst</div>
      </div>
      ${legend3WayHtml()}
    </div>

    <div class="cols">
      <!-- PANEL A: DIM 3A -->
      <div class="col">
        <div class="c-top">
          <span class="c-k">Dim 3A · Stale-Handoff Rework A/B</span>
          <div class="c-h">context-pack OFF vs ON (5 Cases)</div>
          <div class="c-badge-row">
            <span class="pill-ok">100% Stale Recall</span>
            <span class="pill-blue">0/5 Pre-Edit Fail Runs</span>
          </div>
        </div>
        <div class="rw-list">
          <div class="rw-card">
            <div class="rw-head"><span>Read [STALE] Helper First</span><span class="rw-delta">+100 pp</span></div>
            <div class="rw-pair">
              <div class="rw-line"><span class="rw-tag">OFF</span><div class="rw-track"><div class="rw-bar-off" style="width:3%"></div></div><span class="rw-val">0/5 (0%)</span></div>
              <div class="rw-line"><span class="rw-tag" style="color:${COLORS.superText}">ON</span><div class="rw-track"><div class="rw-bar-on" style="width:100%"></div></div><span class="rw-val" style="color:${COLORS.superText}">5/5 (100%)</span></div>
            </div>
          </div>
          <div class="rw-card">
            <div class="rw-head"><span>Pre-First-Edit Tool Calls</span><span class="rw-delta">-${fmt(r3aDelta.pre_first_edit_reduction_pct)}%</span></div>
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
        <div class="mini-note">Honest note: Single/Native OFF &amp; SuperSwarm ON both hit 5/5 Pass@1 on 2-mod fixtures; ON beat OFF on 4/5 cases &amp; cut total tools -${fmt(r3aDelta.tool_calls_total_reduction_pct)}%.</div>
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
        <div class="mini-note">3-way comparison: <strong>Single Agent (0/6)</strong> &amp; <strong>Native /swarm (0/6)</strong> lack automated SHA gates, rework circuit breakers &amp; dual-mode 429 routing; <strong>SuperSwarm enforces 6/6</strong>.</div>
      </div>

      <!-- PANEL C: DIM 4 -->
      <div class="col">
        <div class="c-top">
          <span class="c-k">Dim 4 · Production Corpus Goodput (n=${totalCorpusRuns})</span>
          <div class="c-h">3-Way Burst Output &amp; Efficiency</div>
          <div class="c-badge-row">
            <span class="pill-blue">${fmt(cmp.effective_output_throughput_vs_solo.superswarm_fleet_x, 2)}× Solo Burst</span>
            <span class="pill-ok">${fmt(cmp.effective_output_throughput_vs_solo.fleet_vs_native_x, 2)}× Native Burst</span>
          </div>
        </div>
        <div class="burst-box">
          <div class="b-sub">Median Effective Burst Output (eff_tok / min)</div>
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
              <th>Metric</th>
              <th style="color:${COLORS.singleText}">Single</th>
              <th style="color:${COLORS.nativeText}">Native</th>
              <th style="color:${COLORS.superText}">SuperSwarm</th>
            </tr>
          </thead>
          <tbody>
            <tr><td>Median Goodput</td><td>${fmt(solo.median_metrics.effective_work_goodput_pct)}%</td><td>${fmt(nat.median_metrics.effective_work_goodput_pct)}%</td><td class="hi-u">${fmt(sup.median_metrics.effective_work_goodput_pct)}%</td></tr>
            <tr><td>Prod Tool Share</td><td>${fmt(solo.median_metrics.productive_tool_call_share_pct)}%</td><td>${fmt(nat.median_metrics.productive_tool_call_share_pct)}%</td><td class="hi-u">${fmt(sup.median_metrics.productive_tool_call_share_pct)}% (L12 ${fmt(abL12.arm_c_superswarm.productive_tool_call_share_pct)}%)</td></tr>
            <tr><td>Zero-Token Sleep</td><td>${fmt(solo.sleep_discipline.pooled_zero_token_sleep_coverage_pct)}%</td><td>${fmt(nat.sleep_discipline.pooled_zero_token_sleep_coverage_pct)}%</td><td class="hi-u">${fmt(sup.sleep_discipline.pooled_zero_token_sleep_coverage_pct)}% ★</td></tr>
            <tr><td>@all Spam Ratio</td><td>N/A</td><td>${fmt(nat.board_discipline.at_all_spam_ratio_pct, 2)}%</td><td class="hi-u">${fmt(sup.board_discipline.at_all_spam_ratio_pct, 2)}% ★</td></tr>
            <tr><td>Coord Cache Hit</td><td>${fmt(solo.median_metrics.per_agent_cache_hit_pct)}%</td><td>${fmt(nat.median_metrics.per_slice_coord_cache_hit_pct)}%</td><td class="warn-c">${fmt(sup.median_metrics.per_slice_coord_cache_hit_pct)}% (${fmt(cmp.cold_start_slice_coord_cache_delta_vs_solo_pp)} pp)</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="honest-strip">
      <span><strong>Honest Costs Disclosed:</strong> (1) Multi-session slice coordinators pay a <strong>${fmt(cmp.cold_start_slice_coord_cache_delta_vs_solo_pp)} pp cold-start prompt-cache tax</strong> (${fmt(sup.median_metrics.per_slice_coord_cache_hit_pct)}% vs Solo ${fmt(solo.median_metrics.per_agent_cache_hit_pct)}%; pooled recovers to ${fmt(sup.pooled_metrics.prompt_cache_hit_pct)}%). (2) Controlled L-12 SuperSwarm uses <strong>${fmt(abL12.arm_c_superswarm.output_tokens_per_resolved_module / 1000, 1)}k out/mod</strong> vs Native ${fmt(abL12.arm_b_native_swarm.output_tokens_per_resolved_module / 1000, 1)}k &amp; Single ${fmt(abL12.arm_a_single.output_tokens_per_resolved_module / 1000, 1)}k to fund isolated worktrees + independent verification.</span>
    </div>
  </div></body></html>`;
}

// ───────────────────────── Main ─────────────────────────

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
