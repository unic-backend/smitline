// Local only. Never send the SIM number to the server or initiate calls without confirmation.
export function senegalDialUri(input) {
  if (typeof input !== 'string') throw new TypeError('Numéro invalide.');
  const number = input.trim().replace(/[ .()-]/g, '');
  const local = number.startsWith('+221') ? number.slice(4)
    : number.startsWith('00221') ? number.slice(5) : number;
  if (!/^[1-9][0-9]{8}$/.test(local)) {
    throw new Error('Saisissez un numéro sénégalais à 9 chiffres, avec +221 si nécessaire.');
  }
  return 'tel:+221' + local;
}
