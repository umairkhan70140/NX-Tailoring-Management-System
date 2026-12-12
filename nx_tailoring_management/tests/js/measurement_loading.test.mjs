import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const source = await readFile(new URL('../../static/src/js/style_editor.js', import.meta.url), 'utf8');
const method = source.slice(source.indexOf('    async loadGarmentConfig('), source.indexOf('    setLanguage('));
const Loader = new Function(`return class { ${method} };`)();
function loader(data = {}) {
    const item = new Loader();
    item.garmentTypeId = 1;
    item.line = { data };
    item.state = { currentGarmentConfig: null };
    item._garmentConfigCache = {};
    item.requests = [];
    item.orm = { read: (...args) => new Promise((resolve, reject) => item.requests.push({ args, resolve, reject })) };
    return item;
}

test('main measurement view reuses live related fields without RPC or repeat state replacement', async () => {
    const data = { garment_guide_image: 'shalwar_kameez_measurement_guide.png',
        garment_write_date: '2026-11-10', has_configured_guide_image: false,
        measurement_guide_image: false, measurement_diagram: false };
    const item = loader(data);
    const first = await item.loadGarmentConfig(1);
    await item.loadGarmentConfig(1); await item.loadGarmentConfig(1);
    assert.equal(item.requests.length, 0);
    assert.equal(item.state.currentGarmentConfig, first);
    data.garment_write_date = '2026-11-11';
    data.has_configured_guide_image = true;
    await item.loadGarmentConfig(1);
    assert.equal(item.state.currentGarmentConfig.write_date, '2026-11-11');
    assert.equal(item.state.currentGarmentConfig.has_configured_guide_image, true);
});

test('fallback coalesces concurrent reads and asks for binary sizes only', async () => {
    const item = loader();
    const calls = [item.loadGarmentConfig(1), item.loadGarmentConfig(1), item.loadGarmentConfig(1)];
    assert.equal(item.requests.length, 1);
    assert.deepEqual(item.requests[0].args[3], { context: { bin_size: true } });
    item.requests[0].resolve([{ id: 1, guide_image_filename: 'shalwar_kameez_measurement_guide.png' }]);
    await Promise.all(calls);
    assert.equal(item.state.currentGarmentConfig.id, 1);
    const refresh = item.loadGarmentConfig(1);
    assert.equal(item.requests.length, 2); // no indefinite stale configuration cache
    item.requests[1].resolve([{ id: 1, guide_image_filename: 'changed.png' }]);
    await refresh;
    assert.equal(item.state.currentGarmentConfig.guide_image_filename, 'changed.png');
});

test('late responses and failed reads cannot replace another garment or poison retries', async () => {
    const item = loader();
    const first = item.loadGarmentConfig(1);
    item.garmentTypeId = 2; item.line = { data: {} };
    const second = item.loadGarmentConfig(2);
    item.requests[1].resolve([{ id: 2 }]); await second;
    item.requests[0].resolve([{ id: 1 }]); await first;
    assert.equal(item.state.currentGarmentConfig.id, 2);
    const failure = item.loadGarmentConfig(2);
    item.requests[2].reject(new Error('offline')); await failure;
    const retry = item.loadGarmentConfig(2);
    item.requests[3].resolve([{ id: 2 }]); await retry;
    assert.equal(item.state.currentGarmentConfig.id, 2);
});

const classicMethods = source.slice(source.indexOf('    get classicGuideSource()'), source.indexOf('    get measurementGuideImage()'));
const ClassicGuide = new Function(`return class { ${classicMethods} };`)();
test('Classic follows configured guides, clears failed images and switches without stale sources', () => {
    const guide = new ClassicGuide();
    guide.state = { classicGuideError: null };
    guide.line = { data: {} };
    guide.selectedGarmentConfig = { guide_image_filename: 'configured-guide.png' };
    guide.defaultStaticGuideImage = '/configured-guide.png?v=1';
    assert.equal(guide.classicGuideImage, '/configured-guide.png?v=1');
    guide.onClassicGuideImageError();
    assert.equal(guide.classicGuideImage, null);
    guide.selectedGarmentConfig = { guide_image_filename: 'another-guide.png' };
    guide.defaultStaticGuideImage = '/another-guide.png?v=2';
    assert.equal(guide.classicGuideImage, '/another-guide.png?v=2');
    guide.onClassicGuideImageError({ target: { getAttribute: () => '/configured-guide.png?v=1' } });
    assert.equal(guide.classicGuideImage, '/another-guide.png?v=2');
    guide.hasConfiguredGuideImage = true;
    guide.selectedGarmentConfig = { measurement_guide_image: true };
    guide.configuredGuideImageUrl = '/web/image?model=tailoring.garment.type&id=7&field=measurement_guide_image';
    assert.equal(guide.classicGuideImage, guide.configuredGuideImageUrl);
    guide.selectedGarmentConfig = {};
    assert.equal(guide.classicGuideImage, null);
    guide.hasConfiguredGuideImage = false;
    // A name-based legacy fallback must not override missing Classic configuration.
    guide.defaultStaticGuideImage = '/inferred-image.png';
    assert.equal(guide.classicGuideImage, null);
});


