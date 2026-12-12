/** @odoo-module **/

import { Component, onWillUnmount, useEffect, useState, toRaw } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";
import { Field } from "@web/views/fields/field";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { _t } from "@web/core/l10n/translation";
import { canonicalMeasurement, fractionParts, formatMeasurement, parseGentsInches } from "./gents_inch_parser";
import { alignedMeasurementParts, halfMeasurementParts } from "./measurement_display";
import { DEFAULT_STYLE_LANGUAGE, styleLabel, styleMessage, setSharedStyleLanguage } from "./style_language";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";

// Form-scoped readiness only: never retain measurement values or ORM results.
// Notebook pages may unmount; the owning form record survives tab changes.
const measurementInitializations = new WeakMap();
export function ensureMeasurementInitialization(record, lineKey, signature, initialize, getRows = () => "") {
    let lines = measurementInitializations.get(record);
    if (!lines) {
        lines = new Map();
        measurementInitializations.set(record, lines);
    }
    const previous = lines.get(lineKey);
    if (previous?.signature === signature && (previous.pending || previous.rows === getRows())) return previous;
    const entry = { signature, pending: true };
    lines.set(lineKey, entry);
    entry.promise = Promise.resolve().then(initialize).then(() => {
        entry.rows = getRows();
    }).catch((error) => {
        if (lines.get(lineKey) === entry) lines.delete(lineKey);
        throw error;
    }).finally(() => { entry.pending = false; });
    return entry;
}

class MeasurementValue extends Component {
    static template = "nx_tailoring_management.MeasurementValue";
    static props = { text: { type: [String, Boolean], optional: true }, halfOnly: {type: Boolean, optional: true}, alignWhole: {type: Boolean, optional: true} };
    get alignedParts() { return this.props.alignWhole ? alignedMeasurementParts(this.props.text) : null; }
    get fraction() {
        const fraction=fractionParts(this.props.text);
        return !this.props.halfOnly && fraction?.denominator !== '2' ? fraction : null;
    }
    get parts() {return halfMeasurementParts(this.props.text);}
}

export class GentsInchField extends Component {
    static template = "nx_tailoring_management.GentsInchField";
    static components = { MeasurementValue };
    static props = { ...standardFieldProps, onDraft: { type: Function, optional: true }, freeText: { type: Boolean, optional: true } };
    setup() {
        this.notification = useService("notification");
        this.state = useState({ focused: false, text: this.formattedValue, error: '', dirty: false, pending: 0 });
        this.revision = 0;
        this.pendingCommit = null;
        this.alive = true;
        // Only idle fields follow server/onchange values. An active draft owns
        // its text until its own update completes, including after blur.
        useEffect(() => {
            if (!this.state.focused && !this.state.dirty && !this.state.pending) {
                this.state.text = this.formattedValue;
            }
        }, () => [this.formattedValue, this.state.focused, this.state.dirty, this.state.pending]);
        useBus(this.props.record.model.bus, "NEED_LOCAL_CHANGES", (event) => {
            event.detail.proms.push(this.commit());
        });
        useBus(this.props.record.model.bus, "WILL_SAVE_URGENTLY", () => this.commit());
        onWillUnmount(() => {
            this.alive = false;
            this.props.onDraft?.(null);
        });
    }
    get formattedValue() { return this.props.record.data[this.props.name] || ''; }
    get showFormattedValue() {
        return !this.state.focused && !this.state.dirty && !this.state.pending && !this.state.error
            && Boolean(this.state.text);
    }
    get editingStyle() {
        const whole = this.state.text.match(/^\d+/)?.[0];
        if (!whole || whole === this.state.text) return undefined;
        // The native editor includes the suffix in its text run. Start the
        // run half a whole-number width before the input's midpoint.
        return `text-align: left !important; text-indent: max(0px, calc(50% - ${whole.length / 2}ch));`;
    }
    onFocus() { this.state.focused = true; }
    onBlur() { this.state.focused = false; return this.commit(); }
    onInput(event) {
        // No parsing, formatting, RPC or DOM replacement while editing.
        this.state.text = event.target.value;
        this.state.dirty = true;
        this.state.error = '';
        this.revision++;
        this.props.record.resetFieldValidity(this.props.name);
        this.props.record.model.bus.trigger("FIELD_IS_DIRTY", true);
        this.props.onDraft?.(this.state.text);
    }
    async commit() {
        if (!this.state.dirty) return this.pendingCommit?.promise;
        const revision = this.revision;
        let canonical;
        try {
            canonical = this.props.freeText ? this.state.text : canonicalMeasurement(this.state.text);
        } catch (error) {
            this.props.record.setInvalidField(this.props.name);
            if (this.state.error !== error.message) {
                this.notification.add(error.message, { type: "danger" });
            }
            this.state.error = error.message;
            return false;
        }
        if (this.pendingCommit?.revision === revision) return this.pendingCommit.promise;
        const previous = this.pendingCommit?.promise;
        this.state.pending++;
        const promise = (async () => {
            // Serialize commits from rapid focus changes and save requests.
            if (previous) await previous;
            if (canonical !== this.formattedValue) {
                await this.props.record.update({ [this.props.name]: canonical });
            }
            if (this.alive && revision === this.revision) {
                this.state.dirty = false;
                this.state.error = '';
                if (!this.state.focused) this.state.text = canonical;
                this.props.onDraft?.(null);
                this.props.record.model.bus.trigger("FIELD_IS_DIRTY", false);
            }
        })();
        this.pendingCommit = { revision, promise };
        try { await promise; }
        finally {
            this.state.pending--;
            if (this.pendingCommit?.promise === promise) this.pendingCommit = null;
        }
    }
}

export const STATIC_GUIDE_BASE_URL = '/nx_tailoring_management/static/src/img/';
export const STATIC_GUIDE_ASSET_VERSION = '19.0.2.0.5';

export const VALID_GUIDE_FILENAMES = new Set([
    'shalwar_kameez_measurement_guide.png',
    'ladies_shalwar_kameez_measurement_guide.png',
    'coat_measurement_guide.png',
    'waistcoat_measurement_guide.png',
    'pant_measurement_guide.png',
    'shirt_measurement_guide.png',
    'ladies_trouser_guide.png',
    'ladies_plain_shirt_measurement_guide.png',
    'ladies_ghagra_guide.png',
]);

export const GARMENT_ID_MAP = {
    1: 'shalwar_kameez_measurement_guide.png',
    2: 'ladies_shalwar_kameez_measurement_guide.png',
    3: 'coat_measurement_guide.png',
    4: 'waistcoat_measurement_guide.png',
    5: 'pant_measurement_guide.png',
    6: 'shirt_measurement_guide.png',
    7: 'ladies_trouser_guide.png',
    8: 'ladies_plain_shirt_measurement_guide.png',
    9: 'ladies_ghagra_guide.png',
};

export const GARMENT_GUIDE_MAP = {
    'garment_shalwar_kameez_gents': 'shalwar_kameez_measurement_guide.png',
    'garment_shalwar_kameez_ladies': 'ladies_shalwar_kameez_measurement_guide.png',
    'garment_coat': 'coat_measurement_guide.png',
    'garment_waistcoat': 'waistcoat_measurement_guide.png',
    'garment_pant': 'pant_measurement_guide.png',
    'garment_shirt': 'shirt_measurement_guide.png',
    'garment_ladies_trouser': 'ladies_trouser_guide.png',
    'garment_plain_ladies_shirt': 'ladies_plain_shirt_measurement_guide.png',
    'garment_ghagra': 'ladies_ghagra_guide.png',
};

