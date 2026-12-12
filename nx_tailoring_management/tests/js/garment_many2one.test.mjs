// Run with: node --experimental-vm-modules --test tests/js/garment_many2one.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { SourceTextModule, SyntheticModule } from 'node:vm';

test('Garment field keeps native selection behavior and expands only its suggestions', async () => {
    const autocompleteProps = {
        context: { list_view_ref: 'garment_list', nx_order_department: 'gents' }, getDomain: () => [['active', '=', true]],
        update: () => {}, quickCreate: null, activeActions: { create: false },
    };
    class NativeMany2One {
        get many2XAutocompleteProps() { return autocompleteProps; }
    }
    const component = class NativeMany2OneField {
        static components = { Many2One: NativeMany2One };
    };
    const native = {
        component,
        supportedTypes: ['many2one'],
        extractProps: (info, dynamic) => ({
            domain: dynamic.domain, context: dynamic.context, canCreate: !info.options.no_create,
            canOpen: !info.options.no_open,
        }),
    };
    const entries = new Map([['many2one', native]]);
    const fields = { get: key => entries.get(key), add: (key, value) => entries.set(key, value) };
    const registryModule = new SyntheticModule(['registry'], function () {
        this.setExport('registry', { category: name => {
            assert.equal(name, 'fields');
            return fields;
        } });
    });
    const nativeModule = new SyntheticModule(['Many2OneField'], function () {
        this.setExport('Many2OneField', component);
    });
    const many2oneModule = new SyntheticModule(['Many2One'], function () {
        this.setExport('Many2One', NativeMany2One);
    });
    const code = await readFile(new URL('../../static/src/js/garment_many2one.js', import.meta.url), 'utf8');
    const module = new SourceTextModule(code);
    await module.link(specifier => {
        if (specifier === '@web/core/registry') return registryModule;
        if (specifier === '@web/views/fields/many2one/many2one') return many2oneModule;
        if (specifier === '@web/core/l10n/translation') return new SyntheticModule(['_t'], function () { this.setExport('_t', s => s); });
        assert.equal(specifier, '@web/views/fields/many2one/many2one_field');
        return nativeModule;
    });
    await module.evaluate();
    const garment = entries.get('tailoring_garment_many2one');
    assert.ok(garment.component.prototype instanceof component);
    const inner = garment.component.components.Many2One;
    assert.ok(inner.prototype instanceof NativeMany2One);
    const field = new inner(); field.props = { context: autocompleteProps.context };
    const props = field.many2XAutocompleteProps;
    assert.ok(props.searchLimit >= 9);
    assert.deepEqual({ ...props, searchLimit: undefined }, {
        ...autocompleteProps, searchLimit: undefined,
    });
    assert.equal(new NativeMany2One().many2XAutocompleteProps.searchLimit, undefined);
    assert.equal(entries.get('many2one'), native);
    const info = { options: { no_create: true, no_open: true } };
    const dynamic = { domain: [['active', '=', true]], context: { list_view_ref: 'garment_list' } };
    assert.equal(garment.extractProps, native.extractProps);
    assert.equal(native.extractProps(info, dynamic).searchLimit, undefined);
    const blocked = new inner();
    blocked.props = { context: { nx_order_department: false } };
    let message;
    blocked.notification = { add: text => { message = text; return () => {}; } };
    const guarded = blocked.many2XAutocompleteProps;
    assert.deepEqual(guarded.getDomain(), [['id', '=', false]]);
    assert.equal(message, 'Please select Department / Suit Type first.');
    assert.equal(guarded.activeActions.create, false);
    assert.equal(guarded.activeActions.createEdit, false);
    assert.equal(guarded.quickCreate, null);
    assert.equal(guarded.update([{id: 1}]), undefined);
    for (const department of ['gents', 'ladies', 'both']) {
        blocked.props.context.nx_order_department = department;
        assert.equal(blocked.many2XAutocompleteProps.getDomain, autocompleteProps.getDomain);
        assert.equal(blocked.many2XAutocompleteProps.update, autocompleteProps.update);
    }
});
