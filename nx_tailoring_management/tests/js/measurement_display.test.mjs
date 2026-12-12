import test from 'node:test';
import assert from 'node:assert/strict';
import {alignedMeasurementParts, halfMeasurementParts} from '../../static/src/js/measurement_display.js';
test('Half presentation preserves all source text, spaces, punctuation and symbols',()=>{
 for(const text of ['33 1/2','34 1/2','23 1/2','33½',' 33 1/2" ',"34 1/2''",'33, 1/2 · note']) {
  const parts=halfMeasurementParts(text);
  assert.equal(parts.map(p=>p.text).join(''),text);
  assert.equal(parts.filter(p=>p.fraction).length,1);
 }
});
test('Whole numbers, decimals, other fractions and slash notation remain untouched',()=>{
 for(const text of ['33','34.5','34,5','33 1/4','12/20','11/2','http://a/1/2','ABC / notes']) {
  const parts=halfMeasurementParts(text);
  assert.equal(parts.map(p=>p.text).join(''),text);
  assert.equal(parts.some(p=>p.fraction),false);
 }
});

test('Whole-number anchor remains separate from fractions, decimals and inch marks', () => {
    for (const [text, whole, decimal, fraction, unit] of [
        ['22 1/2', '22', '', ['1', '2'], ''],
        ['34', '34', '', null, ''],
        ['22 1/4"', '22', '', ['1', '4'], '"'],
        ['3"', '3', '', null, '"'],
        ['34¼″', '34', '', ['1', '4'], '″'],
        ['23.75', '23', '.75', null, ''],
    ]) {
        assert.deepEqual(alignedMeasurementParts(text), { whole, decimal, fraction, unit });
    }
    assert.equal(alignedMeasurementParts('33.5 / 1"'), null);
    assert.equal(alignedMeasurementParts('22 1/0'), null);
});
