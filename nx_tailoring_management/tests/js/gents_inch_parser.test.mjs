import test from 'node:test';
import assert from 'node:assert/strict';
import { parseGentsInches, formatMeasurement, formatMeasurementDecimal, canonicalMeasurement, fractionParts } from '../../static/src/js/gents_inch_parser.js';

test('Gents inches accept numeric, decimals, and mixed-fraction inputs', () => {
    for (const [input, expected] of [
        ['42', 42],
        ['42', 42],
        ['42.5', 42.5],
        ['42.23', 42.23],
        ['42 1/2', 42.5],
        ['36 1/4', 36.25],
        ['28 3/4', 28.75],
        ['40 1/2', 40.5],
        ['24', 24],
        ['24.2', 24.2],
        ['33 1/2', 33.5],
    ]) {
        assert.equal(parseGentsInches(input), expected);
    }
});
test('Gents inches round to two decimals and allow clearing', () => {
    assert.equal(parseGentsInches('24.567'), 24.57);
    assert.equal(parseGentsInches('24.56'), 24.56);
    assert.equal(parseGentsInches(''), 0);
});
test('Gents inches reject malformed, negative and nonfinite inputs', () => {
    for (const input of ['-42', '-12.50', '-1/2', '-42 1/2', '33.1/2', '-1', '-0.01', '33 1/0', '33 2/1', 'NaN', 'Infinity', '1+2']) {
        assert.throws(() => parseGentsInches(input));
    }
});

test('Measurement decimal formatting converts values into normalized decimals', () => {
    assert.equal(formatMeasurementDecimal(42), '42');
    assert.equal(formatMeasurementDecimal(42.5), '42.5');
    assert.equal(formatMeasurementDecimal(42.23), '42.23');
    assert.equal(formatMeasurementDecimal(36.25), '36.25');
    assert.equal(formatMeasurementDecimal(28.75), '28.75');
    assert.equal(formatMeasurementDecimal(40.5), '40.5');
    assert.equal(formatMeasurementDecimal(0), '');
    assert.equal(formatMeasurementDecimal('0'), '');
    assert.equal(formatMeasurementDecimal(''), '');
    assert.equal(formatMeasurementDecimal(null), '');
    assert.equal(formatMeasurementDecimal(false), '');
});

test('Measurement fraction formatting converts .50 to 1/2 and empty for zero', () => {
    assert.equal(formatMeasurement(40.50), '40 1/2');
    assert.equal(formatMeasurement(36.50), '36 1/2');
    assert.equal(formatMeasurement(40.22), '40.22');
    assert.equal(formatMeasurement(40.25), '40.25');
    assert.equal(formatMeasurement(40.75), '40.75');
    assert.equal(formatMeasurement(40.00), '40');
    assert.equal(formatMeasurement(0.5), '1/2');
    assert.equal(formatMeasurement(0), '');
    assert.equal(formatMeasurement(''), '');
});

test('Coat reuses numeric and mixed-inch parsing without accepting malformed fractions', () => {
    for (const [input, expected] of [['24', 24], ['24.2', 24.2], ['24.5', 24.5], ['33.5', 33.5], ['33 1/2', 33.5]]) {
        assert.equal(parseGentsInches(input), expected);
    }
    assert.throws(() => parseGentsInches('33.1/2'));
    assert.throws(() => parseGentsInches('-1'));
});


test('Fraction intent survives serialization while decimals stay decimal', () => {
    for (const input of ['34', '34.00', '34 1/2', '33 1/2', '32 1/2', '34.5']) {
        const text = canonicalMeasurement(input);
        assert.equal(JSON.parse(JSON.stringify({ text })).text, text);
        assert.equal(text, input === '34.00' ? '34' : input);
    }
    assert.deepEqual(fractionParts('34 1/2'), { whole: '34', numerator: '1', denominator: '2' });
    assert.equal(fractionParts('34.5'), null);
    for (const input of ['-34', '-34.5', '-1/2', '-34 1/2']) {
        assert.throws(() => canonicalMeasurement(input), /Negative measurements are not allowed/);
    }
});


test('compact halves insert spacing without changing decimals or valid fractions', () => {
    for (const [input, expected] of [
        ['401/2', '40 1/2'], ['331/2', '33 1/2'], ['451/2', '45 1/2'],
        ['301/2', '30 1/2'], ['40 1/2', '40 1/2'], ['45 1/2', '45 1/2'],
        ['40.5', '40.5'], ['1/2', '1/2'], ['3/4', '3/4'], ['40 3/4', '40 3/4'],
    ]) {
        assert.equal(canonicalMeasurement(input), expected);
        assert.equal(parseGentsInches(input), parseGentsInches(expected));
    }
    for (const input of ['11/2', '401/3', '402/3', '401/0', '-401/2']) {
        assert.throws(() => canonicalMeasurement(input));
    }
});
