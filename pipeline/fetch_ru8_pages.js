/**
 * fetch_ru8_pages.js —— 通过镜像 ru8.rp5.ru 的 30 天归档页抓取杭州机场历史观测
 *
 * 用法：node pipeline/fetch_ru8_pages.js 2020-12-21 2021-01-31 ...
 * 每个日期参数是“归档期末日”，页面返回末日往前 30 天的数据。
 * 输出：raw/ru8/archive_<YYYYMMDD>.html
 */
"use strict";
const https = require("https");
const querystring = require("querystring");
const fs = require("fs");
const path = require("path");

const ROOT = path.dirname(__dirname);
const RAW = path.join(ROOT, "raw", "ru8");
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";
const PATH = "/Weather_archive_in_Hangzhou_%28airport%29";
const jar = {};

function cookieHeader() { return Object.entries(jar).map(([k, v]) => k + "=" + v).join("; "); }
function addCookies(res) {
  (res.headers["set-cookie"] || []).forEach((c) => {
    const kv = c.split(";")[0];
    const i = kv.indexOf("=");
    jar[kv.slice(0, i)] = kv.slice(i + 1);
  });
}
function req(o, body) {
  return new Promise((resolve, reject) => {
    const q = https.request(o, (r) => {
      let d = "";
      r.setEncoding("utf8");
      r.on("data", (c) => (d += c));
      r.on("end", () => { addCookies(r); resolve({ status: r.statusCode, headers: r.headers, text: d }); });
    });
    q.on("error", reject);
    q.on("timeout", () => q.destroy(new Error("timeout")));
    if (body) q.write(body);
    q.end();
  });
}

(async () => {
  fs.mkdirSync(RAW, { recursive: true });
  const ends = process.argv.slice(2);
  if (!ends.length) {
    console.log("usage: node pipeline/fetch_ru8_pages.js YYYY-MM-DD [...]");
    process.exit(1);
  }
  // 先拿 session
  const first = await req({
    host: "ru8.rp5.ru", path: PATH, method: "GET", timeout: 30000,
    headers: { "User-Agent": UA, "Accept": "text/html" }
  });
  console.log("home", first.status, first.text.length, cookieHeader().slice(0, 60));
  for (const end of ends) {
    const [y, m, d] = end.split("-");
    const arch = `${d}.${m}.${y}`;
    const body = querystring.stringify({ ArchDate: arch, pe: "30", lang: "en", time_zone_add: "8" });
    let p;
    try {
      p = await req({
        host: "ru8.rp5.ru", path: PATH, method: "POST", timeout: 60000,
        headers: {
          "User-Agent": UA, "Accept": "text/html",
          "Content-Type": "application/x-www-form-urlencoded",
          "Content-Length": Buffer.byteLength(body),
          "Cookie": cookieHeader(), "Origin": "https://ru8.rp5.ru",
          "Referer": "https://ru8.rp5.ru" + PATH
        }
      }, body);
    } catch (e) {
      console.log(end, "POST ERR", e.message);
      continue;
    }
    let html = p.text;
    if (p.status >= 300 && p.status < 400 && p.headers.location) {
      const u = new URL(p.headers.location, "https://ru8.rp5.ru");
      try {
        const g = await req({
          host: u.host, path: u.pathname + u.search, method: "GET", timeout: 60000,
          headers: { "User-Agent": UA, "Accept": "text/html", "Cookie": cookieHeader() }
        });
        html = g.text;
      } catch (e) { console.log(end, "GET2 ERR", e.message); continue; }
    }
    const f = path.join(RAW, `archive_${end.replace(/-/g, "")}.html`);
    fs.writeFileSync(f, html);
    console.log(end, p.status, html.length, "->", path.basename(f));
    await new Promise((r) => setTimeout(r, 2500));
  }
})();
