import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { SourceTextModule, SyntheticModule } from 'node:vm';

class NativeRecord {
    constructor(fields, data = {}, missing = []) {
        Object.assign(this, { fields, data, missing, dirty: true, activeFields: fields });
        this._unsetRequiredFields = new Set();
        this._invalidFields = new Set();
        this.hidden = new Set();
        this.visits = 0;
    }
    _isInvisible(name) { return this.hidden.has(name); }
    isFieldInvalid(name) { return this._invalidFields.has(name); }
    get isValid() { return !this._invalidFields.size; }
    _checkValidity() {
        this.visits++;
        this._unsetRequiredFields = new Set(this.missing);
        for (const [name, field] of Object.entries(this.fields)) {
            if (field.type === 'one2many' && !this.data[name].records.every(r => !r.dirty || r._checkValidity())) {
                this._unsetRequiredFields.add(name);
            }
        }
        this._invalidFields = new Set(this._unsetRequiredFields);
        return !this._invalidFields.size;
    }
    _displayInvalidFieldNotification() { this.notified = true; }
}
class NativeModel { static Record = NativeRecord; }
const source = new SourceTextModule(await readFile(new URL('../../static/src/js/order_validation.js', import.meta.url), 'utf8'));
await source.link(() => new SyntheticModule(['RelationalModel'], function () { this.setExport('RelationalModel', NativeModel); }));
await source.evaluate();
const { TailoringRequiredRecord: Record, TailoringRequiredModel: Model, missingRequiredFields: missing } = source.namespace;
const scalar = { name: { type: 'char', string: 'Garment Type' }, optional: { type: 'char', string: 'Notes' } };

function child(id) {
    const record = new Record(scalar, {}, ['name']);
    record.id = id;
    return record;
}

test('All invalid child rows are validated even when native every stops early', () => {
    const first = child('line1'), second = child('line2');
    const root = new Record({ lines: { type: 'one2many', string: 'Garments' } }, { lines: { records: [first, second] } });
    root.id = 'order';
    assert.equal(root._checkValidity({ displayNotification: true }), false);
    assert.ok(first.visits > 0 && second.visits > 0);
    assert.deepEqual(Array.from(missing(root), x => x.key), ['line1:name', 'line2:name']);
    assert.deepEqual(Array.from(missing(root), x => x.label), ['Garments (1) › Garment Type', 'Garments (2) › Garment Type']);
    assert.equal(root.notified, undefined);
});

test('Filling a field removes only its feedback; completing all fields restores validity', () => {
    const first = child('line1'), second = child('line2');
    const root = new Record({ lines: { type: 'one2many', string: 'Garments' } }, { lines: { records: [first, second] } });
    root._checkValidity();
    first.missing = [];
    root._checkValidity();
    assert.deepEqual(Array.from(missing(root), x => x.key), ['line2:name']);
    second.missing = [];
    assert.equal(root._checkValidity(), true);
    assert.equal(missing(root).length, 0);
});

test('Optional and numeric fields are never made required by the feedback layer', () => {
    const record = child('line');
    record.missing = [];
    record._checkValidity();
    assert.equal(missing(record).length, 0);
    const model = new Model();
    assert.equal(model.nxMissingRequired(record, 'optional'), false);
    assert.equal(new NativeModel().nxRequiredFeedback, undefined);
    assert.equal(model.nxRequiredFeedback, true);
});

test('Nested missing fields retain navigation paths and required empty relations remain visible', () => {
    const answer = child('answer');
    const line = new Record({ answers: { type: 'one2many', string: 'Style Options' } }, { answers: { records: [answer] } });
    const root = new Record({ lines: { type: 'one2many', string: 'Garments' } }, { lines: { records: [line] } });
    root._checkValidity();
    assert.deepEqual(Array.from(missing(root)[0].trail, x => x.name), ['lines', 'answers']);
    const empty = new Record({ lines: { type: 'one2many', string: 'Garments' } }, { lines: { records: [] } }, ['lines']);
    empty._checkValidity();
    assert.equal(missing(empty)[0].name, 'lines');
});

test('Untouched new child rows still expose their existing required fields on Save', () => {
    const first = child('new1'), second = child('new2');
    first.dirty = second.dirty = false;
    first.isNew = second.isNew = true;
    const root = new Record({ lines: { type: 'one2many', string: 'Garments' } }, { lines: { records: [first, second] } });
    assert.equal(root._checkValidity(), false);
    assert.deepEqual(Array.from(missing(root), x => x.key), ['new1:name', 'new2:name']);
});

test('The existing hidden order garment requirement maps to its line-entry UI', () => {
    const root = new Record({ garment_type_id: {type: 'many2one', required: true, string: 'Garment Type'},
        order_line_ids: {type: 'one2many', string: 'Garments'} }, { garment_type_id: false, order_line_ids: {records: []} });
    root.resModel = 'tailoring.order';
    assert.equal(root._checkValidity(), false);
    assert.equal(missing(root)[0].name, 'garment_type_id');
    assert.equal(new Model().nxMissingRequired(root, 'order_line_ids'), true);
    const line = child('line');
    line.data.garment_type_id = {id: 1};
    line.missing = [];
    root.data.order_line_ids.records.push(line);
    assert.equal(root._checkValidity(), true);
});
