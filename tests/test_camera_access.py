import unittest

from flask import Flask

from services.camera_access import is_private_or_loopback


class CameraAccessTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)

    def allows(self, address):
        with self.app.test_request_context('/', environ_base={'REMOTE_ADDR': address}):
            return is_private_or_loopback(address)

    def test_loopback_and_private_lan_addresses_are_allowed(self):
        self.assertTrue(self.allows('127.0.0.1'))
        self.assertTrue(self.allows('10.84.194.169'))
        self.assertTrue(self.allows('192.168.1.20'))
        self.assertTrue(self.allows('::1'))

    def test_public_addresses_are_rejected(self):
        self.assertFalse(self.allows('8.8.8.8'))
        self.assertFalse(self.allows('2001:4860:4860::8888'))


if __name__ == '__main__':
    unittest.main()
