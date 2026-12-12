import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { SourceTextModule, SyntheticModule } from 'node:vm';

async function controller(admin) {
    const starts = [], registered = [], effects = [], listeners = [];
    const values = {
        './order_validation': { missingRequiredFields: () => [], TailoringRequiredModel: class {} },
        '@odoo/owl': { Component: class {}, onWillStart: fn => starts.push(fn), useEffect: fn => effects.push(fn) },
        '@web/core/l10n/translation': { _t: text => text },
        '@web/core/dialog/dialog': { Dialog: class {} },
        '@web/core/utils/hooks': { useBus: (_, event, callback) => { assert.equal(event, 'NX_FABRIC_SAVED'); listeners.push(callback); } },
        '@web/core/registry': { registry: { category: () => ({ add: (...args) => registered.push(args) }) } },
        '@web/core/user': { user: { hasGroup: async group => { assert.equal(group, 'base.group_system'); return admin; } } },
        '@web/views/form/form_controller': { FormController: class {
            setup() {}
            async beforeExecuteActionButton() { return true; }
            getStaticActionMenuItems() { return { archive: {}, unarchive: {}, duplicate: {}, delete: {} }; }
        } },
        '@web/views/form/form_view': { formView: {} },
    };
    const module = new SourceTextModule(await readFile(new URL('../../static/src/js/order_management.js', import.meta.url), 'utf8'));
    await module.link(name => new SyntheticModule(Object.keys(values[name]), function () {
        for (const [key, value] of Object.entries(values[name])) this.setExport(key, value);
    }));
    await module.evaluate();
    const result = new module.namespace.TailoringOrderFormController();
    result.env = { bus: {} };
    result.setup(); await starts[0]();
    result.model = { root: { isNew: false, resId: 12, data: { state: 'pending' } } };
    result.testEffects = effects;
    result.testFabricSaved = listeners[0];
    assert.equal(registered[0][0], 'tailoring_order_form');
    return result;
}

test('Delivered orders enter native readonly mode for administrators too', async () => {
    const field = await controller(true);
    let mode;
    field.model.root.isInEdition = true;
    field.model.root.switchMode = value => { mode = value; };
    field.model.root.data.state = 'delivered';
    field.testEffects[0]();
    assert.equal(mode, 'readonly');
    mode = undefined;
    field.model.root.data.state = 'done';
    field.testEffects[0]();
    assert.equal(mode, undefined);
});

test('Optional fabric or stock-pending summaries do not block an otherwise eligible order', async () => {
    const field = await controller(true);
    field.dialogService = { add: () => assert.fail('Optional fabric must not open a blocking dialog') };
    Object.assign(field.model.root.data, {
        measurement_readiness: 'ready', fabric_readiness: 'pending',
        fabric_summary_details: 'Add fabric details for an optional material.',
        cutting_readiness: 'ready', cutting_summary_details: '',
    });
    assert.equal(await field.beforeExecuteActionButton({ name: 'action_start_stitching' }), true);
});

test('Scenario B – Measurements and fabric complete, cutting pending shows warning with Open Cutting Details button', async () => {
    const field = await controller(true);
    let props, selector;
    field.dialogService = { add: (_, options) => { props = options; } };
    field.rootRef = { el: { querySelector: value => ({ click: () => { selector = value; } }) } };
    field.model.root.data.measurement_readiness = 'ready';
    field.model.root.data.measurement_summary_details = '';
    field.model.root.data.fabric_readiness = 'ready';
    field.model.root.data.fabric_summary_details = '';
    field.model.root.data.cutting_readiness = 'pending';
    field.model.root.data.cutting_summary_details = 'Shalwar Kameez (Gents) — Line 1 (Main Fabric): cutting is still pending. Complete and confirm cutting before stitching.';

    assert.equal(await field.beforeExecuteActionButton({ name: 'action_start_stitching' }), false);
    assert.equal(props.title, 'Order Not Ready for Stitching');
    assert.equal(props.confirmLabel, 'Open Cutting Details');
    assert.match(props.message, /Cutting is still pending\. Complete and confirm cutting before stitching/);

    const measReq = props.requirements.find(r => r.name === 'measurements');
    assert.equal(props.requirements.some(r => r.name === 'fabric'), false);
    const cutReq = props.requirements.find(r => r.name === 'cutting');
    assert.equal(measReq.status, 'complete');
    assert.equal(cutReq.status, 'pending');
    assert.ok(props.issues.some(i => i.includes('Shalwar Kameez (Gents) — Line 1 (Main Fabric): cutting is still pending')));

    props.confirm();
    assert.match(selector, /fabric_details_page/);
});

