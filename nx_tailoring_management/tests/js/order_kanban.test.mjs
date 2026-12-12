import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { SourceTextModule, SyntheticModule } from 'node:vm';

const registered = [];
const native = { Model: class {
    config = { context: { hide_cancelled: true, lang: 'en_US' } };
    load(params) { this.loaded = params; return Promise.resolve(params); }
} };
const modules = {
    '@web/core/registry': { registry: { category: () => ({ add: (...args) => registered.push(args) }) } },
    '@web/core/l10n/translation': { _t: value => value },
    '@web/views/kanban/kanban_header': { KanbanHeader: class {} },
    '@web/views/kanban/kanban_renderer': { KanbanRenderer: class { static components = {}; } },
    '@web/views/kanban/kanban_view': { kanbanView: native },
};
const module = new SourceTextModule(await readFile(new URL('../../static/src/js/order_kanban.js', import.meta.url), 'utf8'));
await module.link(name => new SyntheticModule(Object.keys(modules[name]), function () {
    for (const [key, value] of Object.entries(modules[name])) this.setExport(key, value);
}));
await module.evaluate();
const Model = module.namespace.TailoringKanbanModel;
const Header = module.namespace.TailoringKanbanHeader;

test('Only the scoped tailoring board includes cancelled orders and preserves native loading', async () => {
    assert.equal(registered[0][0], 'nx_tailoring_kanban');
    assert.equal(registered[0][1].Model, Model);
    assert.equal(native.Model.prototype.load, Object.getPrototypeOf(Model.prototype).load);
    const model = new Model();
    const result = await model.load({ domain: [['state', '=', 'cancelled']] });
    assert.deepEqual(result.context, { hide_cancelled: true, lang: 'en_US', include_cancelled: true });
    assert.deepEqual(result.domain, [['state', '=', 'cancelled']]);
    assert.equal(result.context.active_test, undefined);
});

test('Reloads and archived searches retain their contexts without mutating input', async () => {
    const model = new Model();
    const context = { active_test: false, lang: 'ur_PK' };
    await model.load({ context });
    assert.deepEqual(model.loaded.context, {
        hide_cancelled: true, lang: 'ur_PK', active_test: false, include_cancelled: true,
    });
    assert.deepEqual(context, { active_test: false, lang: 'ur_PK' });
    await model.load();
    assert.equal(model.loaded.context.include_cancelled, true);
});

test('TailoringKanbanHeader formats stage labels with record counts and maps done to Stitched Suits', () => {
    const header = new Header();
    header.group = {
        groupByField: { name: 'state' },
        value: 'done',
        displayName: 'Done',
        count: 2,
    };
    assert.equal(header.isStateGroup, true);
    assert.equal(header.stageKey, 'done');
    assert.equal(header.stageLabel, 'Stitched Suits (2)');

    header.group = {
        groupByField: { name: 'state' },
        value: 'pending',
        displayName: 'Pending',
        count: 4,
    };
    assert.equal(header.stageKey, 'pending');
    assert.equal(header.stageLabel, 'Pending (4)');

    header.group = {
        groupByField: { name: 'state' },
        value: 'stitching',
        displayName: 'Stitching',
        count: 0,
    };
    assert.equal(header.stageKey, 'stitching');
    assert.equal(header.stageLabel, 'Stitching (0)');

    header.group = {
        groupByField: { name: 'partner_id' },
        displayName: 'Customer Group',
        count: 5,
    };
    assert.equal(header.isStateGroup, false);
    assert.equal(header.stageKey, '');
    assert.equal(header.stageLabel, 'Customer Group');
});
