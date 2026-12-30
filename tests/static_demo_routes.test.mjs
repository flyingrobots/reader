import './jail_guard.cjs';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import {runInNewContext} from 'node:vm';

const shim = readFileSync(new URL('../src/reader_mcp/web_ui/static-demo.js', import.meta.url), 'utf8');

function mountedDemo(base) {
  const location = new URL(base, 'https://demo.example/');
  const document = {
    querySelector: () => ({content: JSON.stringify({base})}),
    readyState: 'loading',
    addEventListener() {},
  };
  // The static host serves only the two exported JSON files. Any other request is observable.
  const files = new Map([
    [new URL('data/manifest.json', location).href, {routes: {'["/api/library",[]]': ['library', 200]}}],
    [new URL('data/r/library.json', location).href, {works: ['Recorded work']}],
  ]);
  const window = {
    async fetch(input) {
      const url = new URL(input, location).href;
      return files.has(url) ? Response.json(files.get(url)) : Response.json({forwarded: url}, {status: 404});
    },
  };
  runInNewContext(shim, {window, document, location, URL, Response, EventTarget, HTMLImageElement: class {}});
  return window;
}

for (const [base, request] of [
  ['/', 'api/library'],
  ['/reader/', 'api/library'],
  ['/café/', '/caf%C3%A9/api/library'],
  ['/docs/café/', 'api/library'],
  ['/docs/caf%C3%A9/', '/docs/café/api/library'],
]) {
  test(`static demo at ${base} replays the library for ${request}`, async () => {
    const response = await mountedDemo(base).fetch(request);
    assert.equal(response.status, 200);
    assert.deepEqual((await response.json()).works, ['Recorded work']);
  });
}

for (const request of [
  'https://demo.example/docs/caf%C3%A9api/library',
  'https://demo.example/docs/caf%C3%A9-extra/api/library',
  'https://other.example/docs/caf%C3%A9/api/library',
]) {
  test(`static demo at /docs/café/ leaves ${request} to the host`, async () => {
    const response = await mountedDemo('/docs/café/').fetch(request);
    assert.deepEqual(await response.json(), {forwarded: request});
  });
}