export function getGarmentGuideFilename(name = '', gender = '', guideField = null, garmentId = null) {
    if (guideField && typeof guideField === 'string' && guideField.trim()) {
        return guideField.trim();
    }
    const clean = String(name || '').toLowerCase().trim();
    const g = String(gender || '').toLowerCase().trim();

    if (clean && GARMENT_GUIDE_MAP[clean]) {
        return GARMENT_GUIDE_MAP[clean];
    }

    // 1. Ghagra
    if (clean.includes('ghagra') || clean.includes('gaggra') || clean.includes('gaagra') || clean.includes('lehenga') || clean.includes('گھاگھرا')) {
        return 'ladies_ghagra_guide.png';
    }

    // 2. Plain Ladies Shirt
    if (clean.includes('plain ladies shirt') || clean.includes('plan ladies shirt') || clean.includes('plain shirt') || ((g === 'ladies' || clean.includes('ladies') || clean.includes('لیڈیز')) && (clean.includes('shirt') || clean.includes('شرٹ')) && !clean.includes('kameez') && !clean.includes('shalwar') && !clean.includes('قمیض') && !clean.includes('شلوار'))) {
        return 'ladies_plain_shirt_measurement_guide.png';
    }

    // 3. Ladies Trouser
    if (clean.includes('ladies trouser') || clean.includes('ladies trousers') || clean.includes('ladies pant') || clean.includes('ladies pants') || ((g === 'ladies' || clean.includes('ladies') || clean.includes('لیڈیز')) && (clean.includes('trouser') || clean.includes('pant') || clean.includes('ٹراؤزر')))) {
        return 'ladies_trouser_guide.png';
    }

    // 4. Waistcoat (before Coat)
    if ((clean.includes('waistcoat') || clean.includes('wiscoat') || clean.includes('waist coat') || clean.includes('ویسٹ کوٹ')) && !clean.includes('pant') && !clean.includes('trouser')) {
        return 'waistcoat_measurement_guide.png';
    }

    // 5. Coat / Blazer (exclude waistcoat)
    if ((clean.includes('coat') || clean.includes('blazer') || clean.includes('sherwani') || clean.includes('کوٹ')) && !clean.includes('waistcoat') && !clean.includes('wiscoat') && !clean.includes('pant') && !clean.includes('trouser')) {
        return 'coat_measurement_guide.png';
    }

    // 6. Pant / Gents Trouser
    if ((clean.includes('pant') || clean.includes('trouser') || clean.includes('پتلون')) && !clean.includes('waistcoat') && !clean.includes('wiscoat')) {
        return 'pant_measurement_guide.png';
    }

    // 7. Shirt (exclude plain ladies shirt and kameez)
    if ((clean.includes('shirt') || clean.includes('شرٹ')) && !clean.includes('kameez') && !clean.includes('shalwar') && !clean.includes('قمیض') && !clean.includes('شلوار')) {
        return 'shirt_measurement_guide.png';
    }

    // 8. Shalwar Kameez (Ladies)
    if (g === 'ladies' || clean.includes('ladies') || clean.includes('لیڈیز')) {
        if (clean.includes('shalwar') || clean.includes('kameez') || clean.includes('qameez') || clean.includes('kurta') || clean.includes('شلوار') || clean.includes('قمیض')) {
            return 'ladies_shalwar_kameez_measurement_guide.png';
        }
    }

    // 9. Shalwar Kameez (Gents)
    if (clean.includes('shalwar') || clean.includes('kameez') || clean.includes('qameez') || clean.includes('kurta') || clean.includes('شلوار') || clean.includes('قمیض')) {
        return 'shalwar_kameez_measurement_guide.png';
    }

    // 10. Fallback by garment ID
    if (garmentId && GARMENT_ID_MAP[garmentId]) {
        return GARMENT_ID_MAP[garmentId];
    }

    return null;
}

