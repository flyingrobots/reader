import './jail_guard.cjs';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {test} from 'node:test';
import {fileURLToPath} from 'node:url';

const fixture = fileURLToPath(new URL('./fixtures/path_prefix.cjs', import.meta.url));
const suite = fileURLToPath(new URL('./web_path_prefix.cjs', import.meta.url));

function run(status, fault = '') {
  // Make a late handler observable even when the suite eventually catches the rejection.
  const result = spawnSync(process.execPath, ['--unhandled-rejections=warn', suite], {
    env: {...process.env, READER_PYTHON: fixture, READER_PLAYWRIGHT: fixture,
      PREFIX_SEEN_STATUS: String(status), PREFIX_FAULT: fault},
    encoding: 'utf8', timeout: 8000,
  });
  assert.ifError(result.error);
  assert.doesNotMatch(result.stderr, /UnhandledPromiseRejection|PromiseRejectionHandled/);
  assert.match(result.stderr, /browser closed/);
  assert.match(result.stderr, /fixture closed/);
  return result;
}

for (const status of [300, 403, 500]) {
  test(`POST /reader/api/seen reports HTTP ${status} even with a visible heading`, () => {
    const {status: exit, stdout, stderr} = run(status);
    assert.equal(exit, 1, stdout + stderr);
    assert.match(stderr, new RegExp(`POST /reader/api/seen.*${status}`));
  });
}

for (const fault of ['missing', 'lookalikes']) {
  test(`a missing seen POST fails cleanly during reload (${fault})`, () => {
    const {status, stdout, stderr} = run(200, fault);
    assert.equal(status, 1, stdout + stderr);
    assert.match(stderr, /POST \/reader\/api\/seen/);
    assert.match(stderr, /synthetic response timeout/);
  });
}

test('the library opens before the article with an accepted seen POST', () => {
  const {status, stderr} = run(204);
  assert.equal(status, 0, stderr);
  assert.match(stderr, /library visible[\s\S]*heading visible/);
});

test('a browser close error still releases the proxy and fixture', () => {
  const {status, stderr} = run(200, 'close');
  assert.equal(status, 1, stderr);
  assert.match(stderr, /synthetic close failure/);
});

test('a browser close failure preserves the rejected seen status', () => {
  const {status, stderr} = run(403, 'close');
  assert.equal(status, 1, stderr);
  assert.match(stderr, /POST \/reader\/api\/seen.*403/);
  assert.match(stderr, /synthetic close failure/);
});
