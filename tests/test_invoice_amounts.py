import unittest
import uuid


class InvoiceAmountsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app import app, db
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        cls.app = app
        cls.client = app.test_client()
        with app.app_context():
            db.drop_all()
            db.create_all()

    def test_cod_order_persists_gst_and_shipping(self):
        order_id = f"CODTEST_INVOICE_{uuid.uuid4().hex[:12].upper()}"
        payload = {
            'amount': 123.45,
            'email': 'test@example.com',
            'user_id': 'guest_test',
            'order_id': order_id,
            'payment_method': 'COD',
            'order_details': {
                'subtotal': 100.00,
                'discount': 0.00,
                'gst_rate': 5,
                'gst_amount': 4.76,
                'shipping_fee': 18.00,
                'total': 118.00,
                'shipping': {
                    'name': 'Test User',
                    'address': 'Street 1',
                    'city': 'Chennai',
                    'state': 'Tamil Nadu',
                    'zip': '600001',
                    'phone': '9999999999'
                },
                'items': []
            }
        }

        resp = self.client.post('/api/payment/initiate', json=payload)
        self.assertIn(resp.status_code, (200, 201))

        resp2 = self.client.get(f'/api/orders/{order_id}')
        self.assertEqual(resp2.status_code, 200)
        data = resp2.get_json()
        order = data.get('order') or {}

        self.assertAlmostEqual(float(order.get('tax_amount') or 0), 4.76, places=2)
        self.assertAlmostEqual(float(order.get('shipping_amount') or 0), 18.00, places=2)
        self.assertEqual((order.get('shipping_address') or {}).get('state'), 'Tamil Nadu')


if __name__ == '__main__':
    unittest.main(verbosity=2)