export class TailoringStyleEditor extends Component {
    static template = "nx_tailoring_management.StyleEditor";
    static components = { Field, GentsInchField, MeasurementValue };
    static props = { ...standardFieldProps };

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.dialog = useService("dialog");
        this._garmentConfigCache = {};
        const initialLang = this.props.record?.data?.measurement_lang || this.line?.data?.measurement_lang || DEFAULT_STYLE_LANGUAGE;
        this.state = useState({
            measurementDrafts: {},
            lineId: null,
            loading: false,
            history: null,
            historyMessage: "",
            measurementLang: initialLang,
            measurementErrorMessage: "",
            showRequiredErrors: false,
            currentGarmentConfig: null,
            classicGuideError: null,
            previewModal: { isOpen: false, url: null, title: '' },
        });
        useEffect(() => {
            const line = this.line;
            this.state.history = null;
            this.state.historyMessage = "";
            const garmentTypeId = this.garmentTypeId;
            if (garmentTypeId) {
                this.loadGarmentConfig(garmentTypeId);
            }
            if (!line || this.props.readonly) return;
            this.initializeOnce(line).catch((error) => {
                this.notification.add(error.message || _t("Unable to load garment configuration."), { type: "danger" });
            });
        }, () => [this.line?.id, this.line?.data.garment_type_id?.id, this.garmentTypeId, this.props.record.data.gender,
            this.line?.data.measurement_profile_id?.id, this.line?.data.garment_write_date,
            this.line?.data.garment_guide_image, this.line?.data.has_configured_guide_image, this.initializationSignature, this.initializationRows()]);
    }

    get selectedGarmentConfig() {
        const config = this.state.currentGarmentConfig;
        return config?.id === this.garmentTypeId ? config : null;
    }

    async loadGarmentConfig(garmentTypeId) {
        if (!garmentTypeId || garmentTypeId !== this.garmentTypeId) return null;
        const data = this.line.data;
        // These related fields are already fetched by both measurement subviews.
        // Reuse current onchange data, not a second read of binary image payloads.
        const fields = ['garment_guide_image', 'has_configured_guide_image',
                        'garment_write_date', 'measurement_guide_image', 'measurement_diagram'];
        if (fields.every(field => Object.hasOwn(data, field))) {
            const config = {
                id: garmentTypeId, guide_image_filename: data.garment_guide_image,
                has_configured_guide_image: data.has_configured_guide_image,
                write_date: data.garment_write_date,
                measurement_guide_image: Boolean(data.measurement_guide_image),
                measurement_diagram: Boolean(data.measurement_diagram),
            };
            const current = this.state.currentGarmentConfig;
            if (!current || Object.keys(config).some(key => current[key] !== config[key])) {
                this.state.currentGarmentConfig = config;
            }
            return config;
        }
        if (!this.orm) return null;
        // Fallback for other subviews: coalesce overlapping reads only. Do not
        // retain unversioned results that could hide later configuration edits.
        const stamp = data.garment_write_date || '';
        const key = `${garmentTypeId}:${stamp}`;
        if (!this._garmentConfigCache[key]) {
            this._garmentConfigCache[key] = (async () => {
                try {
                    const records = await this.orm.read('tailoring.garment.type', [garmentTypeId], [
                        'id', 'guide_image_filename', 'has_configured_guide_image', 'write_date',
                        'measurement_guide_image', 'measurement_diagram',
                    ], { context: { bin_size: true } });
                    const config = records[0] || null;
                    if (this.garmentTypeId === garmentTypeId
                            && (this.line?.data.garment_write_date || '') === stamp) {
                        this.state.currentGarmentConfig = config;
                    }
                    return config;
                } catch {
                    return null;
                } finally {
                    delete this._garmentConfigCache[key];
                }
            })();
        }
        return this._garmentConfigCache[key];
    }

    setLanguage(lang) {
        setSharedStyleLanguage(this.state, lang);
        if (this.props.record && typeof this.props.record.update === "function") {
            this.props.record.update({ measurement_lang: lang });
        }
        if (this.line && typeof this.line.update === "function") {
            this.line.update({ measurement_lang: lang });
        }
    }

    styleText(key) {
        return styleMessage(key, this.state.measurementLang);
    }

    styleQuestion(answer) {
        return styleLabel(answer.data.question_label, answer.data.bilingual_style?.question_urdu, this.state.measurementLang);
    }

    styleChoiceName(choice) {
        return styleLabel(choice.name, choice.name_urdu, this.state.measurementLang);
    }

    styleSavedChoice(answer) {
        return styleLabel(answer.data.choice_label, answer.data.bilingual_style?.saved_choice_urdu, this.state.measurementLang)
            || this.styleText('unanswered');
    }

    styleChoices(answer) {
        const choices = answer.data.bilingual_style?.choices || [];
        const current = answer.data.choice_id;
        // Keep an archived or legacy saved ID visible while display data loads.
        if (current?.id && !choices.some(choice => choice.id === current.id)) {
            return [...choices, { id: current.id, name: answer.data.choice_label || current.display_name, active: false }];
        }
        return choices;
    }

    async changeStyleChoice(answer, event) {
        if (this.props.readonly || this.state.loading || !answer.data.applicable) return;
        const id = Number(event.target.value) || false;
        const choice = this.styleChoices(answer).find(item => item.id === id);
        if (id && (!choice || !choice.active)) return;
        // English display_name is metadata; only the same stable record ID is saved.
        await answer.update({ choice_id: choice ? { id: choice.id, display_name: choice.name } : false });
    }

    choiceImageUrl(answer) {
        const choiceId = answer.data.choice_id?.id;
        if (choiceId) {
            const choices = (this && typeof this.styleChoices === "function")
                ? this.styleChoices(answer)
                : (answer.data.bilingual_style?.choices || []);
            const choice = choices.find(c => c.id === choiceId);
            if (choice?.image_url) {
                return choice.image_url;
            }
        }
        return answer.data.bilingual_style?.selected_image_url || answer.data.bilingual_style?.option_image_url || null;
    }

    choiceDescription(answer) {
        const choiceId = answer.data.choice_id?.id;
        if (choiceId) {
            const choices = (this && typeof this.styleChoices === "function")
                ? this.styleChoices(answer)
                : (answer.data.bilingual_style?.choices || []);
            const choice = choices.find(c => c.id === choiceId);
            if (choice?.description) {
                return choice.description;
            }
        }
        return answer.data.bilingual_style?.selected_description || null;
    }

    previewChoiceImage(answer) {
        const url = this.choiceImageUrl(answer);
        if (!url) return;
        const title = `${this.styleQuestion(answer)}: ${this.styleSavedChoice(answer)}`;
        this.previewImage(url, title);
    }

    previewImage(url, title = 'Style Reference') {
        if (!url) return;
        this.state.previewModal = {
            isOpen: true,
            url,
            title,
        };
    }

    closeImagePreview() {
        this.state.previewModal = {
            isOpen: false,
            url: null,
            title: '',
        };
    }

    get lines() {
        return this.props.record.data[this.props.name].records;
    }

    get line() {
        return this.lines.find((line) => line.id === this.state.lineId) || this.lines[0];
    }

    get gentsToggleAvailable() { return this.classicAvailable || Boolean(this.line?.data.gents_toggle_available); }
    get isPantClassic() { return this.classicSchema.kind === 'pant'; }
    get isShirtClassic() { return this.classicSchema.kind === 'shirt'; }
    get isCoatClassic() { return this.classicSchema.kind === 'coat'; }
    get isWaistcoatClassic() { return this.classicSchema.kind === 'waistcoat'; }
    get classicAvailable() { return Boolean(this.line?.data.classic_available); }
    get interfaceMode() {
        return this.classicAvailable ? (this.line?.data.interface_mode || (this.line?.resId ? 'modern' : 'classic')) : 'modern';
    }
    get isClassic() { return this.classicAvailable && this.interfaceMode === 'classic'; }
    get classicSchema() { return this.line?.data.classic_schema || { rows: [], flags: [], table: [], groups: [], dropdowns: [] }; }
    classicDigits(text) {
        return String(text ?? '').replace(/[٠-٩۰-۹]/g, (digit) => {
            const code = digit.charCodeAt(0);
            return String(code - (code >= 0x06F0 ? 0x06F0 : 0x0660));
        });
    }
    classicLabel(item) {
        // Keep the reference's existing English numeric checkbox captions.
        const numericCaption = ['classic_five_btn', 'classic_two_jeb'].includes(item.field);
        const label = this.state.measurementLang === 'ur' && !numericCaption ? (item.ur || item.en) : item.en;
        return this.classicDigits(label);
    }
    get classicValueColumns() {
        return Math.max(1, ...this.classicRows.map(row => row.boxes));
    }

    get classicRows() {
        // Modern's display list deduplicates definition/group identities. Classic
        // must resolve the configured template entry before any such deduplication:
        // retained legacy records can share that identity with the active entry.
        const records = this.line?.data.measurement_line_ids?.records;
        const measurements = records ? records.filter(m => m.data.measurement_applicable) : this.measurements;
        return this.classicSchema.rows.map((row) => {
            const configured = Object.hasOwn(row, 'measurement_key');
            const measurement = configured
                ? measurements.find(m => m.data.measurement_key === row.measurement_key
                    && (!row.template_line_id || (m.data.template_line_id?.id || m.data.template_line_id?.[0]) === row.template_line_id))
                : measurements.find(m => (this.isPantClassic || this.isShirtClassic)
                    ? m.data.measurement_key === row.key : m.data.classic_row === row.key);
            return {...row, measurement,
                en: this.isShirtClassic ? measurement?.data.classic_english_label || measurement?.data.measurement_label || row.en : row.en,
                ur: this.isShirtClassic ? measurement?.data.classic_urdu_label || measurement?.data.measurement_urdu || row.ur : row.ur};
        });
    }
    classicMeasurementDraft(measurement, field, text) {
        if (field === 'inch_input' || field === 'value_input') this.measurementDraft(measurement, text);
    }
    classicAnswer(optionId) { return this.answers.find((a) => a.data.option_id?.id === optionId); }
    async setInterfaceMode(mode) {
        if (this.props.readonly || !this.classicAvailable || !['classic', 'modern'].includes(mode) || this.switchingInterface) return;
        this.switchingInterface = true;
        try {
            // Flush local widget drafts before their templates are unmounted.
            // This stays in the form model; switching does not save the order or reload it.
            const proms = [];
            this.props.record.model.bus.trigger('NEED_LOCAL_CHANGES', { proms });
            const results = await Promise.all(proms);
            if (results.includes(false)) return;
            await this.line.update({ interface_mode: mode });
            this.state.showRequiredErrors = false;
            this.state.measurementErrorMessage = '';
        } finally { this.switchingInterface = false; }
    }
    async setClassicSelection(field, value) {
        if (!this.props.readonly) await this.line.update({ [field]: value });
    }

    get answers() {
        const records = this.line?.data.style_answer_ids?.records || [];
        return records.filter((answer) => answer.data.applicable !== false);
    }

    get showMeasurementGuide() {
        if (Boolean(this.line?.data.show_measurement_guide)) return true;
        const name = String(this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '').toLowerCase();
        return name.includes('shalwar') || name.includes('kameez') || name.includes('kurta') || name.includes('شلوار');
    }

    get showCoatGuide() {
        if (Boolean(this.line?.data.coat_measurement_input)) return true;
        const name = String(this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '').toLowerCase();
        return (name.includes('coat') || name.includes('blazer') || name.includes('sherwani') || name.includes('کوٹ')) && !name.includes('waistcoat') && !name.includes('pant');
    }

    get showLadiesTrouserGuide() {
        const name = String(this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '').toLowerCase();
        const gender = this.line?.data.measurement_effective_gender || this.line?.data.order_gender || this.props.record.data.gender;
        return (name.includes('trouser') || name.includes('pant') || name.includes('ٹراؤزر')) && (gender === 'ladies' || name.includes('ladies') || name.includes('لیڈیز'));
    }

    get showPantGuide() {
        if (this.showLadiesTrouserGuide) return false;
        if (Boolean(this.line?.data.pant_measurement_input)) return true;
        const name = String(this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '').toLowerCase();
        return name.includes('pant') || name.includes('trouser') || name.includes('پتلون');
    }

    get showLadiesPlainShirtGuide() {
        const name = String(this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '').toLowerCase();
        const gender = this.line?.data.measurement_effective_gender || this.line?.data.order_gender || this.props.record.data.gender;
        return (name.includes('shirt') || name.includes('شرٹ')) && (gender === 'ladies' || name.includes('ladies') || name.includes('plain') || name.includes('لیڈیز')) && !name.includes('kameez');
    }

    get showShirtGuide() {
        if (this.showLadiesPlainShirtGuide) return false;
        if (Boolean(this.line?.data.shirt_measurement_input)) return true;
        const name = String(this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '').toLowerCase();
        return (name.includes('shirt') || name.includes('شرٹ')) && !name.includes('ladies') && !name.includes('kameez');
    }

    get showGhagraGuide() {
        const name = String(this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '').toLowerCase();
        return name.includes('ghagra') || name.includes('gaggra') || name.includes('gaagra') || name.includes('lehenga') || name.includes('گھاگھرا');
    }

    get showWaistcoatGuide() {
        const name = String(this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '').toLowerCase();
        return (name.includes('waistcoat') || name.includes('wiscoat') || name.includes('ویسٹ کوٹ')) && !name.includes('pant');
    }

    get showReferenceGuide() {
        return Boolean(this.hasConfiguredGuideImage || this.guideFilename);
    }

    get stylePanelHeading() {
        if (this.showGhagraGuide) {
            return this.state.measurementLang === 'ur' ? 'گھاگھرا کے اسٹائل کی ترتیب' : 'Ghagra Style Configuration';
        }
        if (this.showLadiesPlainShirtGuide) {
            return this.state.measurementLang === 'ur' ? 'لیڈیز شرٹ کے اسٹائل کی ترتیب' : 'Ladies Shirt Style Configuration';
        }
        if (this.showLadiesTrouserGuide) {
            return this.state.measurementLang === 'ur' ? 'لیڈیز ٹراؤزر کے اسٹائل کی ترتیب' : 'Ladies Trouser Style Configuration';
        }
        if (this.showPantGuide) {
            return this.state.measurementLang === 'ur' ? 'پتلون کے اسٹائل کی ترتیب' : 'Pant Style Configuration';
        }
        if (this.showCoatGuide) {
            return this.state.measurementLang === 'ur' ? 'کوٹ کے اسٹائل کی ترتیب' : 'Coat Style Configuration';
        }
        if (this.showShirtGuide) {
            return this.state.measurementLang === 'ur' ? 'شرٹ کے اسٹائل کی ترتیب' : 'Shirt Style Configuration';
        }
        if (this.showWaistcoatGuide) {
            return this.state.measurementLang === 'ur' ? 'ویسٹ کوٹ کے اسٹائل کی ترتیب' : 'Waistcoat Style Configuration';
        }
        if (this.showMeasurementGuide) {
            return this.state.measurementLang === 'ur' ? 'شلوار قمیض کے اسٹائل کی ترتیب' : 'Shalwar Kameez Style Configuration';
        }
        const garmentName = String(this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '');
        if (garmentName) {
            return `${garmentName} ${this.styleText('heading')}`;
        }
        return this.styleText('heading');
    }

    get stylePanelSubtitle() {
        if (this.showGhagraGuide) {
            return this.state.measurementLang === 'ur'
                ? 'اس گھاگھرا کے لیے اسٹائل کے انتخاب کریں۔ یہ انتخاب کٹنگ اور سلائی کے عمل میں استعمال ہوں گے۔'
                : 'Select styles for this ghagra. These selections will be used in the cutting and stitching process.';
        }
        if (this.showLadiesPlainShirtGuide) {
            return this.state.measurementLang === 'ur'
                ? 'اس لیڈیز شرٹ کے لیے اسٹائل کے انتخاب کریں۔ یہ انتخاب کٹنگ اور سلائی کے عمل میں استعمال ہوں گے۔'
                : 'Select styles for this shirt. These selections will be used in the cutting and stitching process.';
        }
        if (this.showLadiesTrouserGuide) {
            return this.state.measurementLang === 'ur'
                ? 'اس لیڈیز ٹراؤزر کے لیے اسٹائل کے انتخاب کریں۔ یہ انتخاب کٹنگ اور سلائی کے عمل میں استعمال ہوں گے۔'
                : 'Select styles for this trouser. These selections will be used in the cutting and stitching process.';
        }
        if (this.showCoatGuide) {
            return this.state.measurementLang === 'ur'
                ? 'اس کوٹ کے لیے اسٹائل کے انتخاب کریں۔ یہ انتخاب کوٹ کی کٹنگ اور سلائی کے عمل میں استعمال ہوں گے۔'
                : 'Select styles for this coat. These selections will be used in the coat cutting and stitching process.';
        }
        if (this.showPantGuide) {
            return this.state.measurementLang === 'ur'
                ? 'اس پتلون کے لیے اسٹائل کے انتخاب کریں۔ یہ انتخاب پیمائش کے مطابق ڈیزائن اور سلائی کے عمل میں استعمال ہوں گے۔'
                : 'Select styles for this pant. These selections will be used according to measurements in the design and stitching process.';
        }
        if (this.showShirtGuide) {
            return this.state.measurementLang === 'ur'
                ? 'شرٹ کے لیے اسٹائل کے انتخاب کریں۔ یہ انتخاب پیمائش کے مطابق ڈیزائن اور سلائی کے عمل میں استعمال ہوں گے۔'
                : 'Select styles for this shirt. These selections will be used according to measurements in the design and stitching process.';
        }
        if (this.showWaistcoatGuide) {
            return this.state.measurementLang === 'ur'
                ? 'اس ویسٹ کوٹ کے لیے اسٹائل کے انتخاب کریں۔ یہ انتخاب ویسٹ کوٹ کی کٹنگ اور سلائی کے عمل میں استعمال ہوں گے۔'
                : 'Select styles for this waistcoat. These selections will be used in the waistcoat cutting and stitching process.';
        }
        return this.state.measurementLang === 'ur'
            ? 'اس لباس کے لیے اسٹائل کے انتخاب کریں۔ یہ انتخاب کٹنگ اور سلائی کے عمل میں استعمال ہوں گے۔'
            : 'Select styles for this garment. These selections will be used in the cutting and stitching process.';
    }

    get measurementPanelHeading() {
        if (this.showGhagraGuide) return this.state.measurementLang === 'ur' ? 'گھاگھرا کی پیمائشیں' : 'Ghagra Measurements';
        if (this.showLadiesPlainShirtGuide) return this.state.measurementLang === 'ur' ? 'لیڈیز شرٹ کی پیمائشیں' : 'Ladies Shirt Measurements';
        if (this.showLadiesTrouserGuide) return this.state.measurementLang === 'ur' ? 'لیڈیز ٹراؤزر کی پیمائشیں' : 'Ladies Trouser Measurements';
        if (this.showPantGuide) return this.state.measurementLang === 'ur' ? 'پتلون کی پیمائشیں' : 'Pant Measurements';
        if (this.showCoatGuide) return this.state.measurementLang === 'ur' ? 'کوٹ کی پیمائشیں' : 'Coat Measurements';
        if (this.showShirtGuide) return this.state.measurementLang === 'ur' ? 'شرٹ کی پیمائشیں' : 'Shirt Measurements';
        if (this.showWaistcoatGuide) return this.state.measurementLang === 'ur' ? 'ویسٹ کوٹ کی پیمائشیں' : 'Waistcoat Measurements';
        if (this.showMeasurementGuide) return this.state.measurementLang === 'ur' ? 'شلوار قمیض کی پیمائشیں' : 'Shalwar Kameez Measurements';
        const garmentName = String(this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '');
        if (garmentName) {
            return `${garmentName} ${this.state.measurementLang === 'ur' ? 'کی پیمائشیں' : 'Measurements'}`;
        }
        return this.styleText('measurements');
    }

    get guidePanelHeading() {
        if (this.showGhagraGuide) return this.state.measurementLang === 'ur' ? 'رہنمائی تصویر – گھاگھرا' : 'Measurement Guide – Ghagra';
        if (this.showLadiesPlainShirtGuide) return this.state.measurementLang === 'ur' ? 'رہنمائی تصویر – لیڈیز شرٹ' : 'Measurement Guide – Plain Ladies Shirt';
        if (this.showLadiesTrouserGuide) return this.state.measurementLang === 'ur' ? 'رہنمائی تصویر – لیڈیز ٹراؤزر' : 'Measurement Guide – Ladies Trouser';
        if (this.showPantGuide) return this.state.measurementLang === 'ur' ? 'رہنمائی تصویر – پتلون' : 'Measurement Guide – Pant';
        if (this.showCoatGuide) return this.state.measurementLang === 'ur' ? 'رہنمائی تصویر – کوٹ' : 'Measurement Guide – Coat';
        if (this.showShirtGuide) return this.state.measurementLang === 'ur' ? 'رہنمائی تصویر – شرٹ' : 'Measurement Guide – Shirt';
        if (this.showWaistcoatGuide) return this.state.measurementLang === 'ur' ? 'رہنمائی تصویر – ویسٹ کوٹ' : 'Measurement Guide – Waistcoat';
        const gender = this.line?.data.measurement_effective_gender || this.line?.data.order_gender || this.props.record.data.gender;
        const garmentName = String(this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '');
        if (gender === 'ladies' || garmentName.toLowerCase().includes('ladies')) {
            return this.state.measurementLang === 'ur' ? 'رہنمائی تصویر – شلوار قمیض (لیڈیز)' : 'Measurement Guide – Shalwar Kameez (Ladies)';
        }
        if (this.showMeasurementGuide || garmentName.toLowerCase().includes('shalwar') || garmentName.toLowerCase().includes('kameez')) {
            return this.state.measurementLang === 'ur' ? 'رہنمائی تصویر – شلوار قمیض' : 'Measurement Guide – Shalwar Kameez';
        }
        return this.state.measurementLang === 'ur'
            ? `رہنمائی تصویر – ${garmentName || 'لباس'}`
            : `Measurement Guide – ${garmentName || 'Garment'}`;
    }

    get guideFigcaption() {
        if (this.showGhagraGuide) return 'Ghagra measurement guide — flare and length reference points';
        if (this.showLadiesPlainShirtGuide) return 'Ladies Shirt measurement guide — front, chest, and length reference';
        if (this.showLadiesTrouserGuide) return 'Ladies Trouser measurement guide — waist, hip, and length';
        if (this.showCoatGuide) return 'Coat measurement guide — front and back reference points';
        if (this.showPantGuide) return 'Pant / Trouser measurement guide — front and side';
        if (this.showShirtGuide) return 'Shirt measurement guide — front and collar reference';
        if (this.showWaistcoatGuide) return 'Waistcoat measurement guide — front and back reference points';
        const gender = this.line?.data.measurement_effective_gender || this.line?.data.order_gender || this.props.record.data.gender;
        const garmentName = String(this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '');
        const clean = garmentName.toLowerCase();
        if (gender === 'ladies' || clean.includes('ladies')) {
            return 'Ladies Shalwar Kameez measurement guide';
        }
        if (clean.includes('shalwar') || clean.includes('kameez') || clean.includes('kurta')) {
            return 'Shalwar Kameez measurement guide — front and back reference points';
        }
        return `${garmentName || 'Garment'} measurement guide`;
    }

    styleIcon(answer) {
        const key = String(answer?.data?.question_label || '').toLowerCase();
        if (key.includes('silhouette') || key.includes('flare') || key.includes('ghagra')) return 'fa-female';
        if (key.includes('dupatta')) return 'fa-leaf';
        if (key.includes('collar') || key.includes('neck') || key.includes('lapel')) return 'fa-bookmark';
        if (key.includes('cuff') || key.includes('sleeve')) return 'fa-hand-o-right';
        if (key.includes('pocket')) return 'fa-folder-o';
        if (key.includes('button')) return 'fa-circle-o';
        if (key.includes('fit')) return 'fa-arrows-h';
        if (key.includes('vent') || key.includes('slit')) return 'fa-bars';
        if (key.includes('back')) return 'fa-square-o';
        if (key.includes('front') || key.includes('placket') || key.includes('cut')) return 'fa-columns';
        if (key.includes('waist') || key.includes('belt')) return 'fa-minus';
        if (key.includes('bottom') || key.includes('hem') || key.includes('daman')) return 'fa-level-down';
        if (key.includes('lining')) return 'fa-shield';
        if (key.includes('embroidery') || key.includes('lace') || key.includes('decoration')) return 'fa-magic';
        return 'fa-tag';
    }

    get guideFilename() {
        const config = this.selectedGarmentConfig;
        if (config && config.guide_image_filename && typeof config.guide_image_filename === 'string' && config.guide_image_filename.trim()) {
            return config.guide_image_filename.trim();
        }
        const line = this.line;
        if (!line) return null;
        const guideField = line.data.garment_guide_image;
        if (guideField && typeof guideField === 'string' && guideField.trim()) {
            return guideField.trim();
        }
        const val = line.data.garment_type_id;
        let name = '';
        if (Array.isArray(val) && val.length > 1) {
            name = val[1] || '';
        } else if (val && typeof val === "object") {
            name = val.display_name || val.name || '';
        } else if (typeof val === "string") {
            name = val;
        }
        const gender = line.data.measurement_effective_gender || line.data.order_gender || this.props.record?.data?.gender;
        const garmentId = this.garmentTypeId;
        return getGarmentGuideFilename(name, gender, guideField, garmentId);
    }

    get garmentTypeId() {
        const val = this.line?.data.garment_type_id;
        if (!val) return null;
        if (Array.isArray(val) && val.length) return val[0];
        if (typeof val === "object" && val.id) return val.id;
        if (typeof val === "number") return val;
        return null;
    }

    get hasConfiguredGuideImage() {
        const config = this.selectedGarmentConfig;
        if (config && typeof config.has_configured_guide_image === 'boolean') {
            return config.has_configured_guide_image;
        }
        if (typeof this.line?.data?.has_configured_guide_image === 'boolean') {
            return this.line.data.has_configured_guide_image;
        }
        return Boolean(
            this.line?.data.garment_has_configured_guide_image
            || this.line?.data.garment_type_id?.has_configured_guide_image
        );
    }

    get configuredGuideImageUrl() {
        const garmentTypeId = this.garmentTypeId;
        if (!garmentTypeId || !this.hasConfiguredGuideImage) return null;
        const config = this.selectedGarmentConfig;
        const lineData = this.line?.data;
        const hasGuideImage = Boolean(
            (config && config.measurement_guide_image)
            || (lineData && lineData.measurement_guide_image)
            || (lineData && lineData.has_configured_guide_image && !lineData.measurement_diagram)
        );
        const hasDiagram = Boolean(
            (config && config.measurement_diagram)
            || (lineData && lineData.measurement_diagram)
        );
        const fieldName = (hasGuideImage || !hasDiagram) ? 'measurement_guide_image' : 'measurement_diagram';
        const writeDate = config?.write_date || lineData?.garment_write_date || lineData?.garment_type_write_date || '';
        const uniqueParam = writeDate ? `&unique=${encodeURIComponent(String(writeDate))}` : '';
        return `/web/image?model=tailoring.garment.type&id=${garmentTypeId}&field=${fieldName}${uniqueParam}`;
    }

    get defaultStaticGuideImage() {
        const fname = this.guideFilename;
        if (!fname) return null;
        const config = this.selectedGarmentConfig;
        const lineData = this.line?.data;
        const writeDate = config?.write_date || lineData?.garment_write_date;
        const version = writeDate
            ? `${STATIC_GUIDE_ASSET_VERSION}_${encodeURIComponent(String(writeDate))}`
            : STATIC_GUIDE_ASSET_VERSION;
        return `${STATIC_GUIDE_BASE_URL}${fname}?v=${version}`;
    }

    get classicGuideSource() {
        const config = this.selectedGarmentConfig;
        const data = this.line?.data;
        if (this.hasConfiguredGuideImage) {
            const image = config?.measurement_guide_image || config?.measurement_diagram
                || data?.measurement_guide_image || data?.measurement_diagram;
            return image ? this.configuredGuideImageUrl : null;
        }
        // Classic follows the selected garment's actual configuration. An
        // unset filename must not acquire an inferred guide from its name.
        const filename = config?.guide_image_filename || data?.garment_guide_image;
        return typeof filename === 'string' && filename.trim() ? this.defaultStaticGuideImage : null;
    }

    get classicGuideImage() {
        const source = this.classicGuideSource;
        return source && this.state.classicGuideError !== source ? source : null;
    }

    onClassicGuideImageError(event) {
        const source = event?.target?.getAttribute('src') || this.classicGuideSource;
        // A delayed error from a previous garment must not hide the new guide.
        if (source === this.classicGuideSource) this.state.classicGuideError = source;
    }

    get measurementGuideImage() {
        // Case A – Custom Guide enabled:
        // If Custom Guide is enabled and a configured Measurement Diagram exists, display that configured image.
        if (this.hasConfiguredGuideImage) {
            const configuredUrl = this.configuredGuideImageUrl;
            if (configuredUrl) {
                return configuredUrl;
            }
        }

        // Case B – Custom Guide disabled:
        // Use the Default Guide filename from the selected Garment Type configuration record and load the corresponding image from static/src/img/
        const staticUrl = this.defaultStaticGuideImage;
        if (staticUrl) {
            return staticUrl;
        }

        // Case C – Missing default image:
        // Display a neutral placeholder.
        return null;
    }

    onGuideImageError(ev) {
        if (!ev || !ev.target) return;
        const dataset = ev.target.dataset || (ev.target.dataset = {});
        if (dataset.fallbackTried) {
            if (ev.target.style) ev.target.style.display = 'none';
            return;
        }
        dataset.fallbackTried = 'true';
        const staticUrl = this.defaultStaticGuideImage;
        if (staticUrl && ev.target.src !== staticUrl && !String(ev.target.src || '').endsWith(staticUrl)) {
            ev.target.src = staticUrl;
        } else if (ev.target.style) {
            ev.target.style.display = 'none';
        }
    }

    get measurementGuideAlt() {
        if (this.showGhagraGuide) {
            return 'Ghagra measurement reference: waist, length, and flare';
        }
        if (this.showLadiesPlainShirtGuide) {
            return 'Ladies Shirt measurement reference: chest, waist, hip, length, shoulder, and sleeve';
        }
        if (this.showLadiesTrouserGuide) {
            return 'Ladies Trouser measurement reference: waist, hip, outseam, and bottom opening';
        }
        if (this.showCoatGuide) {
            return 'Coat front and back measurement reference: chest, waist, hip, shoulder, sleeve opening, sleeve length, front length and back length';
        }
        if (this.showPantGuide) {
            return 'Trouser measurement reference: waist, hip, outseam, inseam, thigh, knee, and bottom opening';
        }
        if (this.showShirtGuide) {
            return 'Shirt measurement reference: collar, chest, waist, sleeve length, shoulder, and shirt length';
        }
        if (this.showWaistcoatGuide) {
            return 'Waistcoat front and back measurement reference: chest, waist, shoulder, neck, front length and back length';
        }
        const gender = this.line?.data.measurement_effective_gender || this.line?.data.order_gender || this.props.record.data.gender;
        const garmentName = String(this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '');
        const clean = garmentName.toLowerCase();
        if (gender === 'ladies' || clean.includes('ladies')) {
            return 'Ladies Shalwar Kameez measurement reference: chest, waist, hip, sleeve length, Kameez length and Shalwar length';
        }
        if (clean.includes('shalwar') || clean.includes('kameez') || clean.includes('kurta')) {
            return 'Shalwar Kameez reference showing chest, sleeve length, Kameez length and Shalwar length';
        }
        const displayName = this.line?.data.garment_type_id?.display_name || this.line?.data.garment_type_id?.[1] || '';
        return `${displayName || 'Garment'} measurement reference diagram`;
    }

    measurementDraft(measurement, text) {
        if (text === null) delete this.state.measurementDrafts[measurement.id];
        else this.state.measurementDrafts[measurement.id] = text;
    }

    measurementValue(measurement) {
        if (Object.hasOwn(this.state.measurementDrafts, measurement.id)) {
            try { return parseGentsInches(canonicalMeasurement(this.state.measurementDrafts[measurement.id])); }
            catch { return NaN; }
        }
        return this.showReferenceGuide ? measurement.data.inch_value : measurement.data.value;
    }

    get measurements() {
        const records = (this.line?.data.measurement_line_ids?.records || []).filter(
            (measurement) => measurement.data.measurement_applicable
        ).sort((first, second) => first.data.measurement_sequence - second.data.measurement_sequence);
        const seen = new Set();
        return records.filter((m) => {
            const key = m.data.measurement_key || `${m.data.measurement_type_id?.id || m.data.measurement_type_id}:${(m.data.group_id?.id || m.data.group_id) || 0}`;
            if (seen.has(key)) return false;
            seen.add(key);
            return true;
        });
    }

    get categoryMeasurements() {
        return this.isClassic ? this.classicRows.map(row => row.measurement).filter(Boolean) : this.measurements;
    }

    get requiredMeasurements() {
        return this.categoryMeasurements.filter((m) => m.data.measurement_required && (this.classicAvailable || m.data.selected !== false));
    }

    get optionalMeasurements() {
        return this.measurements.filter((m) => !m.data.measurement_required && m.data.selected !== false);
    }

    get requiredMeasurementGroups() {
        return this.groupMeasurements(this.requiredMeasurements);
    }

    get optionalMeasurementGroups() {
        return this.groupMeasurements(this.optionalMeasurements);
    }

    get totalRequiredCount() {
        return this.requiredMeasurements.length;
    }

    get completedRequiredCount() {
        return this.requiredMeasurements.filter(
            (m) => Number.isFinite(this.measurementValue(m)) && this.measurementValue(m) > 0
        ).length;
    }

    get missingRequiredCount() {
        return Math.max(0, this.totalRequiredCount - this.completedRequiredCount);
    }

    get measurementGroups() {
        return this.groupMeasurements(this.measurements.filter((measurement) => measurement.data.selected));
    }

    get additionalMeasurements() {
        return this.measurements.filter((measurement) => !measurement.data.selected && !(this.classicAvailable && measurement.data.measurement_required));
    }

    get additionalMeasurementGroups() {
        return this.groupMeasurements(this.additionalMeasurements);
    }

    groupMeasurements(measurements) {
        const groups = new Map();
        for (const measurement of measurements) {
            const key = measurement.data.measurement_key
                ? measurement.data.measurement_key.split(":")[1]
                : String((measurement.data.group_id?.id || measurement.data.group_id) || 0);
            if (!groups.has(key)) {
                groups.set(key, {
                    key,
                    name: measurement.data.measurement_group,
                    urdu: measurement.data.measurement_group_urdu,
                    measurements: [],
                });
            }
            groups.get(key).measurements.push(measurement);
        }
        return [...groups.values()].map((group) => {
            const mandatory = group.measurements.filter((m) => m.data.measurement_required);
            const optional = group.measurements.filter((m) => !m.data.measurement_required);
            return {
                ...group,
                measurements: [...mandatory, ...optional],
                mandatoryMeasurements: mandatory,
                optionalMeasurements: optional,
                completed: group.measurements.filter((measurement) => Number.isFinite(this.measurementValue(measurement)) && this.measurementValue(measurement) > 0).length,
                missingRequired: mandatory.filter((measurement) => !(Number.isFinite(this.measurementValue(measurement)) && this.measurementValue(measurement) > 0)).length,
            };
        });
    }

    get historicalMeasurements() {
        return (this.line?.data.measurement_line_ids?.records || []).filter(
            (measurement) => !measurement.data.measurement_applicable && measurement.data.value > 0
        );
    }

    formatValue(value) {
        return formatMeasurement(value);
    }

    get missingMandatoryMeasurements() {
        return this.requiredMeasurements.filter((m) => {
            const val = this.measurementValue(m);
            return !(Number.isFinite(val) && val > 0);
        });
    }

    isMissingRequired(measurement) {
        if (!this.state.showRequiredErrors || !this.requiredMeasurements.includes(measurement)) return false;
        const val = this.measurementValue(measurement);
        return !(Number.isFinite(val) && val > 0);
    }

    selectLine(event) {
        this.state.lineId = event.target.value;
        this.state.showRequiredErrors = false;
        this.state.measurementErrorMessage = "";
        const garmentTypeId = this.garmentTypeId;
        if (garmentTypeId) {
            this.loadGarmentConfig(garmentTypeId);
        }
    }

    async ensureStyleDefaults() {
        if (this.props.readonly) return;
        for (const answer of this.answers) {
            if (!answer.data.choice_id && answer.data.applicable) {
                const choices = this.styleChoices(answer).filter(c => c.active !== false);
                if (choices.length) {
                    const defaultChoice = choices[0];
                    if (typeof answer.update === "function") {
                        await answer.update({
                            choice_id: { id: defaultChoice.id, display_name: defaultChoice.name },
                            choice_label: defaultChoice.name,
                        });
                    } else if (answer.data) {
                        answer.data.choice_id = { id: defaultChoice.id, display_name: defaultChoice.name };
                        answer.data.choice_label = defaultChoice.name;
                    }
                }
            }
        }
    }

    get initializationSignature() {
        const line = this.line;
        if (!line) return null;
        const order = this.props.record.data;
        const data = line.data;
        // Mode, language and entered values do not alter configuration readiness.
        // Configuration/context changes do. Keep this local to the owning form.
        return JSON.stringify([
            order.company_id?.id, order.partner_id?.id,
            order.partner_id?.id ? null : [order.customer_name, order.customer_phone],
            order.gender, data.garment_type_id?.id, data.measurement_profile_id?.id,
            data.garment_write_date, data.classic_schema,
            data.configured_measurement_type_ids?.records.map(record => record.resId || record.id),
        ]);
    }

    initializationRows(line = this.line) {
        // Discard can remove setup-created children without changing the form,
        // saved line or configuration. Compare identities only, never values.
        const measurements = (line?.data.measurement_line_ids?.records || []).map(record => {
            const data = record.data || {};
            return JSON.stringify([data.measurement_key, data.measurement_type_id?.id,
                data.group_id?.id, data.template_line_id?.id]);
        }).sort();
        const styles = (line?.data.style_answer_ids?.records || [])
            .map(record => record.data?.option_id?.id || false).sort((a, b) => a - b);
        return JSON.stringify([measurements, styles]);
    }

    async initializeOnce(line = this.line) {
        const revision = this._setupRevision = (this._setupRevision || 0) + 1;
        const entry = ensureMeasurementInitialization(
            toRaw(this.props.record), line.resId || line.id, this.initializationSignature,
            () => this.initialize(line), () => this.initializationRows(line),
        );
        if (entry.pending) this.state.loading = true;
        try {
            await entry.promise;
            // The native garment list may put nested records back in readonly
            // mode. Restore local editability on every mount, without setup RPCs.
            await this.editMeasurementRecords(line);
        } finally {
            if (this._setupRevision === revision) this.state.loading = false;
        }
    }

    async editMeasurementRecords(line) {
        await line.switchMode("edit");
        for (const child of [...line.data.style_answer_ids.records, ...line.data.measurement_line_ids.records]) {
            await child.switchMode("edit");
        }
    }

    async initialize(line = this.line) {
        if (!line || this.props.readonly) return;
        const garmentTypeId = this.garmentTypeId;
        if (garmentTypeId) {
            this.loadGarmentConfig(garmentTypeId);
        }
        this.state.showRequiredErrors = false;
        this.state.measurementErrorMessage = "";
        const request = this._measurementInitialization = (this._measurementInitialization || 0) + 1;
        this.state.loading = true;
        try {
            await line.switchMode("edit");
            await line.update({ style_setup_requested: (line.data.style_setup_requested || 0) + 1 });
            for (const child of [...line.data.style_answer_ids.records, ...line.data.measurement_line_ids.records]) {
                await child.switchMode("edit");
            }
            await this.ensureStyleDefaults();
        } finally {
            if (this._measurementInitialization === request) this.state.loading = false;
        }
    }

    openGarments() {
        // Use the native notebook navigation; no second line-creation path.
        const tab = document.querySelector('.nx_tailoring_order a[name="garment_order_lines_page"]');
        tab?.click();
    }

    saveCustomerMeasurements() {
        if (!this.line || this.props.readonly || this.state.loading) return;
        const missing = this.missingMandatoryMeasurements;
        if (missing.length > 0) {
            this.state.showRequiredErrors = true;
            const lang = this.state.measurementLang;
            const missingNames = missing.map((m) => {
                const row = this.isClassic && this.classicRows.find(row => row.measurement === m);
                if (row) return this.classicLabel(row);
                const urdu = m.data.measurement_urdu;
                const en = m.data.measurement_label;
                return (lang === 'ur' && urdu) ? urdu : (en || urdu);
            });
            const seen = new Set();
            const uniqueNames = missingNames.filter((n) => !seen.has(n) && seen.add(n));
            const msg = (this.isClassic ? _t("Missing Classic measurements: %s.") : _t("Missing Modern measurements: %s."))
                .replace("%s", uniqueNames.join(", "));
            this.state.measurementErrorMessage = msg;
            this.notification.add(msg, { type: "danger" });
            return;
        }

        this.state.showRequiredErrors = false;
        this.state.measurementErrorMessage = "";
        const index = this.lines.indexOf(this.line);
        this.dialog.add(ConfirmationDialog, {
            title: _t("Save Customer Measurements"),
            body: _t("Save a new reusable measurement revision? Previous orders will remain unchanged."),
            confirm: async () => {
                this.state.loading = true;
                try {
                    await this.ensureStyleDefaults();
                    if (!await this.props.record.save()) return;
                    const line = this.lines[index];
                    if (!line?.resId) return;
                    await this.orm.call("tailoring.order.line", "action_save_customer_measurements", [[line.resId]]);
                    this.notification.add(_t("Reusable customer measurements saved."), { type: "success" });
                } finally {
                    this.state.loading = false;
                }
            },
        });
    }

    async previewHistory() {
        if (!this.line || this.props.readonly) return;
        const index = this.lines.indexOf(this.line);
        // History is read-only for an existing matching garment/profile. Do not
        // force an incomplete draft to save merely to inspect previous values.
        let line = this.line;
        let matchesSaved = false;
        if (line.resId) {
            const [saved] = await this.orm.read('tailoring.order.line', [line.resId], ['garment_type_id', 'measurement_profile_id']);
            const id = value => value?.id || value?.[0] || false;
            matchesSaved = saved && id(saved.garment_type_id) === id(line.data.garment_type_id)
                && id(saved.measurement_profile_id) === id(line.data.measurement_profile_id);
        }
        if (!matchesSaved) {
            if (!await this.props.record.save()) return;
            line = this.lines[index];
        }
        if (!line?.resId) return;
        this.state.lineId = line.id;
        const history = await this.orm.call("tailoring.order.line", "get_measurement_history", [[line.resId]]);
        this.state.history = history || null;
        this.state.historyMessage = history?.measurements?.length
            ? ""
            : _t("No previous compatible customer measurements were found.");
    }

    async applyHistory() {
        if (this.props.readonly) return;
        // Reuse the native local-draft flush so an in-flight blur cannot make
        // a current typed value look empty while history is applied.
        const proms = [];
        this.props.record.model.bus.trigger('NEED_LOCAL_CHANGES', { proms });
        if ((await Promise.all(proms)).includes(false)) return;
        const history = this.state.history;
        if (!history) return;
        let applied = 0;
        for (const measurement of this.measurements) {
            const previous = history.measurements.find((item) => item.key === measurement.data.measurement_key);
            if (previous && (measurement.data.classic_row || previous.measurement_2)) {
                const extras = {};
                for (const name of ['measurement_2', 'measurement_3']) {
                    if (previous[name] && !measurement.data[name]) extras[name] = previous[name];
                }
                if (Object.keys(extras).length) { await measurement.update(extras); applied++; }
            }
            if (previous && measurement.data.value && !measurement.data.selected) {
                await measurement.update({ selected: true });
                applied++;
            }
            if (previous && !measurement.data.value) {
                await measurement.update({ value: previous.value, selected: true,
                    input_text: previous.input_text || false, input_unit: previous.input_unit || false });
                applied++;
            }
        }
        if (this.isPantClassic && history.pant_classic) {
            const values = {};
            for (const group of this.classicSchema.groups) {
                if (!this.line.data[group.field] && history.pant_classic[group.field]) values[group.field] = history.pant_classic[group.field];
            }
            if (Object.keys(values).length) { await this.line.update(values); applied++; }
            if (history.pant_classic.notes && !this.props.record.data.suit_details) {
                await this.props.record.update({suit_details:history.pant_classic.notes}); applied++;
            }
        }
        if (this.isShirtClassic && history.shirt_classic) {
            const values = {};
            const names = ['shirt_measurement_8', ...this.classicSchema.flags.map(f => f.field), ...this.classicSchema.groups.map(g => g.field), ...this.classicSchema.table.flatMap(r => r.fields)];
            for (const name of names) {
                if (!this.line.data[name] && history.shirt_classic[name]) values[name] = history.shirt_classic[name];
            }
            if (Object.keys(values).length) { await this.line.update(values); applied++; }
            if (history.shirt_classic.notes && !this.props.record.data.suit_details) {
                await this.props.record.update({suit_details: history.shirt_classic.notes}); applied++;
            }

        }
        if (applied) {
            await this.line.update({
                measurement_source_line_id: { id: history.source_id, display_name: history.order },
            });
        }
        this.state.history = null;
        this.state.historyMessage = applied
            ? _t("Historical values applied to empty inputs. Review them with the customer, then save.")
            : _t("Your entered measurements were preserved; there were no empty inputs to fill.");
    }

    async convertUnit(measurement) {
        const key = measurement.data.measurement_key;
        if (!await this.props.record.save()) return;
        const saved = this.measurements.find((item) => item.data.measurement_key === key);
        if (!saved?.resId) return;
        await this.orm.call("tailoring.measurement.line", "action_convert_unit", [[saved.resId]]);
        await this.props.record.load();
        await this.initialize();
    }
}

registry.category("fields").add("tailoring_style_editor", {
    component: TailoringStyleEditor,
    supportedTypes: ["one2many"],
    useSubView: true,
});

registry.category("fields").add("gents_inch", {
    component: GentsInchField,
    supportedTypes: ["char"],
});
