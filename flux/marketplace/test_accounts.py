import sqlite3
import unittest
import accounts

class AccountsTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.db.execute("PRAGMA foreign_keys=ON")
        accounts.init_verification(self.db)
        self.uid=accounts.register(self.db,"demo@example.invalid","Synthetic-password-123")
    def tearDown(self):
        self.db.close()
    def test_lifecycle(self):
        self.assertIsNone(accounts.login(self.db,"demo@example.invalid","Synthetic-password-123"))
        token=accounts.issue_verification(self.db,self.uid)
        self.assertTrue(accounts.verify_email(self.db,token))
        self.assertFalse(accounts.verify_email(self.db,token))
        self.assertIsNone(accounts.login(self.db,"demo@example.invalid","incorrect"))
        session=accounts.login(self.db,"demo@example.invalid","Synthetic-password-123")
        self.assertEqual(accounts.customer(self.db,session),self.uid)
        accounts.logout(self.db,session)
        self.assertIsNone(accounts.customer(self.db,session))
    def test_expired_verification(self):
        token=accounts.issue_verification(self.db,self.uid)
        self.db.execute("UPDATE customer_verifications SET expires=0")
        self.db.commit()
        self.assertFalse(accounts.verify_email(self.db,token))
    def test_entitlements(self):
        self.db.executemany("INSERT INTO customer_entitlements VALUES(?,?,?,?,?)",[(self.uid,"ACTIVE","test",None,0),(self.uid,"EXPIRED","test",0,0),(self.uid,"REVOKED","test",None,1)])
        self.assertEqual(accounts.entitlements(self.db,self.uid),["ACTIVE"])
    def test_invalid_registration(self):
        with self.assertRaises(ValueError):
            accounts.register(self.db,"invalid","short")
    def test_duplicate_registration(self):
        with self.assertRaises(sqlite3.IntegrityError):
            accounts.register(self.db,"DEMO@example.invalid","Synthetic-password-456")

if __name__=="__main__":
    unittest.main()
