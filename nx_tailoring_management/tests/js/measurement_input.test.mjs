import test from 'node:test';
import {halfMeasurementParts} from '../../static/src/js/measurement_display.js';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { canonicalMeasurement, fractionParts, parseGentsInches } from '../../static/src/js/gents_inch_parser.js';

// Exercise the actual component methods with controlled onchange responses.
// DOM focus/caret behavior still needs browser verification.
const source = await readFile(new URL('../../static/src/js/style_editor.js', import.meta.url), 'utf8');
const componentSource = source.slice(source.indexOf('export class GentsInchField'), source.indexOf('export const STATIC_GUIDE_BASE_URL')).replace('export class', 'class');
function widget(initial = '') {
    const effects = [], listeners = {}, requests = [], invalid = [], drafts = [], notices = [];
    const Component = class {};
    const Widget = new Function('Component', 'MeasurementValue', 'standardFieldProps', 'useState', 'useEffect', 'useBus', 'onWillUnmount', 'useService', 'canonicalMeasurement', 'fractionParts', 'halfMeasurementParts', `${componentSource}; return GentsInchField;`)(
        Component, class {}, {}, state => state, fn => effects.push(fn),
        (_, name, fn) => { listeners[name] = fn; }, () => {},
        () => ({ add: message => notices.push(message) }), canonicalMeasurement, fractionParts, halfMeasurementParts,
    );
    const input = new Widget();
    input.props = { name: 'inch_input', onDraft: text => drafts.push(text), record: {
        data: { inch_input: initial }, model: { bus: { trigger() {} } },
        resetFieldValidity() {}, setInvalidField: name => invalid.push(name),
        update(values) { return new Promise(resolve => requests.push(() => { Object.assign(this.data, values); resolve(); })); },
    } };
    input.setup();
    return { input, effects, listeners, requests, invalid, drafts, notices };
}
const type = (input, text) => input.onInput({ target: { value: text } });

test('history lookup on a matching saved line does not force incomplete draft values to save', async () => {
    const method = source.slice(source.indexOf('    async previewHistory()'), source.indexOf('    async applyHistory()'));
    const Editor = new Function('_t', `return class { ${method} };`)(text => text);
    const editor = new Editor();
    let saves = 0;
    editor.line = { id: 'line_1', resId: 1, data: { garment_type_id: { id: 5 }, measurement_profile_id: { id: 16 } } };
    editor.lines = [editor.line];
    editor.state = {};
    editor.props = { readonly: false, record: { async save() { saves++; return false; } } };
    editor.orm = {
        async read() { return [{ garment_type_id: [5, 'Pant'], measurement_profile_id: [16, 'Pant profile'] }]; },
        async call() { return { measurements: [{ key: '1:2', value: 125 }] }; },
    };
    await editor.previewHistory();
    assert.equal(saves, 0);
    assert.equal(editor.state.history.measurements[0].value, 125);
    editor.orm.call = async () => false;
    await editor.previewHistory();
    assert.equal(editor.state.history, null);
    assert.match(editor.state.historyMessage, /No previous compatible/);
    editor.line.data.measurement_profile_id = { id: 23 };
    editor.state.history = null;
    await editor.previewHistory();
    assert.equal(saves, 1);
    assert.equal(editor.state.history, null);
});

test('first-column inputs accept more than two digits without truncation', async () => {
    const { input, requests } = widget();
    for (const text of ['100', '125', '33.5', '125 1/2']) {
        input.onFocus(); type(input, text);
        const commit = input.onBlur();
        requests.shift()(); await commit;
        assert.equal(input.formattedValue, text);
    }
});

