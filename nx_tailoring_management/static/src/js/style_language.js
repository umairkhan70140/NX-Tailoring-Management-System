/** @odoo-module **/

export const DEFAULT_STYLE_LANGUAGE = 'ur';

const MESSAGES = {
    heading: ['Garment Style Configuration', 'لباس کے اسٹائل کی ترتیب'],
    savedChoice: ['Saved choice', 'محفوظ شدہ انتخاب'],
    savedConfiguration: ['Saved configuration', 'محفوظ شدہ ترتیب'],
    notApplicable: ['Currently not applicable', 'فی الحال لاگو نہیں'],
    selectOption: ['Select an option', 'ایک آپشن منتخب کریں'],
    noOptions: ['No options configured', 'کوئی آپشن ترتیب نہیں دیا گیا'],
    unanswered: ['Unanswered', 'کوئی انتخاب نہیں کیا گیا'],
    loading: ['Loading configured definitions…', 'ترتیب شدہ اختیارات لوڈ ہو رہے ہیں…'],
    noQuestions: ['No style questions configured. Authorized users can add them in Configuration → Style Options.',
        'اس لباس کے لیے اسٹائل کے سوالات ترتیب نہیں دیے گئے۔ مجاز صارف ترتیب میں اسٹائل کے اختیارات شامل کر سکتے ہیں۔'],
    selectGarment: ['Select Garment (for Style & Measurements)', 'لباس منتخب کریں (اسٹائل اور پیمائش کے لیے)'],
    refresh: ['Refresh Configuration', 'ترتیب دوبارہ لوڈ کریں'],
    saveCustomerMeasurements: ['Save Customer Measurements', 'کسٹمر پیمائشیں محفوظ کریں'],
    loadLastMeasurements: ['Load Last Measurements', 'پچھلی پیمائشیں لوڈ کریں'],
    saveAsTemplate: ['Save as Customer Measurement Template', 'کسٹمر پیمائش کا ٹیمپلیٹ محفوظ کریں'],
    measurements: ['Measurements', 'پیمائشیں'],
};

export function styleLabel(english, urdu, language) {
    return language === 'ur' && typeof urdu === 'string' && urdu.trim() ? urdu : (english || '');
}

export function styleMessage(key, language) {
    const pair = MESSAGES[key];
    return pair ? pair[language === 'ur' ? 1 : 0] : key;
}

export function setSharedStyleLanguage(state, language) {
    // Display-only state: no record.update/save, RPC or measurement conversion.
    if (language === 'ur' || language === 'en') state.measurementLang = language;
}
