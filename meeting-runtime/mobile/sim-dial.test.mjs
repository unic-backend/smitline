import test from 'node:test';
import assert from 'node:assert/strict';
import { senegalDialUri } from './sim-dial.mjs';

test('local and international Senegal numbers', () => {
  for (const n of ['77 000 00 00', '+221 77 000 00 00', '00221770000000', '77-000-00-00']) {
    assert.equal(senegalDialUri(n), 'tel:+221770000000');
  }
});
test('rejects USSD, special schemes, short numbers and foreign numbers', () => {
  for (const n of ['#123#', '*123#', '17', '+33123456789', 'tel:770000000', '770000000;ext=1', '', null]) {
    assert.throws(() => senegalDialUri(n));
  }
});
