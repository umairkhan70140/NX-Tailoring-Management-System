/** @odoo-module **/

// Only compact half measurements with a multi-digit whole part are inferred.
// Short improper fractions and other denominators remain invalid/ambiguous.
function normalizeCompactHalf(text) {
    return text.replace(/^([1-9]\d+)1\/2$/, '$1 1/2');
}

export function parseGentsInches(input) {
    let text = String(input ?? '').trim();
    if (!text) return 0;
    // Replace comma with dot for decimal point support (e.g. 38,5 -> 38.5)
    text = normalizeCompactHalf(text.replace(',', '.'));

    // Reject negative numbers explicitly (-42, -12.50, -1/2, -42 1/2)
    if (text.startsWith('-') || /^-/.test(text)) {
        throw new Error('Negative measurements are not allowed. Please enter a positive measurement.');
    }

    // Support fractions: 1/2, 38 1/2, 38-1/2, 38 1/4, 38-1/4, 38 3/4, 38-3/4
    const mixed = text.match(/^(?:(\d+)(?:[\s\-]+))?(\d+)\/(\d+)$/);
    let value;
    if (mixed) {
        const whole = mixed[1] ? Number(mixed[1]) : 0;
        const numerator = Number(mixed[2]);
        const denominator = Number(mixed[3]);
        if (!denominator || numerator >= denominator) {
            throw new Error('Enter inches such as 24.5 or 33 1/2.');
        }
        value = whole + numerator / denominator;
    } else if (/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(text)) {
        value = Number(text);
    } else {
        throw new Error('Enter inches such as 24.5 or 33 1/2.');
    }
    const rounded = Math.round((value + Number.EPSILON) * 100) / 100;
    if (!Number.isFinite(rounded) || rounded < 0) {
        throw new Error('Negative measurements are not allowed. Please enter a positive measurement.');
    }
    return rounded;
}

export function formatMeasurementDecimal(value) {
    if (value === null || value === undefined || value === false || value === '' || Number(value) === 0) {
        return '';
    }
    const num = Number(value);
    if (!Number.isFinite(num) || num < 0) {
        return '';
    }
    return String(Math.round((num + Number.EPSILON) * 100) / 100);
}

export function formatMeasurement(value) {
    if (value === null || value === undefined || value === false || value === '' || Number(value) === 0) {
        return '';
    }
    const num = Number(value);
    if (!Number.isFinite(num) || num < 0) {
        return '';
    }
    const rounded = Math.round((num + Number.EPSILON) * 100) / 100;
    const intPart = Math.trunc(rounded);
    const decPart = Math.round(Math.abs(rounded - intPart) * 100) / 100;

    if (Math.abs(decPart - 0.5) < 0.0001) {
        return intPart !== 0 ? `${intPart} 1/2` : '1/2';
    }
    if (decPart === 0) {
        return String(intPart);
    }
    return String(rounded);
}

// Keep decimal and fractional entry distinct; numeric storage remains compatible.
export function canonicalMeasurement(input) {
    const text = normalizeCompactHalf(String(input ?? '').trim().replace('½', ' 1/2').replace(',', '.').trim());
    const value = parseGentsInches(text);
    const mixed = text.match(/^(?:(\d+)[\s-]+)?(\d+)\/(\d+)$/);
    if (mixed) return `${Number(mixed[1]) ? Number(mixed[1]) + ' ' : ''}${Number(mixed[2])}/${Number(mixed[3])}`;
    return value ? String(value) : '';
}

export function fractionParts(text) {
    const match = String(text || '').match(/^(?:(\d+) )?(\d+)\/(\d+)$/);
    return match ? { whole: match[1] || '', numerator: match[2], denominator: match[3] } : null;
}
