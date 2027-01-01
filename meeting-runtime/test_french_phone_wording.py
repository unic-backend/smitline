"""French voice copy: a brief, honest identification without a separate repeated announcement."""
import unittest
from call_brief import CallBrief, disclosure_line
from phone_prompts import (opening_cue, voice_instructions, discloses, ai_reminder,
                           disclosure_reminder, voicemail_disclosure, goodbye_cue)

class FrenchPhoneWordingTests(unittest.TestCase):
    def setUp(self):
        self.brief = CallBrief(channel='phone', to='+221770000000', on_behalf_of='UniC Plaquiste',
                               objective='Confirmer une visite', language='fr-SN')

    def test_inbound_opening(self):
        greeting = 'Bonjour, vous êtes avec UniC Plaquiste, son assistant vocal automatisé. Comment puis-je vous aider ?'
        for text in (opening_cue(self.brief, inbound=True), voice_instructions(self.brief, inbound=True)):
            self.assertIn(greeting, text)
            self.assertNotIn('assistant IA', text)
        self.assertTrue(discloses(greeting, 'UniC Plaquiste'))

    def test_outbound_identification(self):
        self.assertEqual(disclosure_line(self.brief), 'Je suis son assistant vocal automatisé')
        self.assertTrue(discloses('UniC Plaquiste. Je suis son assistant vocal automatisé.', 'UniC Plaquiste'))
        self.assertFalse(discloses('Bonjour, vous êtes avec UniC Plaquiste.', 'UniC Plaquiste'))
        self.assertIn('do not repeat it unless asked', voice_instructions(self.brief))

    def test_reminders_and_goodbye(self):
        for text in (ai_reminder(self.brief), disclosure_reminder(self.brief),
                     voicemail_disclosure(self.brief), goodbye_cue(self.brief, 'Au revoir.', disclosed=False)):
            self.assertIn('assistant vocal automatisé', text)
            self.assertNotIn('assistant IA', text)
        self.assertEqual(goodbye_cue(self.brief, 'Au revoir.', disclosed=True), 'Au revoir.')

    def test_recording_notice_preserved(self):
        self.assertIn('call is recorded', opening_cue(self.brief, inbound=True, recording=True))

if __name__ == '__main__':
    unittest.main()
