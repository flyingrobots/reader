import './jail_guard.cjs';
import test from "node:test";
import assert from "node:assert/strict";
import {
  editionRoute,
  editionRange,
  parseEdition,
  nameMask,
} from "../src/reader_mcp/web_ui/debate.mjs";
import { installSpeech } from "../src/reader_mcp/web_ui/speech.mjs";

const path = "library/debates/garden.md",
  sha = "e".repeat(64);
const item = {
  path,
  sha,
  view: "front",
  label: "Lead",
  start: "## Body\n",
  end: "## Appendix",
};
const data = {
  title: "Garden",
  headline: "Flowers",
  date: "Today",
  summary: "A review",
  items: [item],
  identities: ["Eve"],
  seats: [],
  cases: [],
  questions: [],
};
const doc = {
  path,
  sha256: sha,
  text: "🌹\n## Body\nThe article\n## Appendix\nextra",
};
test("only explicit edition paths or valid selection parameters opt in", () => {
  assert.deepEqual(editionRoute("#read=" + path, path), {
    slug: "garden",
    index: 0,
  });
  assert.equal(editionRoute("#read=library/a.md", "library/a.md"), null);
  assert.equal(editionRoute("#read=x&debate=../y", path), null);
  assert.equal(editionRoute("#read=x&debate=y&item=-1", path), null);
  assert.deepEqual(editionRoute("#read=x&debate=y&item=4", "library/a.md"), {
    slug: "y",
    index: 4,
  });
});
test("edition binds to the exact open source, keeps offsets and refuses stale boundaries", () => {
  const parse = (override = {}) =>
    parseEdition(JSON.stringify(data), { index: 0 }, { ...doc, ...override });
  assert.equal(doc.text.slice(...parse().range), "The article\n");
  assert.throws(() => parse({ sha256: "0".repeat(64) }), /revision/);
  assert.throws(() => parse({ path: "library/not-the-same.md" }), /revision/);
  assert.throws(() => editionRange("missing", item), /boundary/);
  assert.throws(
    () =>
      parseEdition(
        JSON.stringify({
          ...data,
          items: [{ ...item, path: "library/../private.md" }],
        }),
        { index: 0 },
        doc,
      ),
    /Invalid/,
  );
});
test("spoiler masking is literal and preserves offsets", () => {
  assert.equal(
    maskNames("Even Eve and X.Y, not XxY", ["Eve", "X.Y"]),
    "Even ••• and •••, not XxY",
  );
});
test("read aloud sends just the article, converting UTF-16 to code points", async () => {
  let sent;
  const speech = installSpeech({
    state: { doc: { ...doc, debateRange: editionRange(doc.text, item) } },
    api: async (_, body) => {
      sent = body;
      return { id: "1" };
    },
    notify() {},
    track() {},
  });
  await speech.send("article");
  assert.equal(sent.scope, "selection");
  assert.equal(
    [...doc.text].slice(sent.start, sent.end).join(""),
    "The article\n",
  );
  assert.equal(sent.source_sha256, sha);
});
test("from here cannot cross an edition boundary", async () => {
  const sent = [];
  let start = 4;
  const speech = installSpeech({
    state: { doc: { ...doc, debateRange: editionRange(doc.text, item) } },
    reading: { capture: () => ({ source_offset: start }) },
    api: async (_, body) => {
      sent.push(body);
      return { id: "1" };
    },
    notify() {},
    track() {},
  });
  await speech.send("from");
  assert.equal(sent[0].scope, "selection");
  assert.equal(
    [...doc.text].slice(sent[0].start, sent[0].end).join(""),
    "The article\n",
  );
  start = sent[0].start + 4;
  await speech.send("from");
  assert.equal(
    [...doc.text].slice(sent[1].start, sent[1].end).join(""),
    "article\n",
  );
  start = sent[0].end;
  await speech.send("from");
  assert.equal(sent.length, 2);
});
test("visual masking handles non-ASCII names, punctuation and longer aliases", () => {
  assert.equal(
    maskNames("Zoë met 李 and @Fox. Zoëlla stayed.", ["Zoë", "李", "@Fox"]),
    "••• met • and ••••. Zoëlla stayed.",
  );
  assert.equal(maskNames("Green Fox", ["Green", "Green Fox"]), "•••••••••");
});
function maskNames(text, names) {
  return nameMask(names)(text);
}

test("mask wrapped aliases without changing source offsets", () => {
  const mask = nameMask(["Zoë Smith"]);
  for (const gap of ["\n", "  ", "\t", "\r\n  ", "\u00a0"]) {
    const name = "Zoë" + gap + "Smith";
    assert.equal(mask(name + "."), "•".repeat(name.length) + ".");
    assert.equal(mask(name + "son"), name + "son");
  }
});

test("overview chat uses the selected source unless a council report exists", async () => {
  const { editionChatSource } = await import("../src/reader_mcp/web_ui/debate.mjs");
  const report = { view: "ruling", label: "Council report", path: "library/report.md" };
  for (const view of ["compare", "ruling"]) {
    const selected = { ...item, view };
    assert.equal(editionChatSource([selected], selected), selected);
    assert.equal(editionChatSource([selected, report], selected), report);
  }
});
