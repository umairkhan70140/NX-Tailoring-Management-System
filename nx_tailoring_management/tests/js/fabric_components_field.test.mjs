// node --experimental-vm-modules --test tests/js/fabric_components_field.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { SourceTextModule, SyntheticModule } from 'node:vm';

test('Fabric table disables record selector column and formats empty optional values with dash', async () => {
    const rendererProps = { readonly: true, list: {}, activeActions: { delete: false }, openRecord() {} };
    class MockListRenderer {
        getFormattedValue(column, record) {
            return record.data[column.name] || '';
        }
    }
    class NativeField {
        setup() {}
        get rendererProps() { return rendererProps; }
    }
    NativeField.components = { ListRenderer: MockListRenderer };

    const native = { component: NativeField, supportedTypes: ['one2many', 'many2many'], extractProps() {} };
    const entries = new Map([['one2many', native], ['many2many', native]]);
    const registry = new SyntheticModule(['registry'], function () {
        this.setExport('registry', { category: () => ({ add: (key, value) => entries.set(key, value) }) });
    });
    const relational = new SyntheticModule(['X2ManyField', 'x2ManyField'], function () {
        this.setExport('X2ManyField', NativeField);
        this.setExport('x2ManyField', native);
    });
    const listRendererModule = new SyntheticModule(['ListRenderer'], function () {
        this.setExport('ListRenderer', MockListRenderer);
    });

    const module = new SourceTextModule(await readFile(new URL('../../static/src/js/fabric_components_field.js', import.meta.url), 'utf8'));
    await module.link(path => {
        if (path === '@web/core/registry') return registry;
        if (path === '@web/views/fields/x2many/x2many_field') return relational;
        if (path === '@web/views/list/list_renderer') return listRendererModule;
        throw new Error(`Unexpected import ${path}`);
    });
    await module.evaluate();

    const fabric = entries.get('tailoring_fabric_components');
    assert.ok(fabric.component.prototype instanceof NativeField);
    assert.deepEqual(new fabric.component().rendererProps, { ...rendererProps, allowSelectors: false });
    assert.equal(fabric.extractProps, native.extractProps);

    const CustomRenderer = fabric.component.components.ListRenderer;
    assert.ok(CustomRenderer.prototype instanceof MockListRenderer);

    const renderer = new CustomRenderer();
    const emptyRecord = { data: { tailor_id: false, cutter_id: false, cutting_date: false } };
    assert.equal(renderer.getFormattedValue({ name: 'tailor_id' }, emptyRecord), '—');
    assert.equal(renderer.getFormattedValue({ name: 'cutter_id' }, emptyRecord), '—');
    assert.equal(renderer.getFormattedValue({ name: 'cutting_date' }, emptyRecord), '—');

    const filledRecord = { data: { cutter_id: 'Khan', tailor_id: 'Ahmed', cutting_date: 'Nov 6, 2026' } };
    assert.equal(renderer.getFormattedValue({ name: 'cutter_id' }, filledRecord), 'Khan');
    assert.equal(renderer.getFormattedValue({ name: 'tailor_id' }, filledRecord), 'Ahmed');
    assert.equal(renderer.getFormattedValue({ name: 'cutting_date' }, filledRecord), 'Nov 6, 2026');

    // Other fields when empty remain empty
    assert.equal(renderer.getFormattedValue({ name: 'fabric_type_id' }, emptyRecord), '');
});
