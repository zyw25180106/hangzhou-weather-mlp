/**
 * fetch_metar.js —— 从 rp5.ru 下载杭州萧山机场 METAR 历史观测（ZSHC，半小时一条）
 *
 * 用法：node pipeline/fetch_metar.js 2013-01-01 2026-12-22
 * 输出：raw/metar/metar_<start>_<end>.csv（UTF-8，半角分号分隔）
 * 字段：Local time, T, P0, P, U, DD, Ff, ff10, WW, W'W', c, VV, Td
 */
"use strict";
const https = require("https");
const zlib = require("zlib");
const querystring = require("querystring");
const fs = require("fs");
const path = require("path");

const ROOT = path.dirname(__dirname);
const RAW = path.join(ROOT, "raw");
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";

function request(options, body, binary) {
  return new Promise((resolve, reject) => {
    const req = https.request(options, (res) => {
      const chunks = [];
      res.on("data", (c) => chunks.push(c));
      res.on("end", () => {
        const buf = Buffer.concat(chunks);
        resolve({ status: res.statusCode, headers: res.headers, buf, text: binary ? null : buf.toString("utf8") });
      });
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

async function getUrl(a, b) {
  const g = await request({
    host: "rp5.ru", path: "/Weather_in_the_world", method: "GET", timeout: 30000,
    headers: { "User-Agent": UA, "Accept": "text/html" }
  });
  const cookies = g.headers["set-cookie"] || [];
  const php = (cookies.find((x) => x.startsWith("PHPSESSID=")) || "").split(";")[0];
  if (!php) throw new Error("no PHPSESSID");
  const body = querystring.stringify({
    a_date1: rp5Date(a), a_date2: rp5Date(b),
    f_ed3: "4", f_ed4: "4", f_ed5: "20", f_pe: "1", f_pe1: "2",
    lng_id: "1", metar: "5248", type: "csv"
  });
  const p = await request({
    host: "rp5.ru", path: "/responses/reFileMetar.php", method: "POST", timeout: 60000,
    headers: {
      "User-Agent": UA,
      "Accept": "text/html, */*; q=0.01",
      "Content-Type": "application/x-www-form-urlencoded",
      "Content-Length": Buffer.byteLength(body),
      "Cookie": php + "; located=1; format=csv; f_enc=utf; lang=en",
      "Origin": "https://rp5.ru",
      "Referer": "https://rp5.ru/Weather_archive_in_Hangzhou_(airport),_METAR",
      "X-Requested-With": "XMLHttpRequest"
    }
  }, body);
  const m = p.text.match(/https:\/\/[^\s'"]+\.csv\.gz/);
  if (!m) throw new Error("no download url: " + p.text.slice(0, 200));
  return m[0];
}

async function download(url, file) {
  const u = new URL(url);
  for (let attempt = 1; attempt <= 6; attempt++) {
    try {
      const r = await request({
        host: u.host, path: u.pathname, method: "GET", timeout: 120000,
        headers: { "User-Agent": UA, "Accept": "*/*", "Referer": "https://rp5.ru/" }
      }, null, true);
      if (r.status !== 200) throw new Error("status " + r.status);
      const data = zlib.gunzipSync(r.buf);
      fs.writeFileSync(file, data);
      return data.length;
    } catch (e) {
      console.log(`    download attempt ${attempt} failed: ${e.message}`);
      await new Promise((r) => setTimeout(r, 3000 + attempt * 2000));
    }
  }
  throw new Error("download failed " + url);
}

(async () => {
  const start = new Date(process.argv[2] || "2013-01-01");
  const end = new Date(process.argv[3] || "2026-12-22");
  fs.mkdirSync(path.join(RAW, "metar"), { recursive: true });
  const parts = [];
  for (let a = new Date(start); a <= end; a = addDays(a, 150)) {
    let b = addDays(a, 149);
    if (b > end) b = end;
    const tag = fmt(a).replace(/-/g, "") + "_" + fmt(b).replace(/-/g, "");
    const file = path.join(RAW, "metar", `metar_${tag}.csv`);
    if (!fs.existsSync(file) || fs.statSync(file).size < 1000) {
      let url = null;
      for (let k = 1; k <= 4 && !url; k++) {
        try { url = await getUrl(a, b); } catch (e) {
          console.log(`  ${tag} url attempt ${k}: ${e.message}`);
          await new Promise((r) => setTimeout(r, 3000));
        }
      }
      if (!url) throw new Error("no url " + tag);
      const n = await download(url, file);
      console.log(`  ${tag} ${(n / 1024).toFixed(0)} KB`);
    }
    parts.push(file);
    await new Promise((r) => setTimeout(r, 900));
  }
  const out = path.join(RAW, `hangzhou_metar_${fmt(start).replace(/-/g, "")}_${fmt(end).replace(/-/g, "")}.csv`);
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
