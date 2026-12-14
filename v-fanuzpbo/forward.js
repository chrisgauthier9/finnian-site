/* Page-forwarding detector for the hub (editor, grid, compare). Reads a page's OWN source and says whether it forwards visitors somewhere right now.
   Counts: a dated  if (Date.now() < Date.parse("ISO")) location.replace("url")  (active until the date), an undated top-level location
   redirect, and <meta http-equiv="refresh">. Does NOT count: redirects inside functions or click handlers, anything under an unreadable
   condition, anything inside <noscript> or comments. Worked out at view time from the clock, so a dated forward drops away by itself.
   FWD.detect(html, nowMs) -> null | {to, host, until (ms or null), kind, active}.  Tested with node: node v-fanuzpbo/tools/test_forward.js */
(function (root) {
  var REPO = "https://raw.githubusercontent.com/chrisgauthier9/finnian-site/";
  function scan(js) {   // comments -> spaces, strings kept; records brace blocks with their header text
    var out = "", i = 0, n = js.length, blocks = [], stack = [];
    while (i < n) {
      var c = js[i], d = js[i + 1];
      if (c === "/" && d === "/") { while (i < n && js[i] !== "\n") { out += " "; i++ } continue }
      if (c === "/" && d === "*") { var e = js.indexOf("*/", i + 2); e = e < 0 ? n : e + 2; while (i < e) { out += js[i] === "\n" ? "\n" : " "; i++ } continue }
      if (c === '"' || c === "'" || c === "`") { var q = c; out += c; i++; while (i < n && js[i] !== q) { if (js[i] === "\\") { out += js[i++] } out += js[i++] } out += q; i++; continue }
      if (c === "{") { var h = out.replace(/\s+$/, ""); stack.push({ open: out.length, header: h.slice(-160) }) }
      if (c === "}" && stack.length) { var b = stack.pop(); b.close = out.length; blocks.push(b) }
      out += c; i++;
    }
    stack.forEach(function (b) { b.close = out.length; blocks.push(b) });
    return { text: out, blocks: blocks };
  }
  var TIMER = /\b(?:setTimeout|setInterval)\s*\(\s*(?:function\s*[\w$]*\s*\([^)]*\)|\(\s*\)\s*=>|[\w$]+\s*=>)\s*$/;
  var FN = /(?:\bfunction\b[^{};]*|=>)\s*$/;
  var DATED = /\bif\s*\(\s*Date\.now\(\)\s*<\s*(?:Date\.parse\(\s*(["'])([^"']+)\1\s*\)|new\s+Date\(\s*(["'])([^"']+)\3\s*\)(?:\.getTime\(\))?)\s*\)\s*$/;
  // what guards a statement, read from the text just before it: {until:ms} | {} unconditional | null unreadable/conditional
  function guard(pre) {
    pre = pre.replace(/\s+$/, "");
    var m = DATED.exec(pre);
    if (m) { var t = Date.parse(m[2] || m[4]); return isNaN(t) ? null : { until: t } }
    if (/(?:\)|\belse|&&|\|\||\?|:|=)$/.test(pre)) return null;   // some other if/while/ternary: a conditional script, not a plain redirect
    return {};
  }
  function fromScript(js) {
    var s = scan(js), t = s.text, re = /(?<![\w$.])(?:(?:window|self|top|document)\s*\.\s*)?location\s*(?:\.\s*(?:replace|assign)\s*\(\s*(["'])([^"'\\\n]+)\1\s*\)|(?:\.\s*href)?\s*=(?!=)\s*(["'])([^"'\\\n]+)\3)/g, m, found = [];
    while ((m = re.exec(t))) {
      var idx = m.index, to = m[2] || m[4];
      var enc = s.blocks.filter(function (b) { return b.open < idx && idx < b.close }).sort(function (a, b) { return a.open - b.open });
      var bad = false, timer = false;
      enc.forEach(function (b) { if (FN.test(b.header)) { if (TIMER.test(b.header)) timer = true; else bad = true } });
      var pre = t.slice(0, idx).replace(/\s+$/, "");
      if (/=>$/.test(pre) && !TIMER.test(pre)) bad = true;
      if (bad) continue;
      var g;
      if (/\)\s*$/.test(pre) || /\belse$/.test(pre)) g = guard(pre);                      // if (...) location.replace(...)  without braces
      else if (enc.length && !timer) g = guard(enc[enc.length - 1].header);                 // inside an if-block: judge the block's header
      else g = {};
      if (timer && enc.length && !/(?:\)|else)\s*$/.test(pre)) g = g || {};
      if (!g) continue;
      found.push({ to: to, until: g.until == null ? null : g.until, kind: "script" });
    }
    return found;
  }
  function detect(html, nowMs) {
    var h = String(html).replace(/<!--[\s\S]*?-->/g, "").replace(/<noscript\b[\s\S]*?<\/noscript>/gi, "");
    var cands = [], m, re = /<script\b([^>]*)>([\s\S]*?)<\/script>/gi;
    while ((m = re.exec(h))) {
      if (/\bsrc\s*=/i.test(m[1])) continue;
      var ty = /\btype\s*=\s*["']?([^"'\s>]+)/i.exec(m[1]); if (ty && !/javascript|module/i.test(ty[1])) continue;
      cands = cands.concat(fromScript(m[2]));
    }
    var mr = /<meta\b[^>]*http-equiv\s*=\s*["']?refresh["']?[^>]*>/i.exec(h);
    if (mr) { var c = /content\s*=\s*["']([^"']*)["']/i.exec(mr[0]), u = c && /^\s*\d+\s*;\s*url\s*=\s*['"]?([^'"]+)/i.exec(c[1]); if (u) cands.push({ to: u[1].trim(), until: null, kind: "meta" }) }
    var now = nowMs == null ? Date.now() : nowMs, best = null;
    cands.forEach(function (x) { x.active = x.until == null || now < x.until; if (!best || (x.active && !best.active)) best = x });
    if (!best) return null;
    var host = "";
    try { var u2 = new URL(best.to, "https://finnian.ca/"); host = u2.hostname === "finnian.ca" ? u2.pathname : u2.hostname.replace(/^www\./, "") } catch (e) { host = best.to }
    best.host = host; return best;
  }
  function fmt(ms) {   // Toronto, e.g. "Dec 18, 12:00 am"
    return new Date(ms).toLocaleString("en-US", { timeZone: "America/Toronto", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }).replace(/ ?([AP])M$/, function (a, p) { return " " + p.toLowerCase() + "m" }).replace(/\s+/g, " ");
  }
  function load(file, ref) {   // raw source from GitHub (public repo); ref = branch, tag or commit; resolves null when it cannot be read
    return fetch(REPO + encodeURI(ref) + "/" + encodeURI(file)).then(function (r) { return r.ok ? r.text() : null }).catch(function () { return null });
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c] }) }
  // markup for the card; past = was forwarding while that version was live
  function card(f, past) {
    var href = new URL(f.to, "https://finnian.ca/").href;
    return '<div class="fwd"><p class="fwd-k">' + (past ? "This page forwarded to" : "This page forwards to") + '</p><a class="fwd-a" href="' + esc(href) + '" target="_blank" rel="noopener">' + esc(href) + '</a>' +
      (f.until != null ? '<p class="fwd-u">until ' + esc(fmt(f.until)) + '</p>' : "") + '</div>';
  }
  var api = { detect: detect, fmt: fmt, load: load, card: card, esc: esc };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.FWD = api;
})(typeof window !== "undefined" ? window : this);
