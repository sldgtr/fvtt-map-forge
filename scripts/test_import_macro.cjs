// Exercise user-run importer control flow; does not simulate Foundry schema validation.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const code = fs.readFileSync(path.join(root, 'resources/import-adventure.js'), 'utf8');
const payload = JSON.parse(fs.readFileSync(path.join(root, 'release-v3/冒险导出示例-Foundry14/adventure.json'), 'utf8'));
async function run(collision, confirm) {
  const calls = [];
  const errors = [];
  let input;
  let finished;
  const complete = new Promise(resolve => { finished = resolve; });
  const makeClass = type => class {
    constructor(data) { this.data = data; }
    validate() { calls.push(`validate-${type}`); }
    static async createDocuments(rows, options) {
      assert.equal(options.keepId, true);
      calls.push(`create-${type}`);
      return rows;
    }
  };
  const context = {
    game: { user: {isGM: true}, release: {generation: 14},
      journal: new Map(collision ? [[payload.journals[0]._id, {}]] : []), scenes: new Map() },
    CONFIG: {JournalEntry: {documentClass: makeClass('journal')}, Scene: {documentClass: makeClass('scene')}},
    Dialog: {confirm: async () => {calls.push('confirm'); return confirm;}},
    ui: {notifications: {error: text => errors.push(text), info: () => {}}},
    console: {error: () => {}},
    document: {createElement: () => {
      input = {files: [{text: async () => JSON.stringify(payload)}], click: () => input.onchange().then(finished)};
      return input;
    }}
  };
  vm.runInNewContext(code, context);
  await complete;
  return {calls, errors};
}
(async () => {
  const accepted = await run(false, true);
  assert.deepEqual(accepted.calls.filter(c => c.startsWith('create')), ['create-journal', 'create-scene']);
  assert.equal(accepted.errors.length, 0);
  const collision = await run(true, true);
  assert.equal(collision.calls.some(c => c.startsWith('create')), false);
  assert.match(collision.errors[0], /ID collision/);
  const cancelled = await run(false, false);
  assert.equal(cancelled.calls.some(c => c.startsWith('create')), false);
  const report = {passed: true, checks: ['keepId and creation order', 'collision abort before writes', 'cancel performs no writes'], actualFoundrySchemaValidated: false};
  fs.writeFileSync(path.join(root, 'test-output/v3-import-macro.json'), JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report, null, 2));
})().catch(error => { console.error(error); process.exitCode = 1; });
