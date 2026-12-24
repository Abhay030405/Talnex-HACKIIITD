from talnex_ai.login import PASSWORD_PLACEHOLDER, new_test_account
from talnex_ai.testing.runner.actions import Click, Fill, with_secrets


def test_the_model_only_ever_sees_the_placeholder():
    account = new_test_account()
    words = account.way_in()
    assert account.password not in words and PASSWORD_PLACEHOLDER in words and account.email in words
    assert account.email.endswith("@example.com")  # a reserved domain: no real inbox gets mail


def test_the_password_meets_common_rules_and_is_new_each_time():
    a, b = new_test_account(), new_test_account()
    assert a.password != b.password and a.email != b.email
    pw = a.password
    assert len(pw) >= 12 and any(c.isdigit() for c in pw) and any(not c.isalnum() for c in pw)
    assert any(c.isupper() for c in pw) and any(c.islower() for c in pw)


def test_the_real_password_is_typed_only_into_the_field():
    account = new_test_account()
    target = {"kind": "label", "name": "Password"}
    fill = Fill(type="fill", target=target, value=PASSWORD_PLACEHOLDER)
    typed = with_secrets(fill, account.secrets())
    assert typed.value == account.password and fill.value == PASSWORD_PLACEHOLDER
    click = Click(type="click", target=target)
    assert with_secrets(click, account.secrets()) is click


def test_the_password_is_hidden_in_chat_text():
    account = new_test_account()
    assert account.password not in account.hide(f"Typed {account.password} into Password")
    assert account.hide(None) is None


def test_the_planner_is_told_each_test_starts_without_an_account():
    from talnex_ai.llm.prompts.test_planner import SYSTEM
    assert "new, empty browser" in SYSTEM and "create the account, sign out, then sign in" in SYSTEM


def test_a_sign_in_plan_may_sign_out_on_the_way_but_not_add_private_page_checks():
    from talnex_ai.testing.scope import extra_requirement
    steps = "Create the account. You are signed out and back on the welcome page. You are signed in."
    assert extra_requirement("Sign in with an existing account", steps) is None
    assert extra_requirement("Sign in with an existing account", steps + " Private pages stay blocked.")
    assert extra_requirement("Users can add notes", steps) == "private pages are blocked"