test('Scenario C – One garment cut, another pending identifies exact incomplete garment line and fabric component', async () => {
    const field = await controller(true);
    let props, selector;
    field.dialogService = { add: (_, options) => { props = options; } };
    field.rootRef = { el: { querySelector: value => ({ click: () => { selector = value; } }) } };
    field.model.root.data.measurement_readiness = 'ready';
    field.model.root.data.measurement_summary_details = '';
    field.model.root.data.fabric_readiness = 'ready';
    field.model.root.data.fabric_summary_details = '';
    field.model.root.data.cutting_readiness = 'pending';
    // Line 1 is cut, Line 2 Coat is pending
    field.model.root.data.cutting_summary_details = 'Coat — Line 2 (Main Fabric): cutting is still pending. Complete and confirm cutting before stitching.';

    assert.equal(await field.beforeExecuteActionButton({ name: 'action_start_stitching' }), false);
    assert.equal(props.title, 'Order Not Ready for Stitching');
    assert.equal(props.confirmLabel, 'Open Cutting Details');
    assert.equal(props.issues.length, 1);
    assert.match(props.issues[0], /Coat — Line 2 \(Main Fabric\): cutting is still pending/);
    assert.doesNotMatch(props.issues[0], /Line 1/);

    props.confirm();
    assert.match(selector, /fabric_details_page/);
});

test('Scenario D – Measurements, fabric, and cutting complete allows starting stitching directly', async () => {
    const field = await controller(true);
    field.model.root.data.measurement_readiness = 'ready';
    field.model.root.data.fabric_readiness = 'ready';
    field.model.root.data.cutting_readiness = 'ready';
    field.model.root.data.measurement_summary_details = '';
    field.model.root.data.fabric_summary_details = '';
    field.model.root.data.cutting_summary_details = '';

    assert.equal(await field.beforeExecuteActionButton({ name: 'action_start_stitching' }), true);
});

test('Fabric added, measurements missing shows measurement warning with Open Measurements button', async () => {
    const field = await controller(true);
    let props, selector;
    field.dialogService = { add: (_, options) => { props = options; } };
    field.rootRef = { el: { querySelector: value => ({ click: () => { selector = value; } }) } };
    field.model.root.data.fabric_readiness = 'ready';
    field.model.root.data.measurement_readiness = 'pending';
    field.model.root.data.measurement_summary_details = 'Shalwar Kameez — Line 1: measurements are not recorded.';
    field.model.root.data.cutting_readiness = 'ready';

    assert.equal(await field.beforeExecuteActionButton({ name: 'action_start_stitching' }), false);
    assert.equal(props.title, 'Order Not Ready for Stitching');
    assert.equal(props.confirmLabel, 'Open Measurements');

    const measReq = props.requirements.find(r => r.name === 'measurements');
    assert.equal(props.requirements.some(r => r.name === 'fabric'), false);
    const cutReq = props.requirements.find(r => r.name === 'cutting');
    assert.equal(measReq.status, 'incomplete');
    assert.equal(cutReq.status, 'complete');
    assert.ok(props.issues.some(i => i.includes('measurements are not recorded')));

    props.confirm();
    assert.match(selector, /suit_details_page/);
});

test('Missing measurements stay mandatory without asking for optional fabric', async () => {
    const field = await controller(true);
    let props, selector;
    field.dialogService = { add: (_, options) => { props = options; } };
    field.rootRef = { el: { querySelector: value => ({ click: () => { selector = value; } }) } };
    field.model.root.data.measurement_readiness = 'pending';
    field.model.root.data.measurement_summary_details = 'Shalwar Kameez — Line 1: measurements are not recorded.';
    field.model.root.data.fabric_readiness = 'pending';
    field.model.root.data.fabric_summary_details = 'Add fabric details for Shalwar Kameez — Line 1.';
    field.model.root.data.cutting_readiness = 'pending';

    assert.equal(await field.beforeExecuteActionButton({ name: 'action_start_stitching' }), false);
    assert.equal(props.title, 'Order Not Ready for Stitching');
    assert.equal(props.confirmLabel, 'Open Measurements');
    assert.match(props.message, /Customer measurements are incomplete/);
    assert.ok(props.issues.every(issue => !issue.includes('Add fabric details')));

    const measReq = props.requirements.find(r => r.name === 'measurements');
    assert.equal(props.requirements.some(r => r.name === 'fabric'), false);
    const cutReq = props.requirements.find(r => r.name === 'cutting');
    assert.equal(measReq.status, 'incomplete');
    assert.equal(cutReq.status, 'pending');

    props.confirm();
    assert.match(selector, /suit_details_page/);
});

