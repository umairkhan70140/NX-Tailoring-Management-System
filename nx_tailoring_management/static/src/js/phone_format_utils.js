/** @odoo-module **/
export function cleanCustomerPhoneDigits(value) { return String(value || '').replace(/[^0-9]/g, ''); }
export function formatPakistaniDraft(value) {
    const digits = cleanCustomerPhoneDigits(value).slice(0, 11);
    return digits.length > 4 ? digits.slice(0, 4) + '-' + digits.slice(4) : digits;
}
export function parsePakistaniPhone(value) {
    const text = String(value || '').trim();
    if (!/^03[0-9]{2}-?[0-9]{7}$/.test(text)) throw new Error('Enter a Pakistani mobile number with exactly 11 digits starting with 03, such as 0300-0000000.');
    const number = formatPakistaniDraft(text);
    return { number, national: number };
}
export function formatCustomerPhone(value) {
    const text = String(value || '');
    let digits = cleanCustomerPhoneDigits(text);
    if (text.startsWith('+92')) digits = '0' + digits.slice(2);
    else if (text.startsWith('0092')) digits = '0' + digits.slice(4);
    return /^03[0-9]{9}$/.test(digits) ? formatPakistaniDraft(digits) : text;
}
export function phoneLookupKey(value) {
    const digits = cleanCustomerPhoneDigits(formatCustomerPhone(value));
    return /^03[0-9]{9}$/.test(digits) ? '92' + digits.slice(1) : digits;
}
export const formatPakistaniPhone = formatCustomerPhone;
export const cleanPakistaniPhoneDigits = cleanCustomerPhoneDigits;
