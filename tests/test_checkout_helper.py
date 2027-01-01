import unittest

from tzero.checkout_helper import check_payment_amount, get_chain_guidance


class CheckoutHelperTests(unittest.TestCase):
    def test_chain_guidance_for_base_and_ethereum(self):
        base = get_chain_guidance("base")
        self.assertEqual(base["assets"], ["USDC"])
        self.assertFalse(base["allow_native_eth"])

        eth = get_chain_guidance("ethereum")
        self.assertIn("ETH", eth["assets"])
        self.assertTrue(eth["allow_native_eth"])

    def test_unsupported_chain_raises(self):
        with self.assertRaises(ValueError):
            get_chain_guidance("unknown-chain")

    def test_payment_amount_tiers_and_shortfall(self):
        self.assertEqual(check_payment_amount(80.0)["plan"], "5m")
        self.assertEqual(check_payment_amount(39.0)["plan"], "2m")
        self.assertEqual(check_payment_amount(19.5)["plan"], "1m")

        low = check_payment_amount(10.0)
        self.assertFalse(low["ok"])
        self.assertEqual(low["shortfall_usd"], 9.4)
