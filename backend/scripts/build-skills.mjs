// Builds src/generated/skills.json from a QJar~Coder BrainKit directory.
// Usage: node scripts/build-skills.mjs <path-to-BrainKit-dir>
import fs from "node:fs";
import path from "node:path";

const src = process.argv[2] || "../skills/QJar-Coder-BrainKit-3.7";
const out = path.join(path.dirname(new URL(import.meta.url).pathname), "..", "src", "generated", "skills.json");
const manifest = JSON.parse(fs.readFileSync(path.join(src, "MANIFEST.json"), "utf8"));
const version = manifest.version || "3.7.0";

const CATS = {
  commands: { cat: "command", tr: "Komutlar", en: "Commands" },
  workflows: { cat: "workflow", tr: "İş akışları", en: "Workflows" },
  modules: { cat: "module", tr: "Uzmanlık modülleri", en: "Specialist modules" },
  core: { cat: "core", tr: "Çekirdek", en: "Core" },
  policies: { cat: "policy", tr: "Politikalar", en: "Policies" },
  runtime: { cat: "runtime", tr: "Çalışma zamanı", en: "Runtime" },
  integrations: { cat: "integration", tr: "Entegrasyonlar", en: "Integrations" },
  templates: { cat: "template", tr: "Şablonlar", en: "Templates" },
  memory: { cat: "memory", tr: "Hafıza", en: "Memory" },
  schemas: { cat: "schema", tr: "Şemalar", en: "Schemas" },
  examples: { cat: "example", tr: "Örnekler", en: "Examples" },
};

const slugify = (s) => s.toLowerCase().replace(/\.(md|json)$/, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const skills = [];

function summarize(body) {
  const lines = body.split(/\r?\n/).map((l) => l.replace(/^\s*>\s?/, ""));
  const paras = [];
  let cur = [];
  for (const l of lines) {
    if (/^\s*#/.test(l) || /^\s*$/.test(l)) { if (cur.length) { paras.push(cur.join(" ")); cur = []; } continue; }
    if (/^\s*([-*]|\d+\.)\s/.test(l) && !cur.length) { paras.push(l.replace(/^\s*([-*]|\d+\.)\s/, "")); continue; }
    cur.push(l.trim());
  }
  if (cur.length) paras.push(cur.join(" "));
  const p = (paras.find((x) => x.length > 30) || paras[0] || "").replace(/[`*_]/g, "");
  return p.length > 220 ? p.slice(0, 217).replace(/\s+\S*$/, "") + "…" : p;
}

for (const [dir, info] of Object.entries(CATS)) {
  const d = path.join(src, dir);
  if (!fs.existsSync(d)) continue;
  for (const f of fs.readdirSync(d).sort()) {
    if (!/\.(md|json)$/.test(f)) continue;
    let body = fs.readFileSync(path.join(d, f), "utf8");
    const isJson = f.endsWith(".json");
    const h1 = body.match(/^#\s+(.+)$/m);
    let title = h1 ? h1[1].trim() : f.replace(/\.(md|json)$/, "").replace(/[_-]+/g, " ");
    if (isJson) {
      try { const j = JSON.parse(body); title = j.title || title; } catch {}
      body = "# " + title + "\n\n```json\n" + body.trim() + "\n```\n";
    }
    if (!h1 && !isJson) title = title.replace(/\b\w/g, (c) => c.toUpperCase());
    const name = slugify(f);
    skills.push({
      id: `brainkit/${dir}/${f}`,
      slug: `${info.cat}-${name}`,
      title,
      category: info.cat,
      category_tr: info.tr,
      category_en: info.en,
      summary: summarize(isJson ? "JSON schema " + title : body.replace(/^#\s+.+$/m, "")) || `${info.en.replace(/s$/, "")}: ${title}`,
      version,
      source: "builtin",
      path: `${dir}/${f}`,
      body,
    });
  }
}
// The root brain file as one big skill
const brain = path.join(src, "brain.md");
if (fs.existsSync(brain)) {
  const body = fs.readFileSync(brain, "utf8");
  skills.unshift({ id: "brainkit/brain.md", slug: "brain", title: "QJar~Coder Brain 3.7", category: "brain", category_tr: "Beyin", category_en: "Brain", summary: summarize(body.replace(/^#\s+.+$/m, "")), version, source: "builtin", path: "brain.md", body });
}
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, JSON.stringify({ version, generated_at: new Date().toISOString(), skills }));
console.log(`wrote ${skills.length} skills to ${out} (${(fs.statSync(out).size / 1024).toFixed(0)} KB)`);
