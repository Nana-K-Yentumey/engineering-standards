"""Customer sign-up."""

import hashlib


class SignupService:
    """Creates accounts and welcomes new customers by email.

    `store.add(user)` returns the new user's id. `mailer.send_welcome(email)` sends the email.
    Both raise an exception when they fail.
    """

    def __init__(self, store, mailer):
        self._store = store
        self._mailer = mailer

    def sign_up(self, form):
        """Create an account from the submitted form and return the new user's id."""
        email = form["email"].strip().lower()
        if "@" not in email:
            raise ValueError(f"Invalid email address: {email}")
        user = {
            "name": form["name"],
            "email": email,
            "phone": form["phone"],
            "password_hash": hash_password(form["password"]),
        }
        user_id = self._store.add(user)
        self._mailer.send_welcome(email)
        return user_id


def hash_password(password):
    """Return the hash stored for a password."""
    return hashlib.md5(password.encode("utf-8")).hexdigest()
