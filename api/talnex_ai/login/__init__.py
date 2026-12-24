"""The login ladder: ways to get into a tested site without breaking past its security (guest or demo
access, a test login, a sign-up with our own inbox or phone)."""

from dataclasses import dataclass
import secrets
import string

# Reserved for examples (RFC 2606): no real inbox exists there, so a sign-up never emails a real person.
TEST_EMAIL_DOMAIN = "example.com"
_HIDDEN = "••••••••"
# What the model types in place of the password; only the browser step swaps in the real one.
PASSWORD_PLACEHOLDER = "TALNEX_TEST_PASSWORD"


@dataclass(frozen=True)
class TestAccount:
    """A throwaway account the tester creates on a site that needs one. It lives only in memory for one
    test: it is never saved in our database (AGENTS.md 5.6), and its password is hidden in the chat."""

    username: str
    email: str
    password: str

    def way_in(self) -> str:
        return (f"If the site needs an account, sign in with email {self.email} (username {self.username}) and "
                f"password {PASSWORD_PLACEHOLDER} (type that word exactly into password and confirm-password boxes: "
                "it is swapped for the real password as it is typed). If that account does not exist yet in this browser, first create it "
                "with exactly these details, then sign in. Tick a required terms box if there is one. Use only this "
                "test account; never any other login. If there is a guest or demo option, that is fine too.")

    def secrets(self) -> dict[str, str]:
        return {PASSWORD_PLACEHOLDER: self.password}

    def hide(self, text):
        """The same text with the password blanked out, so it never reaches the chat or the database."""
        return text.replace(self.password, _HIDDEN) if isinstance(text, str) else text


def new_test_account() -> TestAccount:
    tag = "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(8))
    # At least 12 characters with upper and lower case, a digit and a symbol: passes common password rules.
    password = "Tn" + secrets.token_hex(6) + "!7a"
    return TestAccount(username=f"talnextest{tag}", email=f"talnex.test.{tag}@{TEST_EMAIL_DOMAIN}", password=password)
