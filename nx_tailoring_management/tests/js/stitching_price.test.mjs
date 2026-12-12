import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { SourceTextModule, SyntheticModule } from 'node:vm';

const entries = new Map();
class NativeFloat { static props = {}; static defaultProps = { formatNumber: true }; }
const native = { component: NativeFloat, supportedTypes: ['float'], extractProps: () => ({ formatNumber: true }) };
const modules = {
  '@odoo/owl': { Component: class { constructor(props) { this.props = props; } }, useState: state => state },
  '@web/core/registry': { registry: { category: () => ({ add: (key, value) => entries.set(key, value) }) } },
  '@web/views/fields/float/float_field': { FloatField: NativeFloat, floatField: native },
};

const module = new SourceTextModule(
  await readFile(new URL('../../static/src/js/stitching_price.js', import.meta.url), 'utf8')
);
await module.link(path => new SyntheticModule(Object.keys(modules[path]), function() {
  for (const [key, value] of Object.entries(modules[path])) this.setExport(key, value);
}));
await module.evaluate();

function createField(price_unit = 2200, is_custom_price = false, readonly = false) {
  const updates = [];
  const record = {
    data: { price_unit, is_custom_price },
    update: async values => {
      updates.push(values);
      Object.assign(record.data, values);
    },
  };
  const result = new module.namespace.GarmentStitchingPrice({ name: 'price_unit', record, readonly });
  result.setup();
  return { result, updates, record };
}

test('Default Stitching Price is PKR 2,200 with presets [2200, 2400, 2600, 2800, 3000]', async () => {
  const { result } = createField();
  assert.equal(module.namespace.DEFAULT_PRICE, 2200);
  assert.deepEqual(module.namespace.PRESET_PRICES, [2200, 2400, 2600, 2800, 3000]);
  assert.equal(result.price, 2200);
  assert.equal(result.selection, '2200');
  assert.equal(result.isCustom, false);
  assert.equal(result.formattedPrice, 'PKR 2,200');
});

test('Selecting predefined price (PKR 2,400) updates record and recalculates selection', async () => {
  const { result, updates, record } = createField(2200);
  await result.select({ target: { value: '2400' } });
  assert.deepEqual(updates, [{ price_unit: 2400, is_custom_price: false }]);
  assert.equal(record.data.price_unit, 2400);
  assert.equal(result.selection, '2400');
  assert.equal(result.isCustom, false);
  assert.equal(result.formattedPrice, 'PKR 2,400');
});

test('Selecting Custom Price enables numeric input and allows entering any custom amount (PKR 2,000)', async () => {
  const { result, updates, record } = createField(2200);
  await result.select({ target: { value: 'custom' } });
  assert.equal(result.isCustom, true);
  assert.equal(result.selection, 'custom');
  assert.deepEqual(updates, [{ price_unit: 0, is_custom_price: true }]);

  // Simulate entering PKR 2,000 in custom float input
  await record.update({ price_unit: 2000 });
  assert.equal(result.price, 2000);
  assert.equal(result.selection, 'custom');
  assert.equal(result.isCustom, true);
  assert.equal(result.formattedPrice, 'PKR 2,000');
});

test('Switching from Custom Price back to PKR 2,600 clears custom flag and sets price', async () => {
  const { result, updates, record } = createField(2000, true);
  assert.equal(result.isCustom, true);
  assert.equal(result.selection, 'custom');

  await result.select({ target: { value: '2600' } });
  assert.deepEqual(updates, [{ price_unit: 2600, is_custom_price: false }]);
  assert.equal(record.data.price_unit, 2600);
  assert.equal(record.data.is_custom_price, false);
  assert.equal(result.selection, '2600');
  assert.equal(result.isCustom, false);
});

test('Historical and custom non-preset prices automatically display in Custom Price mode', async () => {
  const { result } = createField(2500, false);
  assert.equal(result.price, 2500);
  assert.equal(result.isCustom, true);
  assert.equal(result.selection, 'custom');
  assert.equal(result.formattedPrice, 'PKR 2,500');
});

test('Readonly mode prevents selecting prices and invalid options are rejected', async () => {
  const locked = createField(2200, false, true);
  await locked.result.select({ target: { value: '2800' } });
  assert.equal(locked.updates.length, 0);

  const editable = createField(2200);
  await editable.result.select({ target: { value: '99999' } });
  await editable.result.select({ target: { value: 'invalid' } });
  assert.equal(editable.updates.length, 0);
});

test('Component registration and props binding', () => {
  const entry = entries.get('tailoring_stitching_price');
  assert.ok(entry, 'tailoring_stitching_price field widget registered');
  assert.equal(entry.component, module.namespace.GarmentStitchingPrice);
  assert.ok(module.namespace.GarmentStitchingPrice.components.FloatField.prototype instanceof NativeFloat);
});


test('The native custom-price subclass renders zero as a blank editable input', () => {
    const field = new module.namespace.CustomStitchingPriceField();
    field.props = {readonly:false};
    Object.defineProperty(field,'value',{value:0});
    assert.equal(field.formattedValue,'');
});
