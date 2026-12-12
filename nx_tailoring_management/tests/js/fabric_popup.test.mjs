// node --experimental-vm-modules --test tests/js/fabric_popup.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { SourceTextModule, SyntheticModule } from 'node:vm';

async function load(orm = {}) {
    const starts = [], entries = new Map();
    class Component { constructor(props) { this.props = props; } }
    class NativeController { setup() {} async saveButtonClicked(params) { return this.nativeSave(params); } }
    const values = {
        '@odoo/owl': { Component, onWillStart: fn => starts.push(fn), useState: state => state, useEffect: () => {} },
        '@web/core/registry': { registry: { category: category => ({ add: (key, value) => entries.set(`${category}:${key}`, value) }) } },
        '@web/core/utils/hooks': { useService: name => { assert.equal(name, 'orm'); return orm; } },
        '@web/views/fields/standard_field_props': { standardFieldProps: {} },
        '@web/views/fields/formatters': { formatFloat: value => value.toFixed(2) },
        '@web/views/form/form_controller': { FormController: NativeController },
        '@web/views/form/form_view': { formView: { Controller: NativeController } },
        '@web/views/fields/image/image_field': { ImageField: class {}, imageField: {} },
    };
    const module = new SourceTextModule(await readFile(new URL('../../static/src/js/fabric_popup.js', import.meta.url), 'utf8'));
    await module.link(path => {
        assert.ok(values[path], path);
        return new SyntheticModule(Object.keys(values[path]), function () {
            for (const [key, value] of Object.entries(values[path])) this.setExport(key, value);
        });
    });
    await module.evaluate();
    return { ...module.namespace, starts, entries };
}

test('Received dropdown offers half-metre steps and custom quantities with yard conversion', async () => {
    const { FabricReceivedMetres } = await load();
    const record = { data: { length_received: 0, length_unit: 'yard' },
        update: async values => Object.assign(record.data, values) };
    const field = new FabricReceivedMetres({ record, name: 'length_received', readonly: false });
    field.setup();
    assert.deepEqual(field.presets, [0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4]);
    await field.chooseLength({ target: { value: '1.5' } });
    assert.equal(field.value, 1.5);
    assert.equal(field.custom, false);
    await field.chooseLength({ target: { value: 'custom' } });
    await field.change({ target: { valueAsNumber: 4.75 } });
    assert.equal(field.value, 4.75);
    assert.equal(field.custom, true);
    assert.equal(record.data.length_unit, 'yard');
});

test('Metre receipt entry converts historical yards without rewriting untouched data', async () => {
    const { FabricReceivedMetres } = await load();
    const record = { data: { length_received: 2, length_unit: 'yard' },
        update: async values => Object.assign(record.data, values) };
    const field = new FabricReceivedMetres({ record, name: 'length_received', readonly: false });
    assert.equal(field.value, 1.8288);
    assert.equal(record.data.length_received, 2);
    await field.change({ target: { valueAsNumber: 2.7432 } });
    assert.ok(Math.abs(record.data.length_received - 3) < 0.000001);
    assert.equal(record.data.length_unit, 'yard');
    field.props.readonly = true;
    await field.change({ target: { valueAsNumber: 8 } });
    assert.ok(Math.abs(record.data.length_received - 3) < 0.000001);
});

test('Save & Add Another retains the order/garment but drops every receipt default', async () => {
    const { nextFabricContext } = await load();
    assert.deepEqual(nextFabricContext({ fabric_order_id: 8, lang: 'en_US', default_color_id: 3,
        default_length_received: 5, default_custom_color: 'Do not copy', default_order_line_id: 2 }, 7),
    { fabric_order_id: 8, lang: 'en_US', default_order_line_id: 7 });
});

test('Configured swatches reject injected CSS and retain safe HEX/RGB', async () => {
    const { configuredSwatchStyle: style } = await load();
    assert.equal(style('#000080'), 'background-color: #000080');
    assert.equal(style('rgb(0, 50, 255)'), 'background-color: rgb(0, 50, 255)');
    for (const value of ['', 'url(https://example.invalid)', '#fff; color:red', 'rgb(999,0,0)']) assert.equal(style(value), '');
});

