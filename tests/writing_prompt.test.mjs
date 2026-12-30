import './jail_guard.cjs';
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {installWritingPrompts} from '../src/reader_mcp/web_ui/writing-prompt.mjs';

test('reopening a failed prompt identifies the previous attempt without asking again', async t => {
  const task = {id: 'first', state: 'failed', error: 'Check the voice in voices.json.'};
  const voice = {name: 'Architect', runnable: true};
  let model, generations = 0;
  const controller = installWritingPrompts({
    document: () => ({path: 'library/article.md', kind: '.md', sha256: 'current'}),
    participant: () => 'Reader', mode() {}, available: () => null,
    mount(value) { model = value; return {destroy() {}}; },
    async api(_path, body) {
      if (body) generations++;
      return {task: generations ? task : null, voices: [voice], default_voice: voice.name};
    },
  });
  t.after(() => controller.destroy());
  await controller.open();
  assert.equal(model.getSnapshot().error, task.error);
  controller.close();
  await controller.open();
  assert.equal(generations, 1);
  assert.equal(model.getSnapshot().error, 'Previous attempt failed. Reader hasn’t tried again. ' + task.error);
  controller.close();
  task.state = 'done';
  await controller.open();
  assert.equal(model.getSnapshot().error, '');
  assert.equal(generations, 1);
});
