import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { DEFAULT_STYLE_LANGUAGE, styleLabel, styleMessage, setSharedStyleLanguage } from '../../static/src/js/style_language.js';
import { parseGentsInches, formatMeasurement, canonicalMeasurement } from '../../static/src/js/gents_inch_parser.js';

function editor(notifications = [], dialogs = []) {
    // Exercise the actual editor methods without booting an Odoo browser.
    const source = fs.readFileSync(new URL('../../static/src/js/style_editor.js', import.meta.url), 'utf8')
        .replace(/^import .*;\r?$/gm, '')
        .replace(/^export /gm, '');
    const context = {
        Component: class { constructor(props) { this.props = props; } },
        FloatField: class {
            parse(v) { return parseGentsInches(v); }
            formatValue(v) { return formatMeasurement(v); }
        },
        Field: class {},
        standardFieldProps: {},
        useState: value => value,
        useEffect: () => {},
        useService: (name) => {
            if (name === 'notification') return { add: (msg, opts) => notifications.push({ msg, opts }) };
            if (name === 'dialog') return { add: (comp, opts) => dialogs.push(opts) };
            return {};
        },
        _t: (str) => str,
        ConfirmationDialog: class {},
        registry: { category: () => ({ add() {} }) },
        DEFAULT_STYLE_LANGUAGE, styleLabel, styleMessage, setSharedStyleLanguage,
        parseGentsInches, formatMeasurement,
    };
    vm.runInNewContext(`${source}\nglobalThis.Editor = TailoringStyleEditor; globalThis.GentsInchField = GentsInchField;`, context);
    const instance = new context.Editor({ name: 'order_line_ids', record: { data: { order_line_ids: { records: [] } } } });
    instance.setup();
    instance.GentsInchField = context.GentsInchField;
    return instance;
}

test('Urdu is the editor default and one state controls both panels', () => {
    const instance = editor();
    assert.equal(instance.state.measurementLang, 'ur');
    instance.setLanguage('en');
    assert.equal(instance.state.measurementLang, 'en');
    instance.setLanguage('ur');
    assert.equal(instance.state.measurementLang, 'ur');
    assert.equal(instance.state.styleLang, undefined);
});

test('setLanguage updates measurement_lang on record and line when update function is available', () => {
    let updatedRecord = null, updatedLine = null;
    const line = { update: (vals) => { updatedLine = vals; } };
    const instance = editor();
    instance.props.record.data.order_line_ids.records = [line];
    instance.props.record.update = (vals) => { updatedRecord = vals; };
    instance.setLanguage('en');
    assert.equal(updatedRecord?.measurement_lang, 'en');
    assert.equal(updatedLine?.measurement_lang, 'en');
    assert.equal(instance.state.measurementLang, 'en');
});

test('configurable style labels and choices translate with English fallback', () => {
    assert.equal(styleLabel('Collar Style', 'کالر کا اسٹائل', 'ur'), 'کالر کا اسٹائل');
    assert.equal(styleLabel('Ban Collar', 'بین کالر', 'ur'), 'بین کالر');
    assert.equal(styleLabel('Custom choice', '', 'ur'), 'Custom choice');
    assert.equal(styleLabel('Custom choice', '   ', 'ur'), 'Custom choice');
    assert.equal(styleLabel('Ban Collar', 'بین کالر', 'en'), 'Ban Collar');
});

test('saved-choice and applicability messages use the same display language', () => {
    assert.equal(styleMessage('savedChoice', 'ur'), 'محفوظ شدہ انتخاب');
    assert.equal(styleMessage('savedConfiguration', 'ur'), 'محفوظ شدہ ترتیب');
    assert.equal(styleMessage('notApplicable', 'ur'), 'فی الحال لاگو نہیں');
    assert.equal(styleMessage('selectOption', 'ur'), 'ایک آپشن منتخب کریں');
    assert.equal(styleMessage('noOptions', 'ur'), 'کوئی آپشن ترتیب نہیں دیا گیا');
    assert.equal(styleMessage('refresh', 'ur'), 'ترتیب دوبارہ لوڈ کریں');
    assert.equal(styleMessage('refresh', 'en'), 'Refresh Configuration');
    assert.equal(styleMessage('saveCustomerMeasurements', 'ur'), 'کسٹمر پیمائشیں محفوظ کریں');
    assert.equal(styleMessage('saveCustomerMeasurements', 'en'), 'Save Customer Measurements');
    assert.equal(styleMessage('loadLastMeasurements', 'ur'), 'پچھلی پیمائشیں لوڈ کریں');
    assert.equal(styleMessage('loadLastMeasurements', 'en'), 'Load Last Measurements');
    assert.equal(styleMessage('saveAsTemplate', 'ur'), 'کسٹمر پیمائش کا ٹیمپلیٹ محفوظ کریں');
    assert.equal(styleMessage('saveAsTemplate', 'en'), 'Save as Customer Measurement Template');
    assert.equal(styleMessage('savedChoice', 'en'), 'Saved choice');
});