const initializationSource = source.slice(source.indexOf('const measurementInitializations'), source.indexOf('class MeasurementValue'));
const ensureInitialization = new Function(`${initializationSource.replace('export function', 'function')}; return ensureMeasurementInitialization;`)();

test('initialization readiness survives editor remounts without copying measurement values', async () => {
    const form = {};
    let calls = 0;
    const initialize = async () => { calls++; };
    const first = ensureInitialization(form, 10, 'customer:1/profile:2', initialize);
    await first.promise;
    const remounted = ensureInitialization(form, 10, 'customer:1/profile:2', initialize);
    await remounted.promise;
    assert.equal(first, remounted);
    assert.equal(first.pending, false);
    assert.equal(calls, 1);
});

test('concurrent mounts share initialization and failed initialization remains retryable', async () => {
    const form = {};
    let reject;
    let calls = 0;
    const first = ensureInitialization(form, 1, 'context', () => {
        calls++;
        return new Promise((resolve, fail) => { reject = fail; });
    });
    const second = ensureInitialization(form, 1, 'context', () => { calls++; });
    assert.equal(first, second);
    await Promise.resolve();
    reject(new Error('offline'));
    await assert.rejects(first.promise, /offline/);
    const retry = ensureInitialization(form, 1, 'context', async () => { calls++; });
    await retry.promise;
    assert.equal(calls, 2);
});

test('readiness is isolated by form, garment line and configuration/customer context', async () => {
    let calls = 0;
    const initialize = async () => { calls++; };
    const first = {}, other = {};
    for (const [form, line, signature] of [
        [first, 1, 'customer:1/company:1/profile:1'],
        [other, 1, 'customer:1/company:1/profile:1'],
        [first, 2, 'customer:1/company:1/profile:1'],
        [first, 1, 'customer:2/company:1/profile:1'],
        [first, 1, 'customer:2/company:2/profile:1'],
        [first, 1, 'customer:2/company:2/profile:2'],
    ]) await ensureInitialization(form, line, signature, initialize).promise;
    assert.equal(calls, 6);
});

test('an older failed initialization cannot invalidate a newer configuration', async () => {
    const form = {};
    let fail;
    const old = ensureInitialization(form, 1, 'old', () => new Promise((resolve, reject) => { fail = reject; }));
    await Promise.resolve();
    const current = ensureInitialization(form, 1, 'new', async () => {});
    await current.promise;
    fail(new Error('old request failed'));
    await assert.rejects(old.promise);
    assert.equal(ensureInitialization(form, 1, 'new', () => assert.fail('must reuse current readiness')), current);
});


test('cached initialization restores native nested editability without repeating configuration RPCs', async () => {
    const methods = source.slice(source.indexOf('    initializationRows('), source.indexOf('    async initialize(line'));
    const Editor = new Function('ensureMeasurementInitialization', 'toRaw', `return class { ${methods} };`)(ensureInitialization, value => value);
    const root = {};
    let setups = 0, edits = 0;
    const child = { switchMode: async mode => { assert.equal(mode, 'edit'); edits++; } };
    const line = { resId: 1, switchMode: child.switchMode, data: { style_answer_ids: { records: [child] }, measurement_line_ids: { records: [child] } } };
    for (let mount = 0; mount < 2; mount++) {
        const editor = new Editor();
        Object.assign(editor, {props: {record: root}, state: {}, initializationSignature: 'same config', initialize: async () => { setups++; }});
        await editor.initializeOnce(line);
        assert.equal(editor.state.loading, false);
    }
    assert.equal(setups, 1);
    assert.equal(edits, 6, 'line and nested records enter edit mode on both mounts');
});


