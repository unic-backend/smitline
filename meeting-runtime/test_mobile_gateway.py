import unittest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from mobile_gateway import config, register_mobile, safe_status
from unic_profile import fingerprint, merge_public_profile, validated

TOKEN = 'test_' + 'a'*43
ORIGIN = 'https://phone.example.com'
ENV = {'SMITLINE_MOBILE_TOKEN': TOKEN, 'SMITLINE_MOBILE_ORIGIN': ORIGIN}
AUTH = {'Authorization': 'Bearer ' + TOKEN, 'Origin': ORIGIN}
CALL = 'call-0123456789abcdef'
MEETING = 'call-fedcba9876543210'
PUBLIC = {'version': 1, 'company': 'UniC Plaquiste', 'specialty': 'Cloisons sèches',
          'website': 'https://www.unicplaquiste.com/'}

class Hooks:
    def __init__(self):
        self.data = {'version': 1, 'about': 'Information existante', 'style': 'Naturel'}
    def profile(self, owner):
        assert owner == 'local'
        return self.data
    def save_profile(self, owner, profile):
        assert owner == 'local'
        self.data = profile

class Service:
    def __init__(self):
        self.hooks = Hooks()
        self.actions = []
        self.records = {CALL: {'id': CALL, 'channel': 'phone', 'status': 'in_progress',
                              'direction': 'outbound', 'brief': {'to': '+221770000000',
                               'objective': 'Confirmer le chantier', 'context': 'PRIVATE'},
                              'providerToken': 'SECRET'},
                        MEETING: {'id': MEETING, 'channel': 'meeting', 'status': 'in_progress'}}
    def list(self, *, owner, limit):
        assert owner == 'local'
        return list(self.records.values())
    def get(self, call_id, *, owner):
        assert owner == 'local'
        return self.records[call_id]
    def events(self, call_id):
        return [{'type': 'call.transcript', 'data': {'speaker': 'agent', 'text': 'Bonjour', 'secret': 'hidden'}},
                {'type': 'call.internal', 'data': {'secret': 'hidden'}}]
    async def create(self, brief):
        self.actions.append(('create', brief))
        return self.records[CALL]
    async def instruct(self, call_id, text, *, owner, silent):
        self.actions.append(('instruction', call_id, text, owner, silent))
        return {'delivered': True}
    async def transfer(self, call_id, *, owner):
        self.actions.append(('transfer', call_id, owner))
        return {'ringing': True}
    async def end(self, call_id, *, owner):
        self.actions.append(('end', call_id, owner))
        return {}

class MobileTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.env = dict(ENV, TWILIO_AUTH_TOKEN='private_token', TWILIO_ACCOUNT_SID='private_sid')
        self.service = Service()
        self.app = web.Application()
        self.assertTrue(register_mobile(self.app, self.service, lambda: self.env,
                                        profile_fetch=lambda: dict(PUBLIC)))
        self.client = TestClient(TestServer(self.app))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()

    async def test_authentication_privacy_and_disable(self):
        page = await self.client.get('/mobile/')
        self.assertEqual(page.status, 200)
        self.assertIn('UniC IA Téléphone', await page.text())
        self.assertNotIn(TOKEN, await page.text())
        self.assertIn("frame-ancestors 'none'", page.headers['Content-Security-Policy'])
        self.assertEqual((await self.client.get('/mobile/api/calls')).status, 401)
        self.assertEqual((await self.client.get('/mobile/api/status', headers={'Authorization':'Bearer wrong'})).status, 401)
        r = await self.client.get('/mobile/api/status', headers=AUTH)
        self.assertEqual(r.status, 200)
        self.assertNotIn('private_token', await r.text())
        self.assertEqual(r.headers['Cache-Control'], 'no-store')
        r = await self.client.get('/mobile/api/calls', headers=AUTH)
        self.assertEqual([c['id'] for c in (await r.json())['calls']], [CALL])
        self.assertNotIn('SECRET', await r.text())
        r = await self.client.get('/mobile/api/calls/'+CALL, headers=AUTH)
        self.assertNotIn('PRIVATE', await r.text())
        self.assertEqual((await r.json())['transcript'], [{'speaker':'agent','text':'Bonjour'}])
        self.assertEqual((await self.client.get('/mobile/api/calls/'+MEETING, headers=AUTH)).status, 404)
        self.env['SMITLINE_REQUIRE_OWNER'] = '1'
        self.assertEqual((await self.client.get('/mobile/api/status', headers=AUTH)).status, 404)

    async def test_dial_and_actions_require_token_origin_and_confirmation(self):
        body = {'to': '+221770000000', 'objective': 'Test', 'confirmed': True}
        self.assertEqual((await self.client.post('/mobile/api/calls', json=body)).status, 401)
        self.assertEqual((await self.client.post('/mobile/api/calls', json=body,
                         headers={**AUTH, 'Origin': 'https://evil.example'})).status, 403)
        self.assertEqual((await self.client.post('/mobile/api/calls', json={**body, 'confirmed': False}, headers=AUTH)).status, 422)
        self.assertEqual((await self.client.post('/mobile/api/calls', json={**body, 'afterHours': True}, headers=AUTH)).status, 422)
        self.assertEqual(self.service.actions, [])
        self.assertEqual((await self.client.post('/mobile/api/calls', json=body, headers=AUTH)).status, 201)
        self.assertEqual(self.service.actions[0][1]['language'], 'fr')
        route = '/mobile/api/calls/'+CALL
        self.assertEqual((await self.client.post(route+'/transfer', json={}, headers=AUTH)).status, 422)
        self.assertEqual((await self.client.post(route+'/transfer', json={'confirmed':True}, headers=AUTH)).status, 200)
        self.assertEqual((await self.client.post(route+'/instructions', json={'text':'Demander la surface'}, headers=AUTH)).status, 200)
        self.assertEqual((await self.client.post(route+'/end', json={'confirmed':True}, headers=AUTH)).status, 200)
        self.assertEqual([a[0] for a in self.service.actions], ['create','transfer','instruction','end'])

    async def test_android_sim_blocks_cloud_even_with_credentials(self):
        self.env.update(SMITLINE_PHONE_TRANSPORT='android-sim', SMITLINE_ACCEPT_INBOUND='1')
        r = await self.client.get('/mobile/api/status', headers=AUTH)
        data = await r.json()
        self.assertEqual(data['transport'], 'android-sim')
        self.assertFalse(data['simAudioAvailable'])
        self.assertFalse(data['inboundEnabled'])
        r = await self.client.get('/mobile/sim-dial.mjs')
        self.assertEqual(r.status, 200)
        self.assertIn('senegalDialUri', await r.text())
        r = await self.client.post('/mobile/api/calls', json={'to': '+221770000000', 'objective': 'Test', 'confirmed': True}, headers=AUTH)
        self.assertEqual(r.status, 409)
        self.assertEqual(self.service.actions, [])

    async def test_profile_preview_and_confirm(self):
        r = await self.client.get('/mobile/api/profile', headers=AUTH)
        data = await r.json()
        self.assertEqual(data['profile'], PUBLIC)
        self.assertEqual((await self.client.post('/mobile/api/profile', json={'confirmed':True,'fingerprint':'old'}, headers=AUTH)).status,409)
        self.assertEqual(self.service.hooks.data['about'], 'Information existante')
        self.assertEqual((await self.client.post('/mobile/api/profile', json={'confirmed':True,'fingerprint':data['fingerprint']},headers=AUTH)).status,200)
        self.assertIn('Cloisons sèches', self.service.hooks.data['about'])
        self.assertIn('Information existante', self.service.hooks.data['about'])
        self.assertEqual(self.service.hooks.data['style'], 'Naturel')

class LocalTests(unittest.TestCase):
    def test_disabled_by_default_and_https_required(self):
        self.assertIsNone(config({}))
        self.assertIsNone(config({**ENV, 'SMITLINE_MOBILE_ORIGIN':'http://example.com'}))
        self.assertIsNone(config({**ENV, 'SMITLINE_MOBILE_TOKEN':'short'}))
        self.assertIsNone(config({**ENV, 'SMITLINE_CALL_HOOKS':'custom:factory'}))
        app = web.Application()
        self.assertFalse(register_mobile(app, Service(), lambda: {}))
        self.assertEqual(len(list(app.router.routes())), 0)

    def test_provider_and_public_profile(self):
        self.assertFalse(safe_status({})['providerCredentialsPresent'])
        self.assertTrue(safe_status({'TWILIO_ACCOUNT_SID':'sid','TWILIO_AUTH_TOKEN':'token'})['providerCredentialsPresent'])
        self.assertRaises(ValueError, validated, {**PUBLIC, 'clients': []})
        self.assertRaises(ValueError, validated, {**PUBLIC, 'website': 'https://evil.example/'})
        data = merge_public_profile({'about':'Existing','style':'Safe'}, PUBLIC)
        updated = merge_public_profile(data, {**PUBLIC, 'specialty':'Faux plafonds'})
        self.assertEqual(updated['style'], 'Safe')
        self.assertIn('Existing', updated['about'])
        self.assertNotIn('Cloisons sèches', updated['about'])
        self.assertIn('Faux plafonds', updated['about'])
        self.assertEqual(updated['about'].count('[UNIC PUBLIC PROFILE]'), 1)

if __name__ == '__main__':
    unittest.main()
