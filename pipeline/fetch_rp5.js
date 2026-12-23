/**
 * fetch_rp5.js —— 从 rp5.ru 下载杭州（机场，WMO 58457）历史地面观测
 *
 * 用法：
 *   node pipeline/fetch_rp5.js 2025-01-01 2025-12-31
 *   node pipeline/fetch_rp5.js 2005-02-01 2026-12-22
 *
 * 数据来自 rp5.ru 的 synop 档案（每 3 小时一条：气温、湿度、气压、风、降水等）。
 * 站点：杭州（机场），WMO 58457，2005-02-01 起有观测。
 * 每次最多取 150 天，分段下载后合并为 raw/hangzhou_synop_<start>_<end>.csv。
 */
"use strict";
const https = require("https");
const zlib = require("zlib");
const querystring = require("querystring");
const fs = require("fs");
const path = require("path");

const ROOT = path.dirname(__dirname);
const RAW = path.join(ROOT, "raw");
const STATION = "58457";
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";

function request(options, body) {
  return new Promise((resolve, reject) => {
    const req = https.request(options, (res) => {
      const chunks = [];
      res.on("data", (c) => chunks.push(c));
      res.on("end", () => resolve({ status: res.statusCode, headers: res.headers, buf: Buffer.concat(chunks) }));
    });
    req.on("error", reject);
    req.on("timeout", () => req.destroy(new Error("timeout")));
    if (body) req.write(body);
    req.end();
  });
}

function fmt(d) { return d.toISOString().slice(0, 10); }
function addDays(d, n) { const x = new Date(d.getTime()); x.setDate(x.getDate() + n); return x; }
function rp5Date(d) { const p = fmt(d).split("-"); return `${p[2]}.${p[1]}.${p[0]}`; }

async function fetchChunk(a, b) {
  // 1) 建立会话
  const g = await request({
    host: "rp5.ru", path: "/Weather_in_the_world", method: "GET", timeout: 30000,
    headers: { "User-Agent": UA, "Accept": "text/html" }
  });
  const cookies = g.headers["set-cookie"] || [];
  const php = (cookies.find((x) => x.startsWith("PHPSESSID=")) || "").split(";")[0];
  if (!php) throw new Error("no PHPSESSID");

  // 2) 提交下载表单
  const data = {
    a_date1: rp5Date(a), a_date2: rp5Date(b),
    f_ed3: "4", f_ed4: "4", f_ed5: "20", f_pe: "1", f_pe1: "2",
    lng_id: "1", wmo_id: STATION
  };
  const body = querystring.stringify(data);
  const p = await request({
    host: "rp5.ru", path: "/responses/reFileSynop.php", method: "POST", timeout: 60000,
    headers: {
      "User-Agent": UA,
      "Accept": "text/html, */*; q=0.01",
      "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
      "Content-Type": "application/x-www-form-urlencoded",
      "Content-Length": Buffer.byteLength(body),
      "Cookie": php + "; located=1; extreme_open=false; tab_synop=1; format=csv; f_enc=utf; lang=en",
      "Origin": "https://rp5.ru",
      "Referer": "https://rp5.ru/Weather_archive_in_Hangzhou_(airport)",
      "X-Requested-With": "XMLHttpRequest"
    }
  }, body);
  const text = p.buf.toString("utf8");
  const m = text.match(/https:\/\/[^\s'"]+\.csv\.gz/);
  if (!m) throw new Error("download url not found: " + text.slice(0, 300));
  return m[0];
}

async function download(url, file) {
  const r = await request({
    host: new URL(url).host, path: new URL(url).pathname, method: "GET", timeout: 120000,
    headers: { "User-Agent": UA, "Referer": "https://rp5.ru/", "Accept": "*/*" }
  });
  if (r.status !== 200) throw new Error("download status " + r.status);
  const data = zlib.gunzipSync(r.buf);
  fs.writeFileSync(file, data);
  return data.length;
}

(async () => {
  const start = new Date(process.argv[2] || "2025-01-01");
  const end = new Date(process.argv[3] || "2025-12-31");
  fs.mkdirSync(path.join(RAW, "rp5"), { recursive: true });
  const parts = [];
  for (let a = new Date(start); a <= end; a = addDays(a, 150)) {
    let b = addDays(a, 149);
    if (b > end) b = end;
    const tag = fmt(a).replace(/-/g, "") + "_" + fmt(b).replace(/-/g, "");
    const file = path.join(RAW, "rp5", `synop_${tag}.csv`);
    if (!fs.existsSync(file)) {
      let url;
      for (let attempt = 1; attempt <= 4; attempt++) {
        try { url = await fetchChunk(a, b); break; } catch (e) {
          console.log(`  ${tag} attempt ${attempt} failed: ${e.message}`);
          await new Promise((r) => setTimeout(r, 4000));
        }
      }
      if (!url) throw new Error("failed chunk " + tag);
      const n = await download(url, file);
      console.log(`  ${tag} -> ${path.basename(file)} ${(n / 1024).toFixed(0)} KB`);
    } else {
      console.log(`  ${tag} exists`);
    }
    parts.push(file);
    await new Promise((r) => setTimeout(r, 1200));
  }
  // 合并（保留注释头，只取第一个文件的注释）
  const out = path.join(RAW, `hangzhou_synop_${fmt(start).replace(/-/g, "")}_${fmt(end).replace(/-/g, "")}.csv`);
  let first = true;
  const chunks = [];
  for (const f of parts) {
    let txt = fs.readFileSync(f, "utf8").replace(/^\uFEFF/, "");
    if (!first) txt = txt.split(/\r?\n/).filter((l) => l && !l.startsWith("#")).join("\n") + "\n";
    chunks.push(txt);
    first = false;
  }
  fs.writeFileSync(out, chunks.join(""));
  console.log("merged:", out, fs.statSync(out).size, "bytes");
})();
