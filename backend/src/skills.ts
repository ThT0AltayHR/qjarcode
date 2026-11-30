import data from "./generated/skills.json";

export interface Skill {
  id: string; slug: string; title: string; category: string; category_tr: string; category_en: string;
  summary: string; version: string; source: string; path: string; body: string;
}

export const SKILLS: Skill[] = (data as any).skills;
export const SKILLS_VERSION: string = (data as any).version;
const bySlug = new Map(SKILLS.map((s) => [s.slug, s]));

export const CATEGORY_ORDER = ["brain", "command", "workflow", "module", "core", "policy", "runtime", "integration", "template", "memory", "schema", "example"];

export function meta(s: Skill) {
  const { body, ...m } = s;
  return m;
}
export function listSkills(category?: string) {
  return SKILLS.filter((s) => !category || s.category === category).map(meta);
}
export function findSkill(slug: string): Skill | undefined {
  return bySlug.get(slug) || SKILLS.find((s) => s.id === slug || s.path === slug);
}
export function searchSkills(q: string, limit = 50) {
  const terms = q.toLowerCase().split(/\s+/).filter(Boolean).slice(0, 8);
  if (!terms.length) return [];
  const scored = SKILLS.map((s) => {
    const t = s.title.toLowerCase(), sl = s.slug, sum = s.summary.toLowerCase(), b = s.body.toLowerCase();
    let score = 0;
    for (const term of terms) {
      if (sl.includes(term)) score += 8;
      if (t.includes(term)) score += 10;
      if (sum.includes(term)) score += 4;
      if (s.category.includes(term)) score += 3;
      const n = b.split(term).length - 1;
      if (n) score += Math.min(6, n);
      else if (!t.includes(term) && !sum.includes(term) && !sl.includes(term)) score -= 5;
    }
    return { s, score };
  }).filter((x) => x.score > 0);
  scored.sort((a, b) => b.score - a.score);
  return scored.slice(0, limit).map((x) => ({ ...meta(x.s), score: x.score }));
}
