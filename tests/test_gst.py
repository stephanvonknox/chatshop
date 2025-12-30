import json
import os
import unittest


class GstApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Import the Flask app after ensuring we run inside repo context
        from backend.app import app
        cls.app = app
        cls.client = app.test_client()

    def test_get_gst_default(self):
        resp = self.client.get('/api/gst')
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn('gst_rate', data)
        self.assertIsInstance(data['gst_rate'], (int, float))

    def test_set_and_get_gst(self):
        resp = self.client.put('/api/admin/gst', json={'gst_rate': 5})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data.get('success'))
        self.assertAlmostEqual(float(data.get('gst_rate')), 5.0)

        resp2 = self.client.get('/api/gst')
        self.assertEqual(resp2.status_code, 200)
        data2 = resp2.get_json()
        self.assertAlmostEqual(float(data2.get('gst_rate')), 5.0)

    def test_gst_validation(self):
        resp = self.client.put('/api/admin/gst', json={'gst_rate': -1})
        self.assertEqual(resp.status_code, 400)

        resp = self.client.put('/api/admin/gst', json={'gst_rate': 101})
        self.assertEqual(resp.status_code, 400)

        resp = self.client.put('/api/admin/gst', json={'gst_rate': 'abc'})
        self.assertEqual(resp.status_code, 400)


class GstMathTests(unittest.TestCase):
    def calc_total(self, subtotal, discount, gst_rate):
        pre_tax = max(0.0, float(subtotal) - float(discount))
        gst_amount = pre_tax * (float(gst_rate) / 100.0) if gst_rate > 0 else 0.0
        return pre_tax, gst_amount, pre_tax + gst_amount

    def test_math(self):
        pre_tax, gst, total = self.calc_total(100, 10, 5)
        self.assertAlmostEqual(pre_tax, 90.0)
        self.assertAlmostEqual(gst, 4.5)
        self.assertAlmostEqual(total, 94.5)

        pre_tax, gst, total = self.calc_total(100, 200, 18)
        self.assertAlmostEqual(pre_tax, 0.0)
        self.assertAlmostEqual(gst, 0.0)
        self.assertAlmostEqual(total, 0.0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
