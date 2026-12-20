"""Tests for the Outlook reader against a stand-in Outlook. Run: python -I -m unittest discover tools/outlook-mcp"""

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import outlook_mcp as om  # noqa: E402


class Com:
    """A stand-in COM object: records every call and every change."""

    __com_fake__ = True
    log: list = []

    def __init__(self, **fields):
        for key, value in fields.items():
            object.__setattr__(self, key, value)

    def __setattr__(self, name, value):
        Com.log.append(("set", name))
        object.__setattr__(self, name, value)

    # Every call that would change Outlook, so a test can see it was never made.
    def Send(self):
        Com.log.append(("call", "Send"))

    def Delete(self):
        Com.log.append(("call", "Delete"))

    def Move(self, folder):
        Com.log.append(("call", "Move"))


class Collection(Com):
    def __init__(self, items):
        super().__init__(_items=list(items), _at=0)

    @property
    def Count(self):
        return len(self._items)

    def Item(self, index):
        return self._items[index - 1]

    def Sort(self, key, descending=False):
        field = key.strip("[]")
        self._items.sort(key=lambda item: getattr(item, field), reverse=descending)

    def GetFirst(self):
        object.__setattr__(self, "_at", 0)
        return self.GetNext()

    def GetNext(self):
        if self._at >= len(self._items):
            return None
        item = self._items[self._at]
        object.__setattr__(self, "_at", self._at + 1)
        return item


class Attachment(Com):
    def SaveAsFile(self, path):
        with open(path, "w") as handle:
            handle.write(self.content)


def mail(entry, subject, sender, received, body, attachments=(), unread=False, topic=None):
    return Com(
        EntryID=entry, Class=43, Subject=subject, SenderName=sender,
        SenderEmailAddress=f"{sender.split()[0].lower()}@vendor.test", SenderEmailType="SMTP",
        ReceivedTime=received, SentOn=received, Body=body, UnRead=unread, Importance=1,
        Categories="", ConversationTopic=topic or subject,
        Recipients=Collection([Com(Type=1, Name="Me", Address="me@rsgt.test")]),
        Attachments=Collection([Attachment(FileName=name, Size=10, content=f"bytes of {name}") for name in attachments]),
    )


class Folder(Com):
    pass


def outlook(save_dir=None):
    now = datetime.now()
    inbox = Folder(Name="Inbox", StoreID="S1", UnReadItemCount=1, Folders=Collection([]))
    sent = Folder(Name="Sent Items", StoreID="S1", UnReadItemCount=0, Folders=Collection([]))
    calendar = Folder(Name="Calendar", StoreID="S1", Folders=Collection([]))
    items = [
        mail("E1", "Invoice 4471", "Vendor Ltd", now - timedelta(days=1), "Please pay invoice 4471.", ["inv-4471.pdf"], unread=True),
        mail("E2", "Crane spares", "Port Engineering", now - timedelta(days=3), "Spares list attached.", ["spares.xlsx"]),
        mail("E3", "Old invoice", "Vendor Ltd", now - timedelta(days=40), "Invoice 1200."),
    ]
    for item in items:
        object.__setattr__(item, "Parent", inbox)
    inbox_items = Collection(items)
    object.__setattr__(inbox, "Items", inbox_items)
    reply = mail("E4", "RE: Invoice 4471", "Me", now - timedelta(hours=5), "Paid.", topic="Invoice 4471")
    object.__setattr__(reply, "Parent", sent)
    object.__setattr__(sent, "Items", Collection([reply]))
    start = now.replace(hour=9, minute=0, second=0, microsecond=0)
    events = [
        Com(EntryID="C1", Subject="Crane inspection", Start=start + timedelta(days=1), End=start + timedelta(days=1, hours=1),
            Location="Berth 3", Organizer="Me", AllDayEvent=False, IsRecurring=False, Body="Bring checklist",
            RequiredAttendees="Team", OptionalAttendees="", Categories="", Parent=calendar),
        Com(EntryID="C2", Subject="Far away", Start=start + timedelta(days=30), End=start + timedelta(days=30, hours=1),
            Location="", Organizer="Me", AllDayEvent=False, IsRecurring=False, Parent=calendar),
    ]
    object.__setattr__(calendar, "Items", Collection(events))
    store = Folder(Name="me@rsgt.test", Folders=Collection([inbox, sent]))
    object.__setattr__(inbox, "Parent", store)
    every = {item.EntryID: item for item in items + [reply] + events}

    class Namespace(Com):
        def GetDefaultFolder(self, number):
            return {6: inbox, 5: sent, 9: calendar}[number]

        def GetItemFromID(self, entry, store=None):
            return every[entry]

    return om.Outlook(Namespace(Folders=Collection([store])), save_dir)


