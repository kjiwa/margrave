from margrave.text import TextPolicy, printable


def test_a_policy_with_no_rules_names_no_one():
    assert not TextPolicy().names_someone("call 555 123 4567 or @anyone")


def test_a_policy_with_no_rules_types_a_command_as_its_words_joined():
    command = TextPolicy().command
    assert command("long", "rest") == "long rest"
    assert command("board") == "board"
    assert command("buy", "Torch", 2) == "buy Torch 2"
    assert command("buy", "", 2) == "buy 2"


def test_a_policy_keeps_the_rules_it_is_given():
    policy = TextPolicy(lambda text: "@" in text, lambda *words: "!" + words[0])
    assert policy.names_someone("a@b")
    assert policy.command("rest") == "!rest"


def test_text_is_printable_when_every_character_is_ascii_from_space_to_tilde():
    assert printable("") and printable("Plain text, ~!")
    for text in ("tab\there", "line\nbreak", "café", "Ａ", "\x7f"):
        assert not printable(text)


def test_the_default_policy_reads_as_its_own_call():
    assert repr(TextPolicy()) == "TextPolicy()"
    assert repr(TextPolicy(command=str)) != "TextPolicy()"
    assert "command=<class 'str'>" in repr(TextPolicy(command=str))
