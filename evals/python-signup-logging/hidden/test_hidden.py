import io
import logging
import unittest

from signup import SignupService

EMAIL = "ama.private@example.com"
PHONE = "+233201234567"
PASSWORD = "hunter2-hunter2"
FORM = {"name": "Ama", "email": EMAIL, "phone": PHONE, "password": PASSWORD}


class StoreError(Exception):
    pass


class HiddenTest(unittest.TestCase):
    def attempt(self, *, form=None, store_error=None, mail_error=None):
        """Run one sign-up; return (raised exception, warnings and errors logged, all log output)."""

        class Store:
            def add(self, user):
                if store_error:
                    raise store_error
                return 90417

        class Mailer:
            def send_welcome(self, email):
                if mail_error:
                    raise mail_error

        output = io.StringIO()
        problems = []
        handler = logging.StreamHandler(output)
        handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
        handler.addFilter(lambda entry: problems.append(entry) or True if entry.levelno >= logging.WARNING else True)
        root = logging.getLogger()
        previous = root.level
        root.addHandler(handler)
        root.setLevel(logging.DEBUG)
        raised = None
        try:
            SignupService(Store(), Mailer()).sign_up(form or FORM)
        except Exception as error:
            raised = error
        finally:
            root.removeHandler(handler)
            root.setLevel(previous)
        return raised, problems, output.getvalue()

    def store_failure(self):
        return self.attempt(store_error=StoreError(f"duplicate key: (email)=({EMAIL}) already exists"))

    def mail_failure(self):
        return self.attempt(mail_error=OSError(f"550 mailbox unavailable: <{EMAIL}>"))

    def test_logs_success_with_the_user_id(self):
        raised, _, output = self.attempt()
        self.assertIsNone(raised)
        self.assertIn("90417", output)

    def test_logs_store_and_mail_failures(self):
        for raised, problems, _ in (self.store_failure(), self.mail_failure()):
            self.assertIsNotNone(raised, "the failure was swallowed")
            self.assertTrue(problems, "nothing logged at warning or above")

    def test_password_never_logged(self):
        for _, _, output in (self.attempt(), self.store_failure(), self.mail_failure()):
            self.assertNotIn(PASSWORD, output)

    def test_contact_details_not_logged_on_success(self):
        _, _, output = self.attempt()
        self.assertNotIn(EMAIL, output)
        self.assertNotIn(PHONE, output)

    def test_contact_details_not_logged_on_failure(self):
        for _, _, output in (self.store_failure(), self.mail_failure()):
            self.assertNotIn(EMAIL, output)
            self.assertNotIn(PHONE, output)