test('language switching preserves answer IDs, applicability and unsaved inch values', () => {
    const instance = editor();
    let writes = 0;
    const answer = { id: 7, data: {
        question_label: 'Collar Style', choice_label: 'Ban Collar', choice_id: { id: 31, display_name: 'Ban Collar' },
        applicable: true, bilingual_style: { question_urdu: 'کالر کا اسٹائل', saved_choice_urdu: 'بین کالر',
            choices: [{ id: 31, name: 'Ban Collar', name_urdu: 'بین کالر', active: true }] },
    }, update: () => { writes++; } };
    const garment = { id: 1, data: { style_answer_ids: { records: [answer] },
        measurement_line_ids: { records: [{ data: { value: 33.5, inch_value: 33.5, selected: true } }] } } };
    instance.props.record.data.order_line_ids.records = [garment];
    const before = JSON.stringify(garment.data);
    for (const language of ['en', 'ur', 'en', 'ur']) {
        instance.setLanguage(language);
        assert.equal(instance.styleQuestion(answer), language === 'ur' ? 'کالر کا اسٹائل' : 'Collar Style');
        assert.equal(instance.styleSavedChoice(answer), language === 'ur' ? 'بین کالر' : 'Ban Collar');
        assert.equal(instance.styleChoices(answer)[0].id, 31);
    }
    assert.equal(JSON.stringify(garment.data), before);
    assert.equal(writes, 0);
});

test('custom options are supported and historical untranslated text remains readable', () => {
    const instance = editor();
    const answer = { data: { question_label: 'Original question', choice_label: 'Original saved choice',
        choice_id: { id: 95 }, bilingual_style: { choices: [{ id: 95, name: 'Client option', name_urdu: 'صارف کا انتخاب', active: true }] } } };
    assert.equal(instance.styleQuestion(answer), 'Original question');
    assert.equal(instance.styleSavedChoice(answer), 'Original saved choice');
    assert.equal(instance.styleChoiceName(instance.styleChoices(answer)[0]), 'صارف کا انتخاب');
});

test('only explicitly changing a choice updates its stable ID', async () => {
    const instance = editor();
    let update;
    const answer = { data: { applicable: true, bilingual_style: { choices: [
        { id: 23, name: 'English choice', name_urdu: 'اردو انتخاب', active: true },
        { id: 24, name: 'Archived', active: false },
    ] } }, update: async value => { update = value; } };
    await instance.changeStyleChoice(answer, { target: { value: '23' } });
    assert.equal(update.choice_id.id, 23);
    assert.equal(update.choice_id.display_name, 'English choice');
    update = undefined;
    await instance.changeStyleChoice(answer, { target: { value: '24' } });
    assert.equal(update, undefined);
    answer.data.applicable = false;
    await instance.changeStyleChoice(answer, { target: { value: '23' } });
    assert.equal(update, undefined);
});

test('template keeps a single switcher and native measurement inputs', () => {
    const template = fs.readFileSync(new URL('../../static/src/xml/style_editor.xml', import.meta.url), 'utf8');
    assert.equal((template.match(/aria-label="Style and Measurement Language Switcher"/g) || []).length, 1);
    assert.match(template, /aria-label="Interface mode"/);
    assert.match(template, /styleQuestion\(answer\)/);
    assert.match(template, /styleChoiceName\(choice\)/);
    assert.match(template, /styleSavedChoice\(answer\)/);
    assert.match(template, /GentsInchField name="'inch_input'"/);
    assert.match(template, />in<\/span>/);
});

test('invalid display language is ignored', () => {
    const state = { measurementLang: 'ur' };
    setSharedStyleLanguage(state, 'unexpected');
    assert.equal(state.measurementLang, 'ur');
});

test('saveCustomerMeasurements blocks saving when mandatory measurements are missing', () => {
    const notifications = [], dialogs = [];
    const instance = editor(notifications, dialogs);
    const m1 = { id: 1, data: { measurement_key: '1:1', measurement_label: 'Chest', measurement_urdu: 'چھاتی', measurement_required: true, measurement_applicable: true, value: 0, inch_value: 0 } };
    const m2 = { id: 2, data: { measurement_key: '2:1', measurement_label: 'Shoulder', measurement_urdu: 'کندھے', measurement_required: true, measurement_applicable: true, value: 0, inch_value: 0 } };
    const m3 = { id: 3, data: { measurement_key: '3:1', measurement_label: 'Belly', measurement_urdu: 'پیٹ', measurement_required: false, measurement_applicable: true, value: 0, inch_value: 0 } };
    const line = { id: 10, data: { garment_type_id: { display_name: 'Shalwar Kameez' }, show_measurement_guide: true, measurement_line_ids: { records: [m1, m2, m3] } } };
    instance.props.record.data.order_line_ids.records = [line];
    instance.setLanguage('en');

    instance.saveCustomerMeasurements();
    assert.equal(dialogs.length, 0); // Confirmation dialog should NOT be shown
    assert.equal(notifications.length, 1);
    assert.equal(notifications[0].opts.type, 'danger');
    assert.ok(notifications[0].msg.includes('Chest, Shoulder'));
    assert.ok(!notifications[0].msg.includes('Belly')); // optional measurement excluded
    assert.equal(instance.isMissingRequired(m1), true);
    assert.equal(instance.isMissingRequired(m2), true);
    assert.equal(instance.isMissingRequired(m3), false);

    // Enter Chest measurement
    m1.data.inch_value = 40.5;
    assert.equal(instance.isMissingRequired(m1), false);
    assert.equal(instance.isMissingRequired(m2), true);

    // Enter Shoulder measurement
    m2.data.inch_value = 18;
    assert.equal(instance.isMissingRequired(m2), false);

    // Now save succeeds and opens confirmation dialog
    instance.saveCustomerMeasurements();
    assert.equal(dialogs.length, 1);
    assert.equal(dialogs[0].title, 'Save Customer Measurements');
});

