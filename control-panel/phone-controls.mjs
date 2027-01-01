// Validation for the local phone console. The daemon still enforces call policy and ownership.
const fail = (message) => { throw Object.assign(new Error(message), { status: 422 }); };

function object(body, fields) {
  if (!body || typeof body !== 'object' || Array.isArray(body)) fail('Demande invalide.');
  if (Object.keys(body).some((key) => !fields.includes(key))) fail('Champ non autorisé.');
}
function text(value, max, label) {
  if (typeof value !== 'string' || !value.trim() || value.trim().length > max) {
    fail(`${label} : entre 1 et ${max} caractères.`);
  }
  return value.trim();
}

export function phoneBrief(body) {
  object(body, ['to', 'objective', 'maxMinutes', 'confirmed']);
  if (body.confirmed !== true) fail('Confirmez que le destinataire attend cet appel ou y a consenti.');
  const to = text(body.to, 16, 'Numéro');
  if (!/^\+[1-9][0-9]{7,14}$/.test(to)) fail('Utilisez un numéro international, par exemple +221 suivi des 9 chiffres.');
  const objective = text(body.objective, 1000, 'Objectif');
  const maxMinutes = body.maxMinutes ?? 5;
  if (![3, 5, 10, 15].includes(maxMinutes)) fail('Durée maximale invalide.');
  return { channel: 'phone', to, objective, maxMinutes, language: 'fr', record: false };
}

export function liveInstruction(body) {
  object(body, ['text', 'silent']);
  if (body.silent !== undefined && typeof body.silent !== 'boolean') fail('Mode de consigne invalide.');
  return { text: text(body.text, 1000, 'Consigne'), silent: body.silent ?? false };
}
