import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
const source = await readFile(new URL('../../static/src/js/style_editor.js', import.meta.url), 'utf8');
const methods = source.slice(source.indexOf('    get classicAvailable()'), source.indexOf('    get answers()'));
const Editor = new Function(`return class { ${methods} };`)();
function editor({ saved = false, mode = false, valid = true } = {}) {
    const e = new Editor();
    e.state = { measurementLang: 'ur' };
    e.measurements = [];
    const data = { classic_available: true, interface_mode: mode, inch_input: '', measurement_2: '' };
    const calls = [];
    e.line = { resId: saved ? 1 : undefined, data, async update(values) { calls.push(values); Object.assign(data, values); } };
    e.props = { readonly: false, record: { model: { bus: { trigger(name, detail) {
        assert.equal(name, 'NEED_LOCAL_CHANGES');
        detail.proms.push(Promise.resolve().then(() => { data.inch_input = '34 1/2'; data.measurement_2 = '40 1/2'; return valid; }));
    } } } } };
    return { e, calls };
}
test('new gents default to Classic and historical unset modes preserve Modern', () => {
    assert.equal(editor().e.isClassic, true);
    assert.equal(editor({ saved: true }).e.interfaceMode, 'modern');
    assert.equal(editor({ saved: true, mode: 'classic' }).e.isClassic, true);
    const { e } = editor(); e.line.data.classic_available = false;
    assert.equal(e.isClassic, false);
});
test('mode switching flushes drafts, preserves fractions and leaves language independent', async () => {
    const { e } = editor();
    for (const lang of ['ur', 'en']) {
        e.state.measurementLang = lang;
        for (const mode of ['modern', 'classic']) {
            await e.setInterfaceMode(mode);
            assert.equal(e.interfaceMode, mode);
            assert.equal(e.state.measurementLang, lang);
            assert.equal(e.line.data.inch_input, '34 1/2');
            assert.equal(e.line.data.measurement_2, '40 1/2');
        }
    }
});
test('invalid drafts and ineligible garments cannot switch or discard input', async () => {
    const { e, calls } = editor({ valid: false });
    await e.setInterfaceMode('modern'); assert.equal(calls.length, 0);
    e.line.data.classic_available = false;
    await e.setInterfaceMode('classic'); assert.equal(calls.length, 0);
});

test('Classic keeps Western digits in Urdu captions and dropdown text without mutating data', () => {
    const { e } = editor();
    const pocket = { en: '2 Side Pocket', ur: '۲ سائیڈ جیب' };
    assert.equal(e.classicLabel(pocket), '2 سائیڈ جیب');
    assert.equal(pocket.ur, '۲ سائیڈ جیب');
    assert.equal(e.classicLabel({ field: 'classic_five_btn', en: '5 Btn', ur: '۵ بٹن' }), '5 Btn');
    assert.equal(e.classicLabel({ field: 'classic_two_jeb', en: '2 Jeb', ur: '۲ جیب' }), '2 Jeb');
    assert.equal(e.classicDigits('ڈیزائن ٥ / سائز ۲'), 'ڈیزائن 5 / سائز 2');
    assert.equal(e.classicDigits('34 1/2'), '34 1/2');
    assert.equal(e.classicDigits(9), '9');
    e.state.measurementLang = 'en';
    assert.equal(e.classicLabel(pocket), '2 Side Pocket');
});

test('Shirt Classic shows only configured reference identities in fixed order', () => {
    const { e } = editor();
    e.isShirtClassic = true;
    e.line.data.classic_schema = { rows: [
        {key:'2:8', en:'Length', ur:'لمبائی', boxes:1},
        {key:'1:8', en:'Chest', ur:'چھاتی', boxes:1},
    ]};
    e.measurements = [
        {data: {measurement_key:'1:8', measurement_label:'Configured Chest', measurement_urdu:'چھاتی'}},
        {data: {measurement_key:'2:8', measurement_label:'Modern Length', classic_english_label:'Length', classic_urdu_label:'لمبائی'}},
        {data: {measurement_key:'3:8', measurement_label:'Extra measurement', classic_sequence:5}},
    ];
    assert.deepEqual(e.classicRows.map(r => r.key), ['2:8','1:8']);
    assert.equal(e.classicRows[0].en, 'Length');
    assert.equal(e.classicRows[0].boxes, 1);
    assert.equal(e.measurements.length, 3); // Modern's input data is intact.
    e.measurements = [];
    assert.equal(e.classicRows.length, 2);
    assert.equal(e.classicRows[0].measurement, undefined); // Existing missing-configuration warning.
});


test('Pant maps six configured identities without removing Modern measurements', () => {
    const {e} = editor();
    e.isPantClassic = true;
    e.line.data.classic_schema = {rows: Array.from({length:6}, (_,i)=>({key:`${i}:7`, boxes:2}))};
    e.measurements = Array.from({length:12}, (_,i)=>({data:{measurement_key:`${i}:7`}}));
    assert.equal(e.classicRows.length,6);
    assert.ok(e.classicRows.every(r=>r.measurement && r.boxes===2));
    assert.equal(e.measurements.length,12);
});

test('Classic resolves the selected profile entry instead of starter group IDs or stale rows', () => {
    const {e} = editor();
    e.isPantClassic = true;
    e.line.data.classic_schema = {rows:[{key:'1:20',measurement_key:'1:20',template_line_id:200,boxes:2}]};
    e.measurements = [
        {data:{measurement_key:'1:7',template_line_id:{id:70}}},
        {data:{measurement_key:'1:20',template_line_id:{id:190}}},
        {data:{measurement_key:'1:20',template_line_id:{id:200}}},
    ];
    assert.equal(e.classicRows[0].measurement,e.measurements[2]);
    e.line.data.classic_schema = {rows:[{key:'1:7',measurement_key:'1:7',template_line_id:70,boxes:2}]};
    assert.equal(e.classicRows[0].measurement,e.measurements[0]);
    assert.equal(e.measurements.length,3);
});


test('Classic resolves loaded template records before Modern display deduplication', () => {
    for (const kind of ['gents', 'waistcoat', 'coat', 'shirt', 'pant']) {
        const {e} = editor();
        const legacy = {data:{measurement_key:'1:20', template_line_id:false, measurement_applicable:true, value:17}};
        const configured = {data:{measurement_key:'1:20', template_line_id:{id:200}, measurement_applicable:true, value:33.5}};
        const inactive = {data:{measurement_key:'1:20', template_line_id:{id:200}, measurement_applicable:false, value:99}};
        e.line.data.classic_schema = {kind, rows:[{key:'length',measurement_key:'1:20',template_line_id:200,boxes:2}]};
        e.line.data.measurement_line_ids = {records:[legacy,inactive,configured]};
        e.measurements = [legacy]; // Modern's deduplicated presentation list.
        assert.equal(e.classicRows[0].measurement, configured);
        assert.equal(legacy.data.value, 17);
        assert.equal(configured.data.value, 33.5);
        e.line.data.measurement_line_ids.records = [legacy];
        assert.equal(e.classicRows[0].measurement, undefined, 'Never substitute an unrelated legacy row for a missing configured entry');
    }
});
