import { escapeHtml } from "../util";

function inline(s: string): string {
  let t = escapeHtml(s);
  const codes: string[] = [];
  t = t.replace(/`([^`]+)`/g, (_m, c) => { codes.push(c); return `\u0000${codes.length - 1}\u0000`; });
  t = t.replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, (_m, alt, src) => /^(https?:|\/)/.test(src) ? `<img src="${src}" alt="${alt}" loading="lazy">` : alt);
  t = t.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_m, txt, href) => {
    const safe = /^(https?:|\/|#|mailto:)/.test(href) ? href : "#";
    const ext = /^https?:/.test(safe) ? ' rel="noopener" target="_blank"' : "";
    return `<a href="${safe}"${ext}>${txt}</a>`;
  });
  t = t.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  t = t.replace(/(^|[^*\w])\*([^*\n]+)\*(?!\w)/g, "$1<em>$2</em>");
  t = t.replace(/(^|\W)_([^_\n]+)_(?!\w)/g, "$1<em>$2</em>");
  t = t.replace(/\u0000(\d+)\u0000/g, (_m, i) => `<code>${codes[Number(i)]}</code>`);
  return t;
}

export function slugId(s: string): string {
  return s.toLowerCase().replace(/<[^>]+>/g, "").replace(/[^a-z0-9çğıöşü]+/gi, "-").replace(/^-|-$/g, "").slice(0, 60);
}

/** Small, safe Markdown → HTML renderer (headings, lists, code, tables, quotes, links). */
export function renderMarkdown(md: string, opts: { stripH1?: boolean } = {}): string {
  const lines = md.replace(/\r\n/g, "\n").split("\n");
  const out: string[] = [];
  let i = 0;
  let firstH1 = true;
  const para: string[] = [];
  const flush = () => { if (para.length) { out.push(`<p>${inline(para.join(" "))}</p>`); para.length = 0; } };
  while (i < lines.length) {
    const l = lines[i];
    const fence = l.match(/^\s*```(\w*)/);
    if (fence) {
      flush();
      const buf: string[] = [];
      i++;
      while (i < lines.length && !/^\s*```/.test(lines[i])) buf.push(lines[i++]);
      i++;
      out.push(`<pre><code${fence[1] ? ` class="lang-${fence[1]}"` : ""}>${escapeHtml(buf.join("\n"))}</code></pre>`);
      continue;
    }
    const h = l.match(/^(#{1,6})\s+(.+?)\s*#*$/);
    if (h) {
      flush();
      const lvl = h[1].length;
      if (lvl === 1 && opts.stripH1 && firstH1) { firstH1 = false; i++; continue; }
      const txt = inline(h[2]);
      out.push(`<h${lvl} id="${slugId(h[2])}">${txt}</h${lvl}>`);
      i++;
      continue;
    }
    if (/^\s*(---|\*\*\*|___)\s*$/.test(l)) { flush(); out.push("<hr>"); i++; continue; }
    if (/^\s*>/.test(l)) {
      flush();
      const buf: string[] = [];
      while (i < lines.length && /^\s*>/.test(lines[i])) buf.push(lines[i++].replace(/^\s*>\s?/, ""));
      out.push(`<blockquote>${renderMarkdown(buf.join("\n"))}</blockquote>`);
      continue;
    }
    if (/^\s*\|.*\|\s*$/.test(l) && i + 1 < lines.length && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1])) {
      flush();
      const cells = (r: string) => {
        const t = r.trim().replace(/^\|/, "").replace(/\|$/, "");
        const out: string[] = [];
        let cur = "", inCode = false;
        for (let k = 0; k < t.length; k++) {
          const ch = t[k];
          if (ch === "\\" && t[k + 1] === "|") { cur += "|"; k++; continue; }
          if (ch === "`") inCode = !inCode;
          if (ch === "|" && !inCode) { out.push(cur.trim()); cur = ""; continue; }
          cur += ch;
        }
        out.push(cur.trim());
        return out;
      };
      const head = cells(l);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) rows.push(cells(lines[i++]));
      out.push(`<table><thead><tr>${head.map((c) => `<th>${inline(c)}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`);
      continue;
    }
    const li = l.match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/);
    if (li) {
      flush();
      const ordered = /\d/.test(li[2]);
      const items: string[] = [];
      while (i < lines.length) {
        const m = lines[i].match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/);
        if (m) { items.push(m[3]); i++; continue; }
        if (/^\s{2,}\S/.test(lines[i]) && items.length) { items[items.length - 1] += " " + lines[i].trim(); i++; continue; }
        break;
      }
      const tag = ordered ? "ol" : "ul";
      out.push(`<${tag}>${items.map((x) => `<li>${inline(x.replace(/^\[( |x)\]\s*/i, (_m, c) => (c.trim() ? "☑ " : "☐ ")))}</li>`).join("")}</${tag}>`);
      continue;
    }
    if (/^\s*$/.test(l)) { flush(); i++; continue; }
    para.push(l.trim());
    i++;
  }
  flush();
  return out.join("\n");
}