test('readiness signature follows configuration and customer context, never entered values or language/mode', () => {
    const getter = source.slice(source.indexOf('    get initializationSignature()'), source.indexOf('    async initializeOnce('));
    const Editor = new Function(`return class { ${getter} };`)();
    const editor = new Editor();
    const order = {company_id: {id: 1}, partner_id: {id: 2}, gender: 'gents'};
    const data = {garment_type_id: {id: 3}, measurement_profile_id: {id: 4}, garment_write_date: 'v1', classic_schema: {rows: [{key: '1:2'}]}, configured_measurement_type_ids: {records: [{resId: 1}]}};
    editor.props = {record: {data: order}};editor.line = {data};
    const initial = editor.initializationSignature;
    Object.assign(data, {interface_mode: 'modern', measurement_lang: 'en', inch_input: '125 1/2', measurement_2: String.fromCharCode(39).repeat(4)});
    order.measurement_lang = 'en';
    assert.equal(editor.initializationSignature, initial);
    for (const [object, field, value] of [
        [order, 'partner_id', {id: 5}], [order, 'company_id', {id: 6}], [order, 'gender', 'ladies'],
        [data, 'measurement_profile_id', {id: 7}], [data, 'garment_type_id', {id: 8}],
        [data, 'garment_write_date', 'v2'], [data, 'classic_schema', {rows: [{key: '9:10'}]}],
        [data, 'configured_measurement_type_ids', {records: [{resId: 9}]}],
    ]) {
        const previous = object[field];object[field] = value;
        assert.notEqual(editor.initializationSignature, initial, field);
        object[field] = previous;
    }
});


const lifecycleMethods = source.slice(source.indexOf('    initializationRows('), source.indexOf('    async initialize(line'));
const LifecycleEditor = new Function('ensureMeasurementInitialization', 'toRaw', `return class { ${lifecycleMethods} };`)(ensureInitialization, value => value);
function lifecycleEditor(form, line, initialize) {
    const editor = new LifecycleEditor();
    Object.assign(editor, {props: {record: form}, line, state: {}, initializationSignature: 'same configuration', initialize});
    return editor;
}
function child(data) { return {data, switchMode: async () => {}}; }

test('Discard removing setup-created measurement/style rows invalidates readiness on the same form and saved line', async () => {
    const form = {};
    const line = {resId: 71, switchMode: async () => {}, data: {
        measurement_line_ids: {records: []}, style_answer_ids: {records: []},
    }};
    let calls = 0;
    const initialize = async () => {
        calls++;
        if (!line.data.measurement_line_ids.records.length) line.data.measurement_line_ids.records.push(child({measurement_key: '4:8', template_line_id: {id: 10}}));
        if (!line.data.style_answer_ids.records.length) line.data.style_answer_ids.records.push(child({option_id: {id: 11}}));
    };
    await lifecycleEditor(form, line, initialize).initializeOnce(line);
    line.data = {...line.data, measurement_line_ids: {records: []}, style_answer_ids: {records: []}};
    await Promise.all([
        lifecycleEditor(form, line, initialize).initializeOnce(line),
        lifecycleEditor(form, line, initialize).initializeOnce(line),
    ]);
    assert.equal(calls, 2, 'exactly one replacement initialization after Discard');
    assert.equal(line.data.measurement_line_ids.records.length, 1);
    assert.equal(line.data.style_answer_ids.records.length, 1);
    await lifecycleEditor(form, line, initialize).initializeOnce(line);
    assert.equal(calls, 2, 'normal remount after recovery does not initialize again');
    line.data.style_answer_ids.records = [];
    await lifecycleEditor(form, line, initialize).initializeOnce(line);
    assert.equal(calls, 3, 'style-only Discard is detected too');
});

test('typing, value Discard and save/reopen identities do not invalidate readiness', async () => {
    const form = {};
    const measurement = child({measurement_key: '4:8', template_line_id: {id: 10}, value_input: '33 1/2', measurement_2: 'ABC'});
    const style = child({option_id: {id: 11}, choice_id: {id: 12}});
    const line = {resId: 72, switchMode: async () => {}, data: {
        measurement_line_ids: {records: [measurement]}, style_answer_ids: {records: [style]},
    }};
    let calls = 0;
    const initialize = async () => { calls++; };
    await lifecycleEditor(form, line, initialize).initializeOnce(line);
    measurement.data.value_input = '125 1/2';
    measurement.data.measurement_2 = String.fromCharCode(39).repeat(4);
    style.data.choice_id = {id: 13};
    await lifecycleEditor(form, line, initialize).initializeOnce(line);
    assert.equal(measurement.data.value_input, '125 1/2');
    assert.equal(measurement.data.measurement_2, String.fromCharCode(39).repeat(4));
    // Native Discard/reload may replace child objects and revert values, while
    // their configured identities remain the same.
    line.data.measurement_line_ids.records = [child({...measurement.data, value_input: '33 1/2', measurement_2: 'ABC'})];
    line.data.style_answer_ids.records = [child({...style.data, choice_id: {id: 12}})];
    await lifecycleEditor(form, line, initialize).initializeOnce(line);
    assert.equal(calls, 1);
});
