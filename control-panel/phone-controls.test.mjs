import test from 'node:test';
import assert from 'node:assert/strict';
import { phoneBrief, liveInstruction } from './phone-controls.mjs';

test('manual phone call is bounded, French and explicitly confirmed', () => {
  assert.deepEqual(phoneBrief({ to: '+221770000000', objective: ' Vérifier le rendez-vous ', confirmed: true }),
    { channel: 'phone', to: '+221770000000', objective: 'Vérifier le rendez-vous', maxMinutes: 5, language: 'fr', record: false });
  assert.throws(() => phoneBrief({ to: '+221770000000', objective: 'Test' }), { status: 422 });
  assert.throws(() => phoneBrief({ to: '770000000', objective: 'Test', confirmed: true }), { status: 422 });
  assert.throws(() => phoneBrief({ to: '+221770000000', objective: '', confirmed: true }), { status: 422 });
  assert.throws(() => phoneBrief({ to: '+221770000000', objective: 'Test', maxMinutes: 60, confirmed: true }), { status: 422 });
  assert.throws(() => phoneBrief({ to: '+221770000000', objective: 'Test', confirmed: true, afterHours: true }), { status: 422 });
});

test('live guidance accepts only a bounded text and a boolean mode', () => {
  assert.deepEqual(liveInstruction({ text: ' Demander la surface ', silent: true }), { text: 'Demander la surface', silent: true });
  assert.deepEqual(liveInstruction({ text: 'Merci' }), { text: 'Merci', silent: false });
  for (const body of [null, {}, { text: 'x'.repeat(1001) }, { text: 'Test', silent: 'true' }, { text: 'Test', callId: 'other' }]) {
    assert.throws(() => liveInstruction(body), { status: 422 });
  }
});