test('Palette loads fresh configuration once and preserves an archived saved color', async () => {
    let searches = 0, reads = 0;
    const updates = [];
    const { FabricColorPalette, starts } = await load({
        searchRead: async (model, domain) => { searches++; assert.equal(model, 'tailoring.fabric.color'); assert.deepEqual(domain, [['active', '=', true]]); return [{ id: 1, display_name: 'Configured white', color_code: '#FFFFFF', active: true }]; },
        read: async (model, ids) => { reads++; assert.deepEqual(ids, [9]); return [{ id: 9, display_name: 'Saved shade', color_code: false, active: false }]; },
    });
    const record = { data: { color_id: { id: 9, display_name: 'Saved shade' } }, update: async values => { updates.push(values); record.data.color_id = values.color_id; } };
    const palette = new FabricColorPalette({ record, name: 'color_id', readonly: false });
    palette.setup(); await starts.shift()();
    assert.equal(searches, 1); assert.equal(reads, 1); assert.equal(palette.state.colors.length, 2);
    await palette.select(palette.state.colors[0]);
    assert.deepEqual(updates[0], { color_id: { id: 1, display_name: 'Configured white' } });
    await palette.select(palette.state.colors[1]);
    assert.equal(updates.length, 1, 'Archived colors cannot become new selections');
    palette.props.readonly = true; await palette.select(false); assert.equal(updates.length, 1);
});

test('Balance uses normalized metres and never labels a receipt as cutting ready', async () => {
    const { FabricReceiptBalance } = await load();
    const balance = new FabricReceiptBalance({ record: { data: { suggested_length_m: 4.572, received_length_m: 4.1148, fabric_shortage_m: .4572 } } });
    assert.equal(balance.isShort, true); assert.equal(balance.amount, '0.46');
    balance.props.record.data.suggested_length_m = 0;
    assert.equal(balance.required, 0);
});

test('Double clicks save once, load one fresh record and reset the notebook generation', async () => {
    const { FabricFormController } = await load();
    const controller = new FabricFormController(); controller.setup();
    let release; const saved = new Promise(resolve => { release = resolve; });
    const calls = [], loads = [];
    controller.props = { context: { fabric_order_id: 8, default_color_id: 5, default_length_received: 3 } };
    controller.model = { root: { data: { order_line_id: { id: 7 } } }, load: async params => loads.push(params) };
    controller.nativeSave = async params => { calls.push(params); return saved; };
    const first = controller.saveFabric(true);
    assert.equal(await controller.saveFabric(true), false);
    release(true); assert.equal(await first, true);
    assert.equal(calls.length, 1); assert.deepEqual(calls[0], { closable: false, saveAndNew: true });
    assert.deepEqual(loads, [{ resId: false, context: { fabric_order_id: 8, default_order_line_id: 7 } }]);
    assert.equal(controller.fabricUI.generation, 1); assert.equal(controller.fabricUI.saving, false);
});

test('Native validation failure keeps the current form and entered data', async () => {
    const { FabricFormController } = await load();
    const controller = new FabricFormController(); controller.setup();
    controller.props = { context: {} };
    controller.model = { root: { data: { order_line_id: false } }, load: () => assert.fail('Invalid form must not be replaced') };
    controller.nativeSave = async () => false;
    assert.equal(await controller.saveFabric(true), false);
    assert.equal(controller.fabricUI.generation, 0); assert.equal(controller.fabricUI.saving, false);
});

