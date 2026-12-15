def test_persona_camp_lines_are_sentence_case_without_exclamations(persona):
    assert persona.activity_lines("west_marches", "camp")
    for line in persona.activity_lines("west_marches", "camp"):
        assert line[0].isupper()
        assert "!" not in line
