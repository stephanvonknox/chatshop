import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))


class ShippingSettingsApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app import app, db, User
        from conftest import login_as_admin
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        cls.app = app
        cls.client = app.test_client()
        with app.app_context():
            db.drop_all()
            db.create_all()
            login_as_admin(cls.client, db, User)

    def test_get_shipping_settings_default(self):
        resp = self.client.get('/api/shipping-settings')
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn('regions', data)
        self.assertIn('costs', data)
        self.assertIsInstance(data['regions'], list)
        self.assertIsInstance(data['costs'], dict)

    def test_set_and_get_shipping_settings(self):
        payload = {
            'regions': ['Karnataka', 'Delhi'],
            'costs': {
                '250': 40,
                '500': 60.5,
                '750': 80
            }
        }

        resp = self.client.put('/api/admin/shipping-settings', json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data.get('success'))
        self.assertEqual(data.get('regions'), payload['regions'])
        self.assertIn('250', data.get('costs', {}))

        resp2 = self.client.get('/api/shipping-settings')
        self.assertEqual(resp2.status_code, 200)
        data2 = resp2.get_json()
        self.assertEqual(data2.get('regions'), payload['regions'])
        self.assertIn('500', data2.get('costs', {}))

    def test_shipping_settings_validation(self):
        resp = self.client.put('/api/admin/shipping-settings', json={'regions': 'Delhi', 'costs': {}})
        self.assertEqual(resp.status_code, 400)

        resp = self.client.put('/api/admin/shipping-settings', json={'regions': [], 'costs': []})
        self.assertEqual(resp.status_code, 400)

        resp = self.client.put('/api/admin/shipping-settings', json={'regions': [], 'costs': {'251': 10}})
        self.assertEqual(resp.status_code, 400)

        resp = self.client.put('/api/admin/shipping-settings', json={'regions': [], 'costs': {'250': -1}})
        self.assertEqual(resp.status_code, 400)

        resp = self.client.put('/api/admin/shipping-settings', json={'regions': [], 'costs': {'5250': 10}})
        self.assertEqual(resp.status_code, 400)


if __name__ == '__main__':
    unittest.main(verbosity=2)