test('required counters and missing lists use only the active category', () => {
    const category = source.slice(source.indexOf('    get categoryMeasurements()'), source.indexOf('    get optionalMeasurements()'));
    const missing = source.slice(source.indexOf('    get missingMandatoryMeasurements()'), source.indexOf('    selectLine(event)'));
    const Editor = new Function(`return class { ${category} ${missing} };`)();
    const editor = new Editor();
    const classic = { data: { measurement_required: true, selected: false, value: 125 } };
    const modern = { data: { measurement_required: true, selected: true, value: 0 } };
    editor.classicAvailable = true;
    editor.classicRows = [{ measurement: classic }];
    editor.measurements = [classic, modern];
    editor.measurementValue = m => m.data.value;
    editor.isClassic = true;
    assert.deepEqual(editor.requiredMeasurements, [classic]);
    assert.deepEqual(editor.missingMandatoryMeasurements, []);
    editor.isClassic = false;
    assert.deepEqual(editor.requiredMeasurements, [classic, modern]);
    assert.deepEqual(editor.missingMandatoryMeasurements, [modern]);
});

test('second-column free text commits exactly without numeric or fraction formatting', async () => {
    const { input, requests, invalid, notices } = widget();
    input.props.freeText = true;
    for (const text of ['"', "'", "''", "''''", '1"', '1/2', '33.5', 'ABC', '331/2', '  ABC / xyz  ', '-34', '<script>']) {
        input.onFocus(); type(input, text);
        const commit = input.onBlur();
        requests.shift()(); await commit;
        assert.equal(input.state.text, text);
        assert.equal(input.formattedValue, text);
    }
    assert.deepEqual(invalid, []);
    assert.deepEqual(notices, []);
});

test('typing, partial fractions, backspace and replacement retain exact draft without RPC', () => {
    const { input, effects, requests, notices } = widget();
    input.onFocus();
    for (const text of ['3', '33', '34', '34 ', '34 1', '34 1/', '34 1/2', '34 1/', '', '33 1/2', '33½', '33.5', '34 3/4']) {
        type(input, text);
        effects.forEach(effect => effect());
        assert.equal(input.state.text, text);
        assert.equal(input.state.error, '');
    }
    assert.equal(requests.length, 0);
    assert.equal(notices.length, 0);
});

test('late onchange cannot replace a newer draft or refocused field', async () => {
    const { input, effects, requests, listeners } = widget();
    input.onFocus(); type(input, '3');
    const first = input.onBlur();
    effects.forEach(effect => effect());
    assert.equal(input.state.text, '3');
    input.onFocus(); type(input, '33 1/2');
    requests.shift()(); await first;
    effects.forEach(effect => effect());
    assert.equal(input.state.text, '33 1/2');
    const proms = []; listeners.NEED_LOCAL_CHANGES({ detail: { proms } });
    requests.shift()(); await Promise.all(proms);
    assert.equal(input.props.record.data.inch_input, '33 1/2');
    assert.equal(input.state.text, '33 1/2');
});

test('two fields commit independently and invalid values are blocked only at commit', async () => {
    const first = widget(), second = widget();
    first.input.onFocus(); second.input.onFocus();
    type(first.input, '34 1/2'); type(second.input, '34.5');
    const a = first.input.onBlur(), b = second.input.onBlur();
    second.requests.shift()(); first.requests.shift()(); await Promise.all([a, b]);
    assert.equal(first.input.state.text, '34 1/2');
    assert.equal(second.input.state.text, '34.5');
    for (const text of ['-34', '-34 1/2', '34 1/']) {
        type(first.input, text); await first.input.commit();
        assert.equal(first.input.state.text, text);
        assert.equal(first.requests.length, 0);
    }
    assert.equal(first.invalid.length, 3);
});


