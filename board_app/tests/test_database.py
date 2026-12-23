import unittest

from guobao_eyes.fruitdb import FruitDatabase


class FruitDatabaseTest(unittest.TestCase):
    def test_targets_and_aliases(self):
        db = FruitDatabase()
        self.assertEqual(set(db.targets), {"pineapple", "green_apple", "orange"})
        self.assertEqual(db.from_model_class("pineapple").display_name, "菠萝")
        self.assertEqual(db.from_model_class("apple").display_name, "苹果")
        self.assertEqual(db.from_model_class("orange").legacy_class, 2)

    def test_all_voice_files_are_declared(self):
        db = FruitDatabase()
        for key in db.targets:
            item = db.get(key)
            self.assertIsNotNone(item.voice_file, key)
            self.assertEqual(item.voice_file.suffix.lower(), ".wav")


if __name__ == "__main__":
    unittest.main()

