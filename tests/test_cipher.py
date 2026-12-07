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

    def test_ragged_grid_without_padding(self) -> None:
        encrypted = transform("HELLOTHERE", "CODE", padding=None)
        decrypted = transform(encrypted["result"], "CODE", operation="decrypt", padding=None)
        self.assertEqual(decrypted["result"], "HELLOTHERE")
        self.assertEqual(encrypted["padding_added"], 0)

    def test_all_character_mode_keeps_spaces_in_the_grid(self) -> None:
        encrypted = transform("MEET AT 9", "KEY", text_mode="all", padding=None)
        decrypted = transform(encrypted["result"], "KEY", operation="decrypt", text_mode="all", padding=None)
        self.assertEqual(decrypted["result"], "MEET AT 9")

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
            transform(keyword["result"], "ZEBRAS", operation="decrypt", padding=None, column_order="alphabetical")["result"],
            "THISISAMESSAGE",
        )


if __name__ == "__main__":
    unittest.main()