test('required counter reads local drafts immediately and falls back after acknowledgement', () => {
    const methods = source.slice(source.indexOf('    measurementDraft('), source.indexOf('    get measurements()'));
    const getter = source.slice(source.indexOf('    get completedRequiredCount()'), source.indexOf('    get missingRequiredCount()'));
    const Counter = new Function('canonicalMeasurement', 'parseGentsInches', `return class { ${methods} ${getter} };`)(canonicalMeasurement, parseGentsInches);
    const counter = new Counter();
    counter.state = { measurementDrafts: {} };
    counter.showReferenceGuide = true;
    const a = { id: 'a', data: { inch_value: 0 } }, b = { id: 'b', data: { inch_value: 0 } };
    counter.requiredMeasurements = [a, b];
    assert.equal(counter.completedRequiredCount, 0);
    counter.measurementDraft(a, '3'); assert.equal(counter.completedRequiredCount, 1);
    counter.measurementDraft(a, '33'); assert.equal(counter.completedRequiredCount, 1);
    counter.measurementDraft(b, '34 1/2'); assert.equal(counter.completedRequiredCount, 2);
    counter.measurementDraft(a, ''); assert.equal(counter.completedRequiredCount, 1);
    counter.measurementDraft(a, '34 1/'); assert.equal(counter.completedRequiredCount, 1);
    a.data.inch_value = 34.5;
    counter.measurementDraft(a, null); assert.equal(counter.completedRequiredCount, 2);
});


test('saving during focus never changes the typed representation', async () => {
    const {input, requests, effects, listeners} = widget('33 1/2');
    for (const text of ['33', '33 1/2', '33½', '33.5', '34 3/4']) {
        input.onFocus(); type(input, text);
        const proms = []; listeners.NEED_LOCAL_CHANGES({detail:{proms}});
        if (requests.length) requests.shift()();
        await Promise.all(proms);
        effects.forEach(effect => effect());
        assert.equal(input.state.text, text);
        assert.equal(input.state.focused, true);
        assert.equal(input.props.record.data.inch_input, canonicalMeasurement(text));
    }
});


test('Stacked halves appear only after commit and never while editing or awaiting onchange', async () => {
    const {input, requests} = widget('33 1/2');
    assert.equal(input.showFormattedValue,true);
    input.onFocus(); assert.equal(input.showFormattedValue,false);
    type(input,'34 1/2'); assert.equal(input.state.text,'34 1/2');
    const done=input.onBlur(); assert.equal(input.showFormattedValue,false);
    requests.shift()(); await done;
    assert.equal(input.showFormattedValue,true);
    input.onFocus(); assert.equal(input.showFormattedValue,false);
    assert.equal(input.state.text,'34 1/2');
});


test('explicit history application flushes drafts and enables filled optional rows without replacing values', async () => {
    const method = source.slice(source.indexOf('    async applyHistory()'), source.indexOf('    async convertUnit('));
    const HistoryEditor = new Function('_t', `return class { ${method} };`)(text => text);
    for (const language of ['ur', 'en']) for (const mode of ['classic', 'modern']) {
        const editor = new HistoryEditor();
        const row = { data: { measurement_key: '1:0', value: 0, selected: false }, async update(values) { Object.assign(this.data, values); } };
        const history = { source_id: 8, order: 'Saved source', measurements: [{ key: '1:0', value: 33.5, input_text: '33 1/2' }] };
        const snapshot = JSON.stringify(history);
        editor.state = { history, measurementLang: language };
        editor.measurements = [row];
        editor.line = { data: { interface_mode: mode }, async update(values) { Object.assign(this.data, values); } };
        editor.props = { readonly: false, record: { model: { bus: { trigger(name, detail) {
            assert.equal(name, 'NEED_LOCAL_CHANGES');
            detail.proms.push(Promise.resolve().then(() => { row.data.value = 125.5; row.data.input_text = '125.5'; return true; }));
        } } } } };
        await editor.applyHistory();
        assert.equal(row.data.value, 125.5);
        assert.equal(row.data.input_text, '125.5');
        assert.equal(row.data.selected, true);
        assert.equal(editor.state.measurementLang, language);
        assert.equal(editor.line.data.interface_mode, mode);
        assert.equal(JSON.stringify(history), snapshot);
    }
});
