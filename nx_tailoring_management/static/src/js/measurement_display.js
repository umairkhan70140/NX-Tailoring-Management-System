/** @odoo-module **/
// Presentation only: keep every non-fraction character exactly as supplied.
export function halfMeasurementParts(value) {
    const text=String(value || '');
    const parts=[];
    const pattern=/(?<![\d/])1\/2(?![\d/])|½/g;
    let offset=0;
    for(const match of text.matchAll(pattern)) {
        if(match.index>offset) parts.push({text:text.slice(offset,match.index)});
        parts.push({text:match[0],fraction:true});
        offset=match.index+match[0].length;
    }
    if(offset<text.length || !parts.length) parts.push({text:text.slice(offset)});
    return parts;
}

// Split presentation only. The input widget still edits and saves its original text.
export function alignedMeasurementParts(value) {
    const text = String(value ?? '').trim();
    const match = text.match(/^(\d+)([.,]\d+)?(?:\s+(\d+)\/(\d+)|\s*([½¼¾]))?\s*(["'″′]*)$/);
    if (!match) return null;
    const [, whole, decimal, numerator, denominator, glyph, unit] = match;
    const fraction = glyph ? { '½': ['1', '2'], '¼': ['1', '4'], '¾': ['3', '4'] }[glyph]
        : numerator && Number(denominator) ? [numerator, denominator] : null;
    if (numerator && !fraction) return null;
    return { whole, decimal: decimal || '', fraction, unit };
}
