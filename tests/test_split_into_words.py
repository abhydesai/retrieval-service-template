"""Rule 1: how a text is split into words."""

from retrieval_service.split_into_words import split_into_words


def test_a_text_is_lower_cased_and_split_on_every_other_character() -> None:
    words = split_into_words("Mid-Century desk, 2_drawer (Oak/Walnut)")

    assert words == ["mid", "century", "desk", "2", "drawer", "oak", "walnut"]


def test_a_decimal_number_stays_one_word() -> None:
    assert split_into_words("72.5 in. wide, v2") == ["72.5", "in", "wide", "v2"]


def test_a_mark_that_stands_for_a_number_but_is_no_digit_separates_words() -> None:
    assert split_into_words("12½-inch café №5") == ["12", "inch", "café", "5"]


def test_a_text_with_no_letter_or_digit_has_no_words() -> None:
    assert split_into_words(" -- ! ") == []
