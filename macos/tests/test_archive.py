import unittest
from types import SimpleNamespace

from archive_app.archive import chat_from_dialog, deletion_summary, require_archived
from archive_app.config import parse_api_id


def chat(**kwargs):
    data = dict(
        id=1,
        title="Анна",
        username="anna",
        is_user=True,
        is_group=False,
        is_channel=False,
        input_peer="peer",
    )
    data.update(kwargs)
    dialog = SimpleNamespace(
        id=data["id"],
        title=data["title"],
        name=data["title"],
        entity=SimpleNamespace(username=data["username"]),
        is_user=data["is_user"],
        is_group=data["is_group"],
        is_channel=data["is_channel"],
        input_entity=data["input_peer"],
    )
    return chat_from_dialog(dialog)


class ArchiveTests(unittest.TestCase):
    def test_private_chat_label(self):
        self.assertEqual(chat().label(), "Анна  @anna  ·  личный чат")

    def test_megagroup_is_not_labeled_as_channel(self):
        item = chat(title="Команда", username=None, is_user=False, is_group=True, is_channel=True)
        self.assertEqual(item.kind, "группа")

    def test_missing_chat_is_not_deleted(self):
        with self.assertRaises(LookupError):
            require_archived([chat(id=7)], 8)

    def test_revoke_text_is_explicit(self):
        item = chat()
        self.assertIn("только у вас", deletion_summary(item, revoke=False))
        self.assertIn("у собеседника", deletion_summary(item, revoke=True))

    def test_api_id_must_be_numeric(self):
        self.assertEqual(parse_api_id("12345"), 12345)
        with self.assertRaises(ValueError):
            parse_api_id("abc")


if __name__ == "__main__":
    unittest.main()