def call(server, name, args=None):
    reply = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args or {}}})
    result = reply["result"]
    text = result["content"][0]["text"]
    return (json.loads(text) if not result.get("isError") else text), result.get("isError", False)


class ReaderTest(unittest.TestCase):
    def setUp(self):
        Com.log = []
        self.folder = tempfile.mkdtemp()
        self.server = om.Server(lambda: outlook(self.folder))

    def tearDown(self):
        writes = [entry for entry in Com.log if entry[0] == "call" or (entry[0] == "set" and entry[1] != "IncludeRecurrences")]
        self.assertEqual(writes, [], "the reader changed Outlook")

    def test_offers_read_tools_only(self):
        reply = self.server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = [tool["name"] for tool in reply["result"]["tools"]]
        self.assertEqual(names, ["list_folders", "list_mail", "search_mail", "read_mail", "read_thread", "save_attachment", "list_events", "read_event"])
        for word in ("send", "reply", "forward", "delete", "move", "flag", "mark"):
            self.assertFalse(any(word in name for name in names), word)
        _, error = call(self.server, "send_mail", {"to": "x"})
        self.assertTrue(error)

    def test_lists_and_searches_mail(self):
        listed, _ = call(self.server, "list_mail", {"limit": 5})
        self.assertEqual([m["subject"] for m in listed["mail"]], ["Invoice 4471", "Crane spares", "Old invoice"])
        self.assertEqual(listed["mail"][0]["id"], "S1|E1")
        recent, _ = call(self.server, "list_mail", {"days": 7, "unread_only": True})
        self.assertEqual([m["subject"] for m in recent["mail"]], ["Invoice 4471"])
        found, _ = call(self.server, "search_mail", {"query": "invoice", "days": 30})
        self.assertEqual([m["subject"] for m in found["mail"]], ["Invoice 4471"])
        by_file, _ = call(self.server, "search_mail", {"query": "spares.xlsx"})
        self.assertEqual([m["subject"] for m in by_file["mail"]], ["Crane spares"])
        by_sender, _ = call(self.server, "search_mail", {"from": "vendor ltd"})
        self.assertEqual(len(by_sender["mail"]), 2)

    def test_reads_a_mail_and_its_thread(self):
        read, _ = call(self.server, "read_mail", {"id": "S1|E1"})
        self.assertEqual(read["from"], "Vendor Ltd <vendor@vendor.test>")
        self.assertEqual(read["to"], ["Me <me@rsgt.test>"])
        self.assertEqual(read["attachments"], [{"index": 1, "name": "inv-4471.pdf", "size": 10}])
        self.assertTrue(read["unread"])  # reading it leaves it unread
        thread, _ = call(self.server, "read_thread", {"id": "S1|E1"})
        self.assertEqual([m["subject"] for m in thread["mail"]], ["Invoice 4471", "RE: Invoice 4471"])

    def test_saves_an_attachment_into_the_chat_folder_only(self):
        saved, _ = call(self.server, "save_attachment", {"id": "S1|E1", "index": 1})
        self.assertEqual(saved, {"saved": "attachments/inv-4471.pdf"})
        with open(os.path.join(self.folder, "attachments", "inv-4471.pdf")) as handle:
            self.assertEqual(handle.read(), "bytes of inv-4471.pdf")
        again, _ = call(self.server, "save_attachment", {"id": "S1|E1", "index": 1})
        self.assertEqual(again, {"saved": "attachments/inv-4471 (2).pdf"})
        text, error = call(self.server, "save_attachment", {"id": "S1|E1", "index": 5})
        self.assertTrue(error)

    def test_reads_the_calendar(self):
        events, _ = call(self.server, "list_events", {"days": 7})
        self.assertEqual([e["subject"] for e in events["events"]], ["Crane inspection"])
        event, _ = call(self.server, "read_event", {"id": events["events"][0]["id"]})
        self.assertEqual(event["location"], "Berth 3")
        self.assertEqual(event["body"], "Bring checklist")

    def test_the_guard_refuses_every_change(self):
        reader = outlook(self.folder)
        item = reader._get("S1|E1")
        for name in ("Send", "Delete", "Move", "Reply", "Forward", "Save", "Display"):
            with self.assertRaises(om.Refused):
                getattr(item, name)
        with self.assertRaises(om.Refused):
            item.UnRead = False
        with self.assertRaises(om.Refused):
            item.Subject = "changed"
        with self.assertRaises(om.Refused):
            item.SaveAsFile  # only an attachment saves a copy
        with self.assertRaises(om.Refused):
            reader.ns.CreateItem(0)


if __name__ == "__main__":
    unittest.main()
