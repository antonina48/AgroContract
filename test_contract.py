import unittest
from copy import deepcopy
from contract import Engine, Wallet
from scenarios import scenario, EXPECTED, base_case, our_trap, open_data

class ContractTests(unittest.TestCase):
    def test_five_mandatory(self):
        for n,expected in EXPECTED.items():
            with self.subTest(scenario=n):
                r=Engine().evaluate(scenario(n)); amount=30_000_000 if n=="1" else 0
                self.assertEqual(r["outcome"],expected)
                self.assertEqual(r["transferred_kopecks"],amount)
                self.assertEqual(r["wallet_after"],{"insurer":200_000_000-amount,"farmer":amount})
                self.assertEqual(r["states"][:3],["POLICY_ACTIVE","EVENT_REPORTED","CHECKING"])
                self.assertEqual(r["state"],r["states"][-1])
    def test_repeated_payment(self):
        engine=Engine(); c=scenario(1); first=engine.evaluate(c); second=engine.evaluate(c)
        self.assertTrue(second["already_paid"]); self.assertEqual(second["transferred_kopecks"],0)
        self.assertEqual(first["wallet_after"],second["wallet_after"])
    def test_waiting_retry(self):
        engine=Engine(); c=scenario(4); self.assertEqual(engine.evaluate(c)["state"],"WAITING_DATA")
        c["evidence"][3]["status"]="verified"; r=engine.evaluate(c)
        self.assertEqual(r["outcome"],"PAY_ADVANCE"); self.assertEqual(r["states"][-3:],["WAITING_DATA","CHECKING","ADVANCE_PAID"])
    def test_manual_retry(self):
        engine=Engine(); c=scenario(5); self.assertEqual(engine.evaluate(c)["state"],"MANUAL_REVIEW")
        c["evidence"][-1]["status"]="unverified";r=engine.evaluate(c)
        self.assertEqual(r["outcome"],"PAY_ADVANCE"); self.assertEqual(r["states"][-3:],["MANUAL_REVIEW","CHECKING","ADVANCE_PAID"])
    def test_own_trap(self):
        self.assertEqual(Engine().evaluate(our_trap())["outcome"],"NO_PAY")
    def test_duplicate_primary_source(self):
        c=base_case()
        for x in c["evidence"]: x["primary_source_id"]="COMMON"
        r=Engine().evaluate(c); self.assertEqual(r["independent_count"],1); self.assertEqual(r["outcome"],"NOT_ENOUGH_DATA")
    def test_independent_org_method(self):
        for key in ("issuer","method"):
            c=base_case()
            for x in c["evidence"]: x[key]="COMMON"
            self.assertEqual(Engine().evaluate(c)["outcome"],"NOT_ENOUGH_DATA")
    def test_old_image_or_report(self):
        c=base_case();c["evidence"][3]["observed_on"]="2025-08-09"
        self.assertEqual(Engine().evaluate(c)["outcome"],"NOT_ENOUGH_DATA")
    def test_wrong_policy(self):
        c=base_case();c["evidence"][3]["policy_id"]="OTHER"
        self.assertEqual(Engine().evaluate(c)["outcome"],"NOT_ENOUGH_DATA")
    def test_wrong_act(self):
        c=base_case();c["evidence"][0]["act_id"]="OTHER"
        self.assertEqual(Engine().evaluate(c)["outcome"],"NOT_ENOUGH_DATA")
    def test_invalid_input(self):
        for value in (None, {}, {"policy":[],"event":{},"evidence":[]}, {"policy":{},"event":{},"evidence":[]}):
            self.assertEqual(Engine().evaluate(value)["outcome"],"NOT_ENOUGH_DATA")
        c=base_case();c["policy"]["start_date"]="2026-02-31"
        self.assertEqual(Engine().evaluate(c)["outcome"],"NOT_ENOUGH_DATA")
    def test_missing_sources(self):
        c=base_case();c["evidence"]=[]
        self.assertEqual(Engine().evaluate(c)["outcome"],"NOT_ENOUGH_DATA")
    def test_insufficient_funds(self):
        r=Engine(Wallet(insurer=1)).evaluate(base_case());self.assertEqual(r["outcome"],"MANUAL_REVIEW");self.assertEqual(r["transferred_kopecks"],0)
    def test_no_coverage(self):
        c=base_case();c["policy"]["covered_chs"]=False
        self.assertEqual(Engine().evaluate(c)["outcome"],"NO_PAY")
    def test_open_data(self):
        r=Engine().evaluate(open_data(),mode="open");self.assertEqual(r["outcome"],"NOT_ENOUGH_DATA");self.assertEqual(r["transferred_kopecks"],0)
        self.assertEqual(Engine().evaluate(base_case(),mode="open")["outcome"],"NOT_ENOUGH_DATA")
    def test_satellite_only(self):
        c=base_case();c["evidence"].pop(3);c["evidence"][-1].update(status="verified",conclusion="supports")
        self.assertEqual(Engine().evaluate(c)["outcome"],"NOT_ENOUGH_DATA")
    def test_duplicate_ids(self):
        c=base_case();c["evidence"].append(deepcopy(c["evidence"][0]))
        self.assertEqual(Engine().evaluate(c)["outcome"],"NOT_ENOUGH_DATA")

if __name__=="__main__": unittest.main(verbosity=2)
