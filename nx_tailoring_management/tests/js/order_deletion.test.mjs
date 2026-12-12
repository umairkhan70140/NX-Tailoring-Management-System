import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { SourceTextModule, SyntheticModule } from 'node:vm';

async function setup(model = 'tailoring.order') {
    const calls = [], actions = [];
    class Controller { setup() { this.deleteRecordsWithConfirmation = () => 'native'; } }
    const controllers = [class extends Controller {}, class extends Controller {}, class extends Controller {}];
    const services = {
        orm: { call: async (...args) => { calls.push(args); return { type: 'ir.actions.act_window' }; } },
        action: { doAction: async value => actions.push(value) },
    };
    const modules = {
        '@web/core/utils/patch': { patch: (target, extension) => {
            Object.setPrototypeOf(extension, { setup: target.setup });
            Object.defineProperties(target, Object.getOwnPropertyDescriptors(extension));
        } },
        '@web/core/utils/hooks': { useService: name => services[name] },
        '@web/views/form/form_controller': { FormController: controllers[0] },
        '@web/views/list/list_controller': { ListController: controllers[1] },
        '@web/views/kanban/kanban_controller': { KanbanController: controllers[2] },
    };
    const moduleCode = new SourceTextModule(await readFile(new URL('../../static/src/js/order_deletion.js', import.meta.url), 'utf8'));
    await moduleCode.link(name => new SyntheticModule(Object.keys(modules[name]), function () {
        for (const [key, value] of Object.entries(modules[name])) this.setExport(key, value);
    }));
    await moduleCode.evaluate();
    return { controllers: controllers.map(Type => {
        const result = new Type(); result.props = { resModel: model };
        result.model = { root: { getResIds: async selected => { assert.equal(selected, true); return [8, 9]; } } };
        result.setup(); return result;
    }), calls, actions, services };
}

test('Form, list and kanban deletion open the same server confirmation for selected records', async () => {
    const { controllers, calls, actions } = await setup();
    await controllers[0].deleteRecordsWithConfirmation({}, [{ resId: 5 }]);
    await controllers[1].deleteRecordsWithConfirmation({});
    await controllers[2].deleteRecordsWithConfirmation({}, [{ resId: 6 }]);
    assert.deepEqual(calls.map(args => args[2]), [[[5]], [[8, 9]], [[6]]]);
    assert.ok(calls.every(args => args[0] === 'tailoring.order' && args[1] === 'action_open_deletion_wizard'));
    assert.equal(actions.length, 3);
});

test('Duplicate clicks cannot open concurrent deletion operations; a failed request can retry', async () => {
    const { controllers, services } = await setup();
    let release, count = 0;
    services.orm.call = () => { count++; return new Promise(resolve => { release = resolve; }); };
    const first = controllers[0].deleteRecordsWithConfirmation({}, [{ resId: 5 }]);
    await controllers[0].deleteRecordsWithConfirmation({}, [{ resId: 5 }]);
    assert.equal(count, 1); release(false); await first;
    services.orm.call = async () => { throw Error('Access denied'); };
    await assert.rejects(controllers[0].deleteRecordsWithConfirmation({}, [{ resId: 5 }]), /Access denied/);
    services.orm.call = async () => false;
    await controllers[0].deleteRecordsWithConfirmation({}, [{ resId: 5 }]);
});

test('Other models retain native deletion', async () => {
    const { controllers, calls } = await setup('res.partner');
    assert.equal(controllers[0].deleteRecordsWithConfirmation(), 'native');
    assert.equal(calls.length, 0);
});
