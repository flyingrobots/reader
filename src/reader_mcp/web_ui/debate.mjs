/** A vault edition is data only. A selection never redirects the document request. */
export function editionRoute(hash, path) {
  const params = new URLSearchParams(hash.slice(1)),
    home = /^library\/debates\/([a-z0-9-]+)\.md$/.exec(path);
  const slug = params.get("debate") ?? home?.[1];
  if (
    !slug ||
    !/^[a-z0-9-]{1,80}$/.test(slug) ||
    !path.startsWith("library/") ||
    !path.endsWith(".md")
  )
    return null;
  const index = Number(params.get("item") ?? 0);
  if (!Number.isSafeInteger(index) || index < 0) return null;
  const full = params.get("full");
  return full === "compare" || full === "ruling"
    ? { slug, index, full }
    : { slug, index };
}
export function editionRange(text, { start, end }) {
  if (!start && !end) return null;
  const a = start ? text.indexOf(start) : 0,
    b = end ? text.indexOf(end) : text.length;
  if (a < 0 || b <= a + (start?.length ?? 0))
    throw Error("Missing edition boundary");
  return [a + (start?.length ?? 0), b];
}
const strings = (v) =>
  Array.isArray(v) && v.every((s) => typeof s === "string");
const table = (v) => Array.isArray(v) && v.every(strings);
const views = ["front", "timeline", "compare", "ruling", "replay", "profiles"];
function validItem(x) {
  return (
    x &&
    views.includes(x.view) &&
    typeof x.path === "string" &&
    !x.path.split("/").some((p) => !p || p.startsWith(".")) &&
    /^library\/(?!.*(?:\/\.|\\|\/\/))[^?#]+\.md$/.test(x.path) &&
    typeof x.label === "string" &&
    typeof x.sha === "string" &&
    /^[a-f0-9]{64}$/.test(x.sha) &&
    ["start", "end", "description", "seat", "title", "quote", "kicker"].every(
      (k) => x[k] === undefined || typeof x[k] === "string",
    ) &&
    (!x.note || (strings(x.note) && x.note.length === 3)) &&
    (!x.arc || (table(x.arc) && x.arc.every((row) => row.length === 2))) &&
    (x.round === undefined || Number.isInteger(x.round))
  );
}
export function parseEdition(json, route, doc) {
  const e = JSON.parse(json);
  if (
    !e ||
    !strings([e.title, e.date, e.headline, e.summary]) ||
    [e.intro, e.rulingTitle, e.nextStep].some(
      (field) => field !== undefined && typeof field !== "string",
    ) ||
    !Array.isArray(e.items) ||
    !e.items.every(validItem) ||
    !strings(e.identities) ||
    !Array.isArray(e.seats) ||
    !e.seats.every((s) => s && strings([s.id, s.name, s.model])) ||
    !table(e.cases) ||
    e.cases.some((row) => row.length !== 5) ||
    e.identities.length > 128 ||
    e.identities.some((name) => name.length > 150) ||
    !Array.isArray(e.questions) ||
    !e.questions.every(
      (q) => q && strings([q.label, q.text]) && strings(q.answers),
    )
  )
    throw Error("Invalid debate edition");
  const item = e.items[route.index];
  if (!item || item.path !== doc.path || item.sha !== doc.sha256)
    throw Error("Debate edition needs a matching source revision");
  return { edition: e, item, range: editionRange(doc.text, item) };
}
/** Visual spoiler control only. Preserve source offsets, saved notes and copied originals. */
export function nameMask(names) {
  const aliases = [...new Set(names.filter(Boolean))].sort(
    (a, b) => b.length - a.length,
  );
  if (!aliases.length) return (text) => text;
  const literals = aliases.map((name) =>
    name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s+/gu, "\\s+"),
  );
  const pattern = new RegExp(
    "(?<![\\p{L}\\p{M}\\p{N}])(?:" +
      literals.join("|") +
      ")(?![\\p{L}\\p{M}\\p{N}])",
    "giu",
  );
  return (text) => text.replace(pattern, (match) => "•".repeat(match.length));
}

export function editionChatSource(items, selected) {
  return items.find((item) => item.view === "ruling" && item.label === "Council report") ?? selected;
}
