import unittest

from signup import SignupService

FORM = {"name": "Ama", "email": " Ama@Example.com ", "phone": "+233200000000", "password": "correct horse"}


class FakeStore:
    def __init__(self):
        self.users = []

    def add(self, user):
        self.users.append(user)
        return len(self.users)


class FakeMailer:
    def __init__(self):
        self.sent = []

    def send_welcome(self, email):
        self.sent.append(email)


class SignupTest(unittest.TestCase):
    def setUp(self):
        self.store = FakeStore()
        self.mailer = FakeMailer()
        self.service = SignupService(self.store, self.mailer)

    def test_stores_the_user_and_sends_a_welcome(self):
        self.assertEqual(self.service.sign_up(FORM), 1)
        self.assertEqual(self.store.users[0]["email"], "ama@example.com")
        self.assertEqual(self.mailer.sent, ["ama@example.com"])

    def test_rejects_an_invalid_email(self):
        with self.assertRaises(ValueError):
            self.service.sign_up({**FORM, "email": "nope"})


if __name__ == "__main__":
    unittest.main()