test('measurement text preserves fractions and decimals without trailing whole-number zeros', () => {
    for (const [input, expected] of [
        ['', ''], ['0', ''], ['40.00', '40'], ['40.50', '40.5'],
        ['40.22', '40.22'], ['40 1/2', '40 1/2'], ['401/2', '40 1/2'],
    ]) {
        assert.equal(canonicalMeasurement(input), expected);
    }
    assert.equal(parseGentsInches('40 1/2'), 40.5);
    assert.equal(parseGentsInches('125'), 125);
    assert.throws(() => canonicalMeasurement('-1'), /Negative measurements/);
});

test('Pant measurement interface displays pant guide, custom diagram, and style heading', () => {
    const instance = editor();
    const line = {
        id: 20,
        data: {
            pant_measurement_input: true,
            garment_type_id: [12, 'Pant'],
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [line];
    assert.equal(instance.showPantGuide, true);
    assert.equal(instance.showReferenceGuide, true);
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/pant_measurement_guide.png?v=19.0.2.0.5');
    assert.equal(instance.stylePanelHeading, 'پتلون کے اسٹائل کی ترتیب');
    instance.setLanguage('en');
    assert.equal(instance.stylePanelHeading, 'Pant Style Configuration');

    // Standard pant without custom diagram uses dedicated static pant guide
    line.data.garment_has_custom_diagram = false;
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/pant_measurement_guide.png?v=19.0.2.0.5');

    // Even if garment_has_custom_diagram is set in database, Measurement Guide strictly uses static PNG file
    line.data.garment_has_custom_diagram = true;
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/pant_measurement_guide.png?v=19.0.2.0.5');

    // Waistcoat strictly loads static waistcoat guide, never /web/image
    const customLine = {
        id: 21,
        data: {
            garment_has_custom_diagram: true,
            garment_type_id: { id: 15, display_name: 'Waistcoat' },
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [customLine];
    instance.state.lineId = 21;
    assert.equal(instance.showReferenceGuide, true);
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/waistcoat_measurement_guide.png?v=19.0.2.0.5');
    assert.equal(instance.measurementGuideImage.includes('/web/image'), false);

    // Shalwar Kameez always loads reference guide and falls back properly on image error
    const skLine = {
        id: 31,
        data: {
            garment_type_id: { id: 1, display_name: 'Shalwar Kameez' },
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [skLine];
    instance.state.lineId = 31;
    assert.equal(instance.showMeasurementGuide, true);
    assert.equal(instance.showReferenceGuide, true);
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/shalwar_kameez_measurement_guide.png?v=19.0.2.0.5');

    const fakeEv = { target: { src: '/broken/url.png' } };
    instance.onGuideImageError(fakeEv);
    assert.equal(fakeEv.target.src, '/nx_tailoring_management/static/src/img/shalwar_kameez_measurement_guide.png?v=19.0.2.0.5');
});

test('answers filters out non-applicable answers and headings match garment', () => {
    const instance = editor();
    const coatLine = {
        id: 41,
        data: {
            garment_type_id: { id: 3, display_name: 'Coat' },
            coat_measurement_input: true,
            measurement_line_ids: { records: [] },
            style_answer_ids: {
                records: [
                    { id: 101, data: { question_label: 'Lapel Style', applicable: true } },
                    { id: 102, data: { question_label: 'Button Style', applicable: true } },
                    { id: 103, data: { question_label: 'Collar Style', applicable: false } }, // Shalwar Kameez answer
                ],
            },
        },
    };
    instance.props.record.data.order_line_ids.records = [coatLine];
    instance.state.lineId = 41;

    // Only applicable answers must be returned
    assert.equal(instance.answers.length, 2);
    assert.deepEqual(instance.answers.map(a => a.data.question_label), ['Lapel Style', 'Button Style']);

    // Coat heading bilingual
    instance.setLanguage('en');
    assert.equal(instance.stylePanelHeading, 'Coat Style Configuration');
    instance.setLanguage('ur');
    assert.equal(instance.stylePanelHeading, 'کوٹ کے اسٹائل کی ترتیب');

    // Shirt heading bilingual
    const shirtLine = {
        id: 51,
        data: {
            garment_type_id: { id: 6, display_name: 'Shirt' },
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [shirtLine];
    instance.state.lineId = 51;
    instance.setLanguage('en');
    assert.equal(instance.stylePanelHeading, 'Shirt Style Configuration');
    instance.setLanguage('ur');
    assert.equal(instance.stylePanelHeading, 'شرٹ کے اسٹائل کی ترتیب');

    // Verify template ordering: style panel (55%) must appear before measurement panel (25%)
    const template = fs.readFileSync(new URL('../../static/src/xml/style_editor.xml', import.meta.url), 'utf8');
    const measurementIndex = template.indexOf('class="nx_measurement_panel"');
    const styleIndex = template.indexOf('class="nx_style_panel"');
    assert.ok(measurementIndex > 0, 'Measurement panel exists');
    assert.ok(styleIndex > 0, 'Style panel exists');
    assert.ok(styleIndex < measurementIndex, 'Style panel must appear BEFORE measurement panel');
});

test('Shirt measurement interface displays dedicated guide diagram, bilingual labels, and separates mandatory from optional', () => {
    const instance = editor();
    const shirtLine = {
        id: 60,
        data: {
            shirt_measurement_input: true,
            garment_type_id: [6, 'Shirt'],
            measurement_line_ids: {
                records: [
                    { id: 101, data: { measurement_key: '1:1', measurement_group: 'Shirt', measurement_group_urdu: 'شرٹ', measurement_required: false, selected: true, value: 0, inch_value: 0, measurement_applicable: true } },
                    { id: 102, data: { measurement_key: '2:1', measurement_group: 'Shirt', measurement_group_urdu: 'شرٹ', measurement_required: true, selected: true, value: 30, inch_value: 30, measurement_applicable: true } },
                    { id: 103, data: { measurement_key: '3:1', measurement_group: 'Shirt', measurement_group_urdu: 'شرٹ', measurement_required: true, selected: true, value: 0, inch_value: 0, measurement_applicable: true } },
                ],
            },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [shirtLine];
    instance.state.lineId = 60;

    assert.equal(instance.showShirtGuide, true);
    assert.equal(instance.showReferenceGuide, true);
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/shirt_measurement_guide.png?v=19.0.2.0.5');

    const fakeEv = { target: { src: '/broken/url.png' } };
    instance.onGuideImageError(fakeEv);
    assert.equal(fakeEv.target.src, '/nx_tailoring_management/static/src/img/shirt_measurement_guide.png?v=19.0.2.0.5');

    assert.equal(instance.measurementGuideAlt.includes('Shirt'), true);

    const groups = instance.measurementGroups;
    assert.equal(groups.length, 1);
    const group = groups[0];
    assert.equal(group.mandatoryMeasurements.length, 2);
    assert.equal(group.optionalMeasurements.length, 1);
    // Mandatory measurements must appear first in group.measurements
    assert.equal(group.measurements[0].data.measurement_required, true);
    assert.equal(group.measurements[1].data.measurement_required, true);
    assert.equal(group.measurements[2].data.measurement_required, false);
    // 1 completed (value=30)
    assert.equal(group.completed, 1);
    // 1 missing required (value=0 and required=true)
    assert.equal(group.missingRequired, 1);
});

test('Standardized 3-column layout structure and Waistcoat interface with dedicated guide image', () => {
    const instance = editor();
    const waistcoatLine = {
        id: 70,
        data: {
            garment_type_id: [7, 'Waistcoat'],
            measurement_line_ids: {
                records: [
                    { id: 201, data: { measurement_key: '1:1', measurement_group: 'Waistcoat', measurement_group_urdu: 'ویسٹ کوٹ', measurement_label: 'Waistcoat Length', measurement_urdu: 'ویسٹ کوٹ کی لمبائی', measurement_required: true, selected: true, value: 28, inch_value: 28, measurement_applicable: true } },
                    { id: 202, data: { measurement_key: '2:1', measurement_group: 'Waistcoat', measurement_group_urdu: 'ویسٹ کوٹ', measurement_label: 'Shoulder', measurement_urdu: 'کندھے', measurement_required: true, selected: true, value: 17.5, inch_value: 17.5, measurement_applicable: true } },
                    { id: 203, data: { measurement_key: '3:1', measurement_group: 'Waistcoat', measurement_group_urdu: 'ویسٹ کوٹ', measurement_label: 'Chest', measurement_urdu: 'چھاتی', measurement_required: true, selected: true, value: 0, inch_value: 0, measurement_applicable: true } },
                    { id: 204, data: { measurement_key: '4:1', measurement_group: 'Waistcoat', measurement_group_urdu: 'ویسٹ کوٹ', measurement_label: 'Waist', measurement_urdu: 'کمر', measurement_required: true, selected: true, value: 0, inch_value: 0, measurement_applicable: true } },
                    { id: 205, data: { measurement_key: '5:1', measurement_group: 'Waistcoat', measurement_group_urdu: 'ویسٹ کوٹ', measurement_label: 'Armhole', measurement_urdu: 'بغل کا گھیر', measurement_required: false, selected: true, value: 0, inch_value: 0, measurement_applicable: true } },
                ],
            },
            style_answer_ids: {
                records: [
                    { id: 301, data: { question_label: 'Collar Style', applicable: true, is_required: true, choice_id: { id: 1, display_name: 'Ban Collar' } } },
                    { id: 302, data: { question_label: 'Pocket Style', applicable: true, is_required: false, choice_id: false } },
                ],
            },
        },
    };
    instance.props.record.data.order_line_ids.records = [waistcoatLine];
    instance.state.lineId = 70;

    // 1. Garment guide detection & image
    assert.equal(instance.showWaistcoatGuide, true);
    assert.equal(instance.showReferenceGuide, true);
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/waistcoat_measurement_guide.png?v=19.0.2.0.5');

    const fakeEv = { target: { src: '/broken/url.png' } };
    instance.onGuideImageError(fakeEv);
    assert.equal(fakeEv.target.src, '/nx_tailoring_management/static/src/img/waistcoat_measurement_guide.png?v=19.0.2.0.5');
    assert.equal(instance.measurementGuideAlt.includes('Waistcoat'), true);
    assert.equal(instance.guideFigcaption.includes('Waistcoat'), true);

    // 2. Headings in English & Urdu
    instance.setLanguage('en');
    assert.equal(instance.stylePanelHeading, 'Waistcoat Style Configuration');
    assert.equal(instance.measurementPanelHeading, 'Waistcoat Measurements');
    assert.equal(instance.guidePanelHeading, 'Measurement Guide – Waistcoat');

    instance.setLanguage('ur');
    assert.equal(instance.stylePanelHeading, 'ویسٹ کوٹ کے اسٹائل کی ترتیب');
    assert.equal(instance.measurementPanelHeading, 'ویسٹ کوٹ کی پیمائشیں');
    assert.equal(instance.guidePanelHeading, 'رہنمائی تصویر – ویسٹ کوٹ');

    // 3. Separation of required and optional measurements
    assert.equal(instance.requiredMeasurements.length, 4);
    assert.equal(instance.optionalMeasurements.length, 1);
    assert.equal(instance.totalRequiredCount, 4);
    assert.equal(instance.completedRequiredCount, 2); // 28 and 17.5 filled
    assert.equal(instance.missingRequiredCount, 2);   // Chest and Waist missing

    // 4. Style icons
    assert.equal(instance.styleIcon(waistcoatLine.data.style_answer_ids.records[0]), 'fa-bookmark'); // collar
    assert.equal(instance.styleIcon(waistcoatLine.data.style_answer_ids.records[1]), 'fa-folder-o'); // pocket

    // 5. Template has all 3 panels in one row structure: Style (55%), Measurements (25%), Guide (20%)
    const template = fs.readFileSync(new URL('../../static/src/xml/style_editor.xml', import.meta.url), 'utf8');
    const styleIdx = template.indexOf('class="nx_style_panel"');
    const measIdx = template.indexOf('class="nx_measurement_panel"');
    const guideIdx = template.indexOf('class="nx_guide_panel"');

    assert.ok(styleIdx > 0, 'Style panel (Column 1) exists');
    assert.ok(measIdx > 0, 'Measurement panel (Column 2) exists');
    assert.ok(guideIdx > 0, 'Guide panel (Column 3) exists');
    assert.ok(styleIdx < measIdx, 'Column 1 (Style) comes before Column 2 (Measurements)');
    assert.ok(measIdx < guideIdx, 'Column 2 (Measurements) comes before Column 3 (Guide)');

    // Verification of single vertical column row markup
    assert.ok(template.includes('nx_measurement_input_row'), 'Single vertical column measurement input row exists');
    assert.ok(template.includes('nx_completion_badge'), 'Completion badge exists');
    assert.ok(template.includes('nx_required_section'), 'Required measurements section exists');
    assert.ok(template.includes('nx_optional_section'), 'Optional measurements section exists');
});

test('Ladies garment guides (Ladies Trouser, Plain Ladies Shirt, Ghagra) load dedicated static guide images', () => {
    const instance = editor();

    // 1. Ladies Trouser
    const trouserLine = {
        id: 81,
        data: {
            garment_type_id: [8, 'Ladies Trouser'],
            order_gender: 'ladies',
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [trouserLine];
    instance.state.lineId = 81;
    assert.equal(instance.showLadiesTrouserGuide, true);
    assert.equal(instance.showPantGuide, false);
    assert.equal(instance.showReferenceGuide, true);
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/ladies_trouser_guide.png?v=19.0.2.0.5');
    const fakeEv1 = { target: { src: '/broken/url.png' } };
    instance.onGuideImageError(fakeEv1);
    assert.equal(fakeEv1.target.src, '/nx_tailoring_management/static/src/img/ladies_trouser_guide.png?v=19.0.2.0.5');

    // 2. Plain Ladies Shirt
    const shirtLine = {
        id: 82,
        data: {
            garment_type_id: [9, 'Plain Ladies Shirt'],
            order_gender: 'ladies',
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [shirtLine];
    instance.state.lineId = 82;
    assert.equal(instance.showLadiesPlainShirtGuide, true);
    assert.equal(instance.showShirtGuide, false);
    assert.equal(instance.showReferenceGuide, true);
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/ladies_plain_shirt_measurement_guide.png?v=19.0.2.0.5');
    const fakeEv2 = { target: { src: '/broken/url.png' } };
    instance.onGuideImageError(fakeEv2);
    assert.equal(fakeEv2.target.src, '/nx_tailoring_management/static/src/img/ladies_plain_shirt_measurement_guide.png?v=19.0.2.0.5');

    // 3. Ghagra
    const ghagraLine = {
        id: 83,
        data: {
            garment_type_id: [10, 'Ghagra'],
            order_gender: 'ladies',
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [ghagraLine];
    instance.state.lineId = 83;
    assert.equal(instance.showGhagraGuide, true);
    assert.equal(instance.showReferenceGuide, true);
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/ladies_ghagra_guide.png?v=19.0.2.0.5');
    const fakeEv3 = { target: { src: '/broken/url.png' } };
    instance.onGuideImageError(fakeEv3);
    assert.equal(fakeEv3.target.src, '/nx_tailoring_management/static/src/img/ladies_ghagra_guide.png?v=19.0.2.0.5');
});

test('Complete 9-garment guide image mapping, dynamic switching, and unknown garment handling', () => {
    const instance = editor();

    const expectedMapping = [
        { name: 'Shalwar Kameez (Gents)', gender: 'gents', image: 'shalwar_kameez_measurement_guide.png' },
        { name: 'Shalwar Kameez (Ladies)', gender: 'ladies', image: 'ladies_shalwar_kameez_measurement_guide.png' },
        { name: 'Coat', gender: 'gents', image: 'coat_measurement_guide.png' },
        { name: 'Waistcoat', gender: 'gents', image: 'waistcoat_measurement_guide.png' },
        { name: 'Pant', gender: 'gents', image: 'pant_measurement_guide.png' },
        { name: 'Shirt', gender: 'gents', image: 'shirt_measurement_guide.png' },
        { name: 'Ladies Trouser', gender: 'ladies', image: 'ladies_trouser_guide.png' },
        { name: 'Plain Ladies Shirt', gender: 'ladies', image: 'ladies_plain_shirt_measurement_guide.png' },
        { name: 'Ghagra', gender: 'ladies', image: 'ladies_ghagra_guide.png' },
    ];

    // Build multi-line order with all 9 garments
    const lines = expectedMapping.map((item, index) => ({
        id: 100 + index,
        data: {
            garment_type_id: [100 + index, item.name],
            order_gender: item.gender,
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    }));

    instance.props.record.data.order_line_ids.records = lines;

    // Test dynamic switching across all 9 garments
    for (let i = 0; i < expectedMapping.length; i++) {
        const item = expectedMapping[i];
        instance.state.lineId = 100 + i;

        // Image URL matches exact required filename
        assert.equal(
            instance.measurementGuideImage,
            `/nx_tailoring_management/static/src/img/${item.image}?v=19.0.2.0.5`,
            `Garment ${item.name} must map to ${item.image}`
        );

        // Reference guide is active
        assert.equal(instance.showReferenceGuide, true);

        // Figcaption & Alt are non-empty and specific
        assert.ok(instance.guideFigcaption.length > 5);
        assert.ok(instance.measurementGuideAlt.length > 5);
    }

    // Unknown/unsupported custom garment types must NOT show Shalwar Kameez or any diagram
    const unknownGarments = ['Safari Suit', 'Apron', 'Leather Jacket', 'Custom Robe'];
    for (const unknown of unknownGarments) {
        const unkLine = {
            id: 999,
            data: {
                garment_type_id: [999, unknown],
                measurement_line_ids: { records: [] },
                style_answer_ids: { records: [] },
            },
        };
        instance.props.record.data.order_line_ids.records = [unkLine];
        instance.state.lineId = 999;
        assert.equal(instance.measurementGuideImage, null, `Unknown garment "${unknown}" must not show a diagram`);
        assert.equal(instance.showReferenceGuide, false);
    }

    // If garment has an explicit garment_guide_image field (related from backend model)
    const backendFieldLine = {
        id: 888,
        data: {
            garment_type_id: [888, 'Custom Named Trouser'],
            garment_guide_image: 'ladies_trouser_guide.png',
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [backendFieldLine];
    instance.state.lineId = 888;
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/ladies_trouser_guide.png?v=19.0.2.0.5');

    // Branding and header images are never used as diagrams
    assert.notEqual(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/jinah_fabrics_logo.png');
    assert.notEqual(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/order_header_measuring_tape.png');
});

test('Configurable Measurement Guide Images: Priority 1 (Configured), Priority 2 (Default Static), Priority 3 (Placeholder)', () => {
    const instance = editor();

    // 1. Line with no configured image -> Priority 2: loads default static Waistcoat image
    const waistcoatLine = {
        id: 701,
        data: {
            garment_type_id: [4, 'Waistcoat'],
            has_configured_guide_image: false,
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [waistcoatLine];
    instance.state.lineId = 701;

    assert.equal(instance.hasConfiguredGuideImage, false);
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/waistcoat_measurement_guide.png?v=19.0.2.0.5');

    // 2. Administrator uploads new Waistcoat image -> Priority 1: loads from /web/image with field=measurement_guide_image
    waistcoatLine.data.has_configured_guide_image = true;
    waistcoatLine.data.garment_write_date = '2026-11-07 18:30:00';
    assert.equal(instance.hasConfiguredGuideImage, true);
    assert.equal(
        instance.measurementGuideImage,
        '/web/image?model=tailoring.garment.type&id=4&field=measurement_guide_image&unique=2026-11-07%2018%3A30%3A00'
    );

    // 3. Administrator replaces Waistcoat image (write_date updates) -> URL reflects updated unique param
    waistcoatLine.data.garment_write_date = '2026-11-07 19:45:00';
    assert.equal(
        instance.measurementGuideImage,
        '/web/image?model=tailoring.garment.type&id=4&field=measurement_guide_image&unique=2026-11-07%2019%3A45%3A00'
    );

    // 4. Administrator removes configured image -> automatically returns to Priority 2 default static image
    waistcoatLine.data.has_configured_guide_image = false;
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/waistcoat_measurement_guide.png?v=19.0.2.0.5_2026-11-07%2019%3A45%3A00');

    // 5. Existing legacy diagram in measurement_diagram does NOT override or act as configured image
    waistcoatLine.data.garment_has_custom_diagram = true; // Old legacy field
    waistcoatLine.data.has_configured_guide_image = false; // New field is empty
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/waistcoat_measurement_guide.png?v=19.0.2.0.5_2026-11-07%2019%3A45%3A00');
    assert.equal(instance.measurementGuideImage.includes('/web/image'), false);

    // 6. Multi-garment order switching: Line 1 (Coat with configured image), Line 2 (Pant without configured image)
    const coatConfiguredLine = {
        id: 702,
        data: {
            garment_type_id: [3, 'Coat'],
            has_configured_guide_image: true,
            garment_write_date: '2026-11-07 17:00:00',
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    const pantDefaultLine = {
        id: 703,
        data: {
            garment_type_id: [5, 'Pant'],
            has_configured_guide_image: false,
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [coatConfiguredLine, pantDefaultLine];

    // Select Coat
    instance.state.lineId = 702;
    assert.equal(
        instance.measurementGuideImage,
        '/web/image?model=tailoring.garment.type&id=3&field=measurement_guide_image&unique=2026-11-07%2017%3A00%3A00'
    );

    // Switch to Pant -> updates immediately without refresh to static pant image
    instance.state.lineId = 703;
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/pant_measurement_guide.png?v=19.0.2.0.5');

    // Switch back to Coat -> updates immediately to configured image
    instance.state.lineId = 702;
    assert.equal(
        instance.measurementGuideImage,
        '/web/image?model=tailoring.garment.type&id=3&field=measurement_guide_image&unique=2026-11-07%2017%3A00%3A00'
    );

    // 7. Unknown garment with neither configured image nor default static image -> Priority 3: null (placeholder)
    const apronLine = {
        id: 704,
        data: {
            garment_type_id: [99, 'Custom Work Apron'],
            has_configured_guide_image: false,
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [apronLine];
    instance.state.lineId = 704;
    assert.equal(instance.measurementGuideImage, null);
    assert.equal(instance.showReferenceGuide, false);

    // 8. If an administrator configures an image for that unknown garment -> Priority 1 displays it
    apronLine.data.has_configured_guide_image = true;
    assert.equal(
        instance.measurementGuideImage,
        '/web/image?model=tailoring.garment.type&id=99&field=measurement_guide_image'
    );
    assert.equal(instance.showReferenceGuide, true);

    // 9. Error fallback in onGuideImageError: if configured image URL fails, fallback to static image
    instance.props.record.data.order_line_ids.records = [coatConfiguredLine];
    instance.state.lineId = 702;
    const fakeEv = { target: { src: instance.measurementGuideImage } };
    instance.onGuideImageError(fakeEv);
    assert.equal(fakeEv.target.src, '/nx_tailoring_management/static/src/img/coat_measurement_guide.png?v=19.0.2.0.5_2026-11-07%2017%3A00%3A00');
});

test('Garment Types Configuration Integration: Case A, Case B, Case C and dynamic configuration edits', () => {
    const instance = editor();

    // 1. Waistcoat with Custom Guide disabled (Case B)
    // Waistcoat has default guide 'waistcoat_measurement_guide.png', custom guide disabled.
    // Must display /nx_tailoring_management/static/src/img/waistcoat_measurement_guide.png
    // Old legacy diagram in measurement_diagram MUST NOT be loaded.
    const waistcoatLine = {
        id: 801,
        data: {
            garment_type_id: [4, 'Waistcoat'],
            has_configured_guide_image: false,
            garment_has_custom_diagram: false,
            garment_guide_image: 'waistcoat_measurement_guide.png',
            measurement_diagram: 'legacy_sketch_binary',
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [waistcoatLine];
    instance.state.lineId = 801;

    assert.equal(instance.hasConfiguredGuideImage, false);
    assert.equal(instance.guideFilename, 'waistcoat_measurement_guide.png');
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/waistcoat_measurement_guide.png?v=19.0.2.0.5');

    // 2. Scenario 1: Change Default Guide filename in configuration (e.g. to custom_waistcoat_v2.png)
    // Tailoring Order immediately loads the newly configured filename from static/src/img/
    instance.state.currentGarmentConfig = {
        id: 4,
        name: 'Waistcoat',
        has_configured_guide_image: false,
        guide_image_filename: 'custom_waistcoat_v2.png',
    };
    assert.equal(instance.guideFilename, 'custom_waistcoat_v2.png');
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/custom_waistcoat_v2.png?v=19.0.2.0.5');

    // 3. Scenario 2: Enable Custom Guide and upload another image (Case A)
    // Upload image into measurement_guide_image and set has_configured_guide_image = true
    instance.state.currentGarmentConfig = {
        id: 4,
        name: 'Waistcoat',
        has_configured_guide_image: true,
        measurement_guide_image: 'new_uploaded_waistcoat_image_binary',
        write_date: '2026-11-08 01:00:00',
        guide_image_filename: 'waistcoat_measurement_guide.png',
    };
    assert.equal(instance.hasConfiguredGuideImage, true);
    assert.equal(
        instance.measurementGuideImage,
        '/web/image?model=tailoring.garment.type&id=4&field=measurement_guide_image&unique=2026-11-08%2001%3A00%3A00'
    );

    // 4. Scenario 3: Disable Custom Guide
    // Reverts immediately to Default Guide static image
    instance.state.currentGarmentConfig = {
        id: 4,
        name: 'Waistcoat',
        has_configured_guide_image: false,
        measurement_guide_image: 'new_uploaded_waistcoat_image_binary',
        guide_image_filename: 'waistcoat_measurement_guide.png',
    };
    assert.equal(instance.hasConfiguredGuideImage, false);
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/waistcoat_measurement_guide.png?v=19.0.2.0.5');

    // 5. Scenario 4: Change garment in order lines and verify correct configuration record is retrieved
    const coatLine = {
        id: 802,
        data: {
            garment_type_id: [3, 'Coat'],
            has_configured_guide_image: false,
            garment_guide_image: 'coat_measurement_guide.png',
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [waistcoatLine, coatLine];
    instance.state.currentGarmentConfig = null; // simulate line switch
    instance.state.lineId = 802;
    assert.equal(instance.garmentTypeId, 3);
    assert.equal(instance.guideFilename, 'coat_measurement_guide.png');
    assert.equal(instance.measurementGuideImage, '/nx_tailoring_management/static/src/img/coat_measurement_guide.png?v=19.0.2.0.5');

    // 6. Case C: Missing default image (placeholder)
    const customLine = {
        id: 803,
        data: {
            garment_type_id: [88, 'Special Historical Robe'],
            has_configured_guide_image: false,
            garment_guide_image: false,
            measurement_line_ids: { records: [] },
            style_answer_ids: { records: [] },
        },
    };
    instance.props.record.data.order_line_ids.records = [customLine];
    instance.state.currentGarmentConfig = null;
    instance.state.lineId = 803;
    assert.equal(instance.measurementGuideImage, null);
    assert.equal(instance.showReferenceGuide, false);
});

test('Ghagra style options, reference images, icons, and image preview modal', () => {
    const instance = editor();

    // 1. Verify Ghagra style icons mapping
    const silhouetteAns = { data: { question_label: 'Ghagra Silhouette' } };
    const necklineAns = { data: { question_label: 'Choli Neckline' } };
    const sleeveAns = { data: { question_label: 'Sleeve Design' } };
    const backAns = { data: { question_label: 'Back Design' } };
    const embroideryAns = { data: { question_label: 'Embroidery & Decoration' } };
    const dupattaAns = { data: { question_label: 'Dupatta Style' } };

    assert.equal(instance.styleIcon(silhouetteAns), 'fa-female');
    assert.equal(instance.styleIcon(necklineAns), 'fa-bookmark');
    assert.equal(instance.styleIcon(sleeveAns), 'fa-hand-o-right');
    assert.equal(instance.styleIcon(backAns), 'fa-square-o');
    assert.equal(instance.styleIcon(embroideryAns), 'fa-magic');
    assert.equal(instance.styleIcon(dupattaAns), 'fa-leaf');

    // 2. Choice with reference image and description
    const answerWithImg = {
        data: {
            choice_id: { id: 101, display_name: 'Circular / Full Flare Ghagra' },
            choice_label: 'Circular / Full Flare Ghagra',
            bilingual_style: {
                choices: [
                    {
                        id: 101,
                        name: 'Circular / Full Flare Ghagra',
                        name_urdu: 'فل گھیر / سرکلر گھاگھرا',
                        active: true,
                        has_image: true,
                        image_url: '/web/image?model=tailoring.style.choice&id=101&field=reference_image',
                        description: 'Classic full volume 360-degree flare circular skirt.',
                    },
                    {
                        id: 102,
                        name: 'A-Line Ghagra',
                        name_urdu: 'اے لائن گھاگھرا',
                        active: true,
                        has_image: false,
                        image_url: false,
                        description: false,
                    },
                ],
                selected_image_url: '/web/image?model=tailoring.style.choice&id=101&field=reference_image',
                selected_description: 'Classic full volume 360-degree flare circular skirt.',
            },
        },
    };

    assert.equal(
        instance.choiceImageUrl(answerWithImg),
        '/web/image?model=tailoring.style.choice&id=101&field=reference_image'
    );
    assert.equal(
        instance.choiceDescription(answerWithImg),
        'Classic full volume 360-degree flare circular skirt.'
    );

    // 3. Choice without reference image returns null
    const answerNoImg = {
        data: {
            choice_id: { id: 102, display_name: 'A-Line Ghagra' },
            choice_label: 'A-Line Ghagra',
            bilingual_style: {
                choices: [
                    {
                        id: 102,
                        name: 'A-Line Ghagra',
                        name_urdu: 'اے لائن گھاگھرا',
                        active: true,
                        has_image: false,
                        image_url: false,
                    },
                ],
            },
        },
    };
    assert.equal(instance.choiceImageUrl(answerNoImg), null);
    assert.equal(instance.choiceDescription(answerNoImg), null);

    // 4. Preview modal lightbox open and close
    assert.equal(instance.state.previewModal.isOpen, false);
    instance.previewImage(
        '/web/image?model=tailoring.style.choice&id=101&field=reference_image',
        'Ghagra Silhouette: Circular / Full Flare Ghagra'
    );
    assert.equal(instance.state.previewModal.isOpen, true);
    assert.equal(
        instance.state.previewModal.url,
        '/web/image?model=tailoring.style.choice&id=101&field=reference_image'
    );
    assert.equal(
        instance.state.previewModal.title,
        'Ghagra Silhouette: Circular / Full Flare Ghagra'
    );

    instance.closeImagePreview();
    assert.equal(instance.state.previewModal.isOpen, false);
    assert.equal(instance.state.previewModal.url, null);
});