test('First fabric save refreshes the parent even without a list widget, preserving dirty orders', async () => {
    const field = await controller(true);
    let dirty = false, loads = 0;
    field.model.root.isDirty = async () => dirty;
    field.model.root.load = async () => { loads++; };
    await field.testFabricSaved({ detail: { orderId: 99 } });
    assert.equal(loads, 0);
    await field.testFabricSaved({ detail: { orderId: 12 } });
    assert.equal(loads, 1);
    dirty = true;
    await field.testFabricSaved({ detail: { orderId: 12 } });
    assert.equal(loads, 1, 'Unsaved order changes must not be discarded');
});

test('Reset appears only for administrators on saved non-Pending orders', async () => {
    const admin = await controller(true), staff = await controller(false);
    assert.equal(admin.getStaticActionMenuItems().resetToPending.isAvailable(), false);
    for (const state of ['stitching', 'done', 'delivered']) {
        admin.model.root.data.state = state;
        staff.model.root.data.state = state;
        assert.equal(admin.getStaticActionMenuItems().resetToPending.isAvailable(), true);
        assert.equal(staff.getStaticActionMenuItems().resetToPending.isAvailable(), false);
    }
    admin.model.root.isNew = true;
    assert.equal(admin.getStaticActionMenuItems().resetToPending.isAvailable(), false);
});

test('Native actions remain and reset opens the guarded wizard, then reloads the order', async () => {
    const field = await controller(true);
    const items = field.getStaticActionMenuItems();
    for (const name of ['archive', 'unarchive', 'duplicate', 'delete']) assert.ok(items[name]);
    let reloads = 0;
    field.model.load = async () => { reloads++; };
    field.orm = { call: async (...args) => {
        assert.deepEqual(args, ['tailoring.order', 'action_open_reset_wizard', [[12]]]);
        return { type: 'ir.actions.act_window', res_model: 'tailoring.order.reset.wizard' };
    } };
    field.actionService = { doAction: async (action, options) => {
        assert.equal(action.res_model, 'tailoring.order.reset.wizard');
        await options.onClose();
    } };
    await items.resetToPending.callback();
    assert.equal(reloads, 1);
});

test('Action menu cancellation is available in pending and stitching, but not done, delivered, or cancelled', async () => {
    const admin = await controller(true), staff = await controller(false);
    for (const state of ['pending', 'stitching', 'done', 'delivered', 'cancelled']) {
        admin.model.root.data.state = staff.model.root.data.state = state;
        assert.equal(admin.getStaticActionMenuItems().cancelOrder.isAvailable(), ['pending', 'stitching'].includes(state));
        assert.equal(staff.getStaticActionMenuItems().cancelOrder.isAvailable(), state === 'pending');
    }
    staff.model.root.isNew = true;
    staff.model.root.data.state = 'pending';
    assert.equal(staff.getStaticActionMenuItems().cancelOrder.isAvailable(), false);
    admin.model.root.isNew = true;
    admin.model.root.data.state = 'pending';
    assert.equal(admin.getStaticActionMenuItems().cancelOrder.isAvailable(), false);
});

test('Cancellation opens the backend wizard and refreshes after closure', async () => {
    const field = await controller(false);
    let reloads = 0;
    field.model.load = async () => { reloads++; };
    field.orm = { call: async (...args) => {
        assert.deepEqual(args, ['tailoring.order', 'action_open_cancel_wizard', [[12]]]);
        return { type: 'ir.actions.act_window' };
    } };
    field.actionService = { doAction: async (action, options) => { await options.onClose(); } };
    await field.getStaticActionMenuItems().cancelOrder.callback();
    assert.equal(reloads, 1);
});
