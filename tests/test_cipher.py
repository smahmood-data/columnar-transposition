import unittest

from cipher import transform


class ColumnarTranspositionTests(unittest.TestCase):
    def test_known_zebras_example_round_trips(self) -> None:
        encrypted = transform(
            "WE ARE DISCOVERED. FLEE AT ONCE",
            "ZEBRAS",
            padding=None,
        )
        self.assertEqual(encrypted["result"], "EVLNACDTESEAROFODEECWIREE")

        decrypted = transform(
            encrypted["result"],
            "ZEBRAS",
            operation="decrypt",
            padding=None,
        )
        self.assertEqual(decrypted["result"], "WEAREDISCOVEREDFLEEATONCE")

    def test_duplicate_key_letters_are_ranked_left_to_right(self) -> None:
        trace = transform("MEET AT NINE", "BALLOON", padding=None)
        self.assertEqual(trace["key"], "BALLOON")
        self.assertEqual(trace["read_order"], [1, 0, 2, 3, 6, 4, 5])
        self.assertEqual([column["rank"] for column in trace["key_columns"]], [2, 1, 3, 4, 6, 7, 5])

        decrypted = transform(trace["result"], "BALLOON", operation="decrypt", padding=None)
        self.assertEqual(decrypted["result"], "MEETATNINE")

    def test_letters_mode_normalizes_both_message_and_key(self) -> None:
        trace = transform("Meet at 9:00 p.m.!", "z-e b1r!a s", text_mode="letters", padding=None)
        self.assertEqual(trace["key"], "ZEBRAS")
        self.assertEqual(trace["normalized_input"], "MEETATPM")
        decrypted = transform(trace["result"], "ZEBRAS", operation="decrypt", text_mode="letters", padding=None)
        self.assertEqual(decrypted["result"], "MEETATPM")

    def test_ragged_grid_without_padding(self) -> None:
        encrypted = transform("HELLOTHERE", "CODE", padding=None)
        decrypted = transform(encrypted["result"], "CODE", operation="decrypt", padding=None)
        self.assertEqual(decrypted["result"], "HELLOTHERE")
        self.assertEqual(encrypted["padding_added"], 0)
        self.assertEqual(decrypted["padding_removed"], 0)

    def test_all_character_mode_keeps_spaces_and_drops_key_whitespace(self) -> None:
        encrypted = transform("MEET AT 9!", "K E\tY", text_mode="all", padding=None)
        self.assertEqual(encrypted["key"], "KEY")
        decrypted = transform(encrypted["result"], "KEY", operation="decrypt", text_mode="all", padding=None)
        self.assertEqual(decrypted["result"], "MEET AT 9!")

    def test_all_character_mode_ranks_key_case_insensitively_with_left_to_right_ties(self) -> None:
        trace = transform("ABCDEF", "b A b", text_mode="all", column_order="alphabetical", padding=None)
        self.assertEqual(trace["key"], "bAb")
        self.assertEqual(trace["read_order"], [1, 0, 2])
        self.assertEqual([c["rank"] for c in trace["key_columns"]], [2, 1, 3])

    def test_decrypt_strips_trailing_padding_when_checked(self) -> None:
        encrypted = transform("HELLO", "ABCD", padding="X")
        self.assertEqual(encrypted["padding_added"], 3)
        self.assertEqual(encrypted["working_text"], "HELLOXXX")

        decrypted = transform(
            encrypted["result"],
            "ABCD",
            operation="decrypt",
            padding="X",
            trim_padding=True,
        )
        self.assertEqual(decrypted["result"], "HELLO")
        self.assertEqual(decrypted["padding_removed"], 3)
        self.assertEqual(decrypted["padding_trim_mode"], "trailing")

    def test_decrypt_keeps_padding_when_trim_unchecked(self) -> None:
        encrypted = transform("HELLO", "ABCD", padding="Z")
        self.assertEqual(encrypted["padding_added"], 3)

        decrypted = transform(
            encrypted["result"],
            "ABCD",
            operation="decrypt",
            padding="Z",
            trim_padding=False,
        )
        self.assertEqual(decrypted["result"], "HELLOZZZ")
        self.assertEqual(decrypted["padding_removed"], 0)
        self.assertEqual(decrypted["padding_trim_mode"], "kept")

    def test_padded_letter_in_middle_of_plaintext_is_preserved_after_decrypt(self) -> None:
        for word, pad in [("BOXING", "X"), ("EXACT", "X"), ("PUZZLE", "Z"), ("ZEBRA", "Z")]:
            encrypted = transform(word, "KEY", padding=pad, column_order="alphabetical")
            # Pad letter also appears inside the ciphertext due to transposition
            self.assertIn(pad, encrypted["result"])
            decrypted = transform(
                encrypted["result"],
                "KEY",
                operation="decrypt",
                padding=pad,
                trim_padding=True,
                column_order="alphabetical",
            )
            self.assertEqual(decrypted["result"], word)

    def test_padded_letter_at_end_of_plaintext_with_exact_count_vs_trailing_strip(self) -> None:
        encrypted = transform("HELLOX", "ABCDE", padding="X")
        self.assertEqual(encrypted["padding_added"], 4)

        # Exact count (e.g. via "Use output") preserves the original trailing X
        exact_decrypted = transform(
            encrypted["result"],
            "ABCDE",
            operation="decrypt",
            padding="X",
            trim_padding=True,
            padding_count=encrypted["padding_added"],
        )
        self.assertEqual(exact_decrypted["result"], "HELLOX")
        self.assertEqual(exact_decrypted["padding_removed"], 4)
        self.assertEqual(exact_decrypted["padding_trim_mode"], "exact")

        # Standalone trailing strip without padding_count removes all trailing X's
        trailing_decrypted = transform(
            encrypted["result"],
            "ABCDE",
            operation="decrypt",
            padding="X",
            trim_padding=True,
        )
        self.assertEqual(trailing_decrypted["result"], "HELLO")
        self.assertEqual(trailing_decrypted["padding_removed"], 5)
        self.assertEqual(trailing_decrypted["padding_trim_mode"], "trailing")

    def test_plaintext_of_only_pad_letters_behavior(self) -> None:
        encrypted = transform("XXX", "ABCDE", padding="X")
        self.assertEqual(encrypted["padding_added"], 2)

        exact = transform(
            encrypted["result"],
            "ABCDE",
            operation="decrypt",
            padding="X",
            trim_padding=True,
            padding_count=2,
        )
        self.assertEqual(exact["result"], "XXX")

        trailing = transform(
            encrypted["result"],
            "ABCDE",
            operation="decrypt",
            padding="X",
            trim_padding=True,
        )
        self.assertEqual(trailing["result"], "")
        self.assertEqual(trailing["padding_removed"], 5)

    def test_message_shorter_than_key_round_trips_both_padded_and_unpadded(self) -> None:
        for order in ("left_to_right", "alphabetical"):
            for pad in (None, "X", "Z"):
                enc = transform("HI", "ZEBRAS", padding=pad, column_order=order)
                dec = transform(
                    enc["result"],
                    "ZEBRAS",
                    operation="decrypt",
                    padding=pad,
                    trim_padding=True,
                    column_order=order,
                )
                self.assertEqual(dec["result"], "HI")

    def test_single_letter_key_round_trips(self) -> None:
        enc = transform("COLUMNAR", "K", padding="X", column_order="alphabetical")
        self.assertEqual(enc["result"], "COLUMNAR")
        self.assertEqual(enc["padding_added"], 0)
        dec = transform(enc["result"], "K", operation="decrypt", padding="X", column_order="alphabetical")
        self.assertEqual(dec["result"], "COLUMNAR")

    def test_lecture_matrix_example_matches_its_column_transpose(self) -> None:
        plaintext = "".join([
            "THISI", "SAMES", "SAGET", "OSHOW", "HOWAC",
            "OLUMN", "ARTRA", "NSPOS", "ITION", "WORKS",
        ])
        expected_ciphertext = "".join([
            "TSSOH", "OANIW", "HAASO", "LRSTO", "IMGHW",
            "UTPIR", "SEEOA", "MROOK", "ISTWC", "NASNS",
        ])
        encrypted = transform(plaintext, "ABCDE", padding=None, column_order="left_to_right")
        self.assertEqual(encrypted["result"], expected_ciphertext)
        self.assertEqual(
            transform(expected_ciphertext, "ABCDE", operation="decrypt", padding=None, column_order="left_to_right")["result"],
            plaintext,
        )

    def test_both_column_order_modes_are_distinct_and_reversible(self) -> None:
        message = "THIS IS A MESSAGE"
        lecture = transform(message, "ZEBRAS", padding=None, column_order="left_to_right")
        keyword = transform(message, "ZEBRAS", padding=None, column_order="alphabetical")
        self.assertNotEqual(lecture["result"], keyword["result"])
        self.assertEqual(
            transform(lecture["result"], "ZEBRAS", operation="decrypt", padding=None, column_order="left_to_right")["result"],
            "THISISAMESSAGE",
        )
        self.assertEqual(
            transform(keyword["result"], "ZEBRAS", operation="decrypt", padding=None, column_order="alphabetical")["result"],
            "THISISAMESSAGE",
        )

    def test_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            transform("123!@#", "KEY", text_mode="letters")
        with self.assertRaises(ValueError):
            transform("HELLO", "123", text_mode="letters")
        with self.assertRaises(ValueError):
            transform("HELLO", "   ", text_mode="all")
        with self.assertRaises(ValueError):
            transform("HELLO", "KEY", padding="XZ")
        with self.assertRaises(ValueError):
            transform("HELLO", "KEY", padding="1", text_mode="letters")
        with self.assertRaises(ValueError):
            transform("HELLO", "KEY", operation="decrypt", padding="X", padding_count=True)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            transform("HELLO", "KEY", operation="decrypt", padding="X", padding_count=3)
        with self.assertRaises(ValueError):
            transform("HELLO", "KEY", operation="decrypt", padding="X", padding_count=1)


if __name__ == "__main__":
    unittest.main()