test('Visual custom-color save validates HEX, prevents double submissions and selects a reusable shade', async () => {
    let release, calls = 0;
    const result = new Promise(resolve => { release = resolve; });
    const { FabricColorPalette } = await load({ call: async (model, method, args) => {
        calls++;
        assert.equal(model, 'tailoring.fabric.color');
        assert.equal(method, 'get_or_create_palette_color');
        assert.deepEqual(args, ['Custom blue', '#4169E1']);
        return result;
    } });
    const record = { data: {}, update: async values => Object.assign(record.data, values) };
    const palette = new FabricColorPalette({ record, name: 'color_id', readonly: false });
    palette.setup();
    Object.assign(palette.state, { adding: true, name: 'Custom blue', hex: '#invalid' });
    await palette.saveColor(); assert.equal(calls, 0); assert.ok(palette.state.error);
    palette.state.hex = '#4169e1';
    assert.equal(palette.pickerHex, '#4169e1');
    const first = palette.saveColor();
    await palette.saveColor(); assert.equal(calls, 1);
    release({ id: 81, display_name: 'Custom blue', color_code: '#4169E1', active: true });
    await first;
    assert.equal(record.data.color_id.id, 81);
    assert.equal(palette.state.colors.length, 1);
    assert.equal(palette.state.adding, false);
    assert.equal(palette.state.saving, false);
});

test('Source selector exposes three choices while retaining historical source records', async () => {
    const { FabricSourceChoice } = await load();
    const record = { fields: { fabric_source: { selection: [['customer', 'Customer Provided'], ['store', 'Store Stock'], ['purchased', 'Purchased'], ['shop', 'Store Stock'], ['custom', 'Custom']] } },
        data: { fabric_source: 'shop' }, update: async values => Object.assign(record.data, values) };
    const field = new FabricSourceChoice({ record, name: 'fabric_source', readonly: false });
    assert.equal(field.choices.length, 3);
    assert.deepEqual(field.choices.map(([value]) => value), ['customer', 'store', 'custom']);
    assert.equal(field.value, 'store');
    assert.equal(record.data.fabric_source, 'shop', 'Rendering must not rewrite saved history');
    record.data.fabric_source = 'purchased';
    assert.equal(field.value, 'custom');
    assert.equal(record.data.fabric_source, 'purchased');
    await field.select('custom'); assert.equal(record.data.fabric_source, 'custom');
    field.props.readonly = true;
    await field.select('customer'); assert.equal(record.data.fabric_source, 'custom');
});

test('Action-dialog save closes only after confirmed success, without a second save', async () => {
    const { FabricFormController } = await load();
    const controller = new FabricFormController(); controller.setup();
    let release, closes = 0, saves = 0;
    const pending = new Promise(resolve => { release = resolve; });
    controller.props = { context: { fabric_order_id: 8 } };
    controller.model = { root: { data: { order_line_id: { id: 7 } } } };
    controller.env = { inDialog: true, bus: { trigger() {} }, dialogData: { async close() { closes++; } } };
    controller.nativeSave = async () => { saves++; return pending; };
    const first = controller.saveFabric(false);
    assert.equal(closes, 0);
    assert.equal(await controller.saveFabric(false), false);
    release(true); assert.equal(await first, true);
    assert.equal(saves, 1); assert.equal(closes, 1);
    controller.nativeSave = async () => false;
    assert.equal(await controller.saveFabric(false), false);
    assert.equal(closes, 1, 'Invalid forms stay open');
});

test('Relational dialog callback owns closing; save does not close it twice', async () => {
    const { FabricFormController } = await load();
    const controller = new FabricFormController(); controller.setup();
    controller.props = { context: {}, saveRecord() {} };
    controller.model = { root: { data: {} } };
    controller.env = { inDialog: true, dialogData: { close() { assert.fail('Native saveRecord closes this dialog'); } } };
    controller.nativeSave = async () => true;
    assert.equal(await controller.saveFabric(false), true);
});

test('Fabric form has four selection rows and no requirement picker widget', async () => {
    const { entries } = await load();
    assert.equal(entries.has('fields:tailoring_requirement_picker'), false);
    const view = await readFile(new URL('../../views/fabric_management_views.xml', import.meta.url), 'utf8');
    const selection = view.slice(view.indexOf('<h3>Fabric Selection</h3>'), view.indexOf('<h3>Fabric Color *'));
    assert.match(selection, /name="order_line_id"/);
    assert.match(selection, /name="brand_id"/);
    assert.match(selection, /name="fabric_type_id"/);
    assert.match(selection, /name="fabric_source"/);
    assert.doesNotMatch(selection, /string="Component"/);
});
