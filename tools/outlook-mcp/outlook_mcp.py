"""
OpenDuet's Outlook reader: an MCP server (stdio, one JSON message per line)
that reads Outlook classic on this Windows computer through its COM interface.

It only reads. It has no tool that sends, replies, forwards, moves, deletes,
flags, categorises or marks anything, and every Outlook object it touches is
wrapped in ReadOnly, which refuses those calls and any property change, so a
mistake here cannot write to the mailbox either. The one thing it saves is a
copy of an attachment, into the chat's own folder (OPENDUET_CHAT_FOLDER).

Claude Code asks the person before each call (OpenDuet's permission card).
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timedelta
from typing import Any, Callable

PROTOCOL = "2025-06-18"
BODY_CHARS = 30_000
LIST_LIMIT = 50
SCAN_LIMIT = 5_000

# Outlook's default folder numbers (OlDefaultFolders).
DEFAULT_FOLDERS = {
    "inbox": 6,
    "sent": 5,
    "sent items": 5,
    "drafts": 16,
    "deleted": 3,
    "deleted items": 3,
    "outbox": 4,
    "junk": 23,
    "junk email": 23,
    "calendar": 9,
}
CALENDAR = 9

# Calls that would change the mailbox, open a window, or send. ReadOnly refuses them all.
BLOCKED = {
    "Send", "Save", "SaveAs", "Delete", "Move", "Copy", "CopyTo", "MoveTo",
    "Reply", "ReplyAll", "Forward", "Respond", "Display", "Close", "PrintOut",
    "ClearConversationIndex", "MarkAsTask", "ClearTaskFlag", "AddBusinessCard",
    "ShowCategoriesDialog", "Add", "Remove", "Execute", "Empty", "CreateItem",
    "CreateItemFromTemplate", "GetInspector", "Activate", "Logoff", "Quit",
    "SetAsDefault", "Upload", "ForwardAsVcal", "ForwardAsICal", "Import",
    "AddStore", "AddStoreEx", "RemoveStore", "Restore", "SendAndReceive",
    "ClearRecurrencePattern", "GetRecurrencePattern_Write", "Dial",
}
# Saving a copy of an attachment to disk is the one write, and it goes to the chat's folder only.
ALLOWED_ON_ATTACHMENT = {"SaveAsFile"}
# How one list of items is read (with recurring meetings expanded): a setting of that list in
# this program's memory, never of the calendar.
ALLOWED_SETTINGS = {"IncludeRecurrences"}


class Refused(Exception):
    pass


def _is_com(value: Any) -> bool:
    return hasattr(value, "_oleobj_") or getattr(value, "__com_fake__", False)


class ReadOnly:
    """An Outlook object through which nothing can be changed."""

    __slots__ = ("_target", "_attachment")

    def __init__(self, target: Any, attachment: bool = False):
        object.__setattr__(self, "_target", target)
        object.__setattr__(self, "_attachment", attachment)

    def __getattr__(self, name: str) -> Any:
        if name in BLOCKED or (name in ALLOWED_ON_ATTACHMENT and not self._attachment):
            raise Refused(f"{name} would change Outlook; this reader only reads.")
        value = getattr(self._target, name)
        if callable(value) and not _is_com(value):
            def call(*args: Any, **kwargs: Any) -> Any:
                return wrap(value(*args, **kwargs), name == "Attachments" or self._attachment and name == "Item")
            return call
        return wrap(value, name == "Attachments")

    def __setattr__(self, name: str, value: Any) -> None:
        if name in ALLOWED_SETTINGS:
            setattr(self._target, name, value)
            return
        raise Refused(f"Setting {name} would change Outlook; this reader only reads.")

    def __delattr__(self, name: str) -> None:
        raise Refused("This reader only reads.")

    def unwrap(self) -> Any:
        return self._target


def wrap(value: Any, attachment: bool = False) -> Any:
    return ReadOnly(value, attachment) if _is_com(value) else value


# --------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------


def _text(value: Any, limit: int = 2_000) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r\n", "\n").strip()
    return text if len(text) <= limit else text[:limit] + "…"


def _when(value: Any) -> str:
    if value is None:
        return ""
    try:
        return value.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(value)


def _naive(value: Any) -> datetime | None:
    try:
        return datetime(value.year, value.month, value.day, value.hour, value.minute)
    except Exception:
        return None


def _since(days: Any) -> datetime | None:
    try:
        days = float(days)
    except (TypeError, ValueError):
        return None
    return datetime.now() - timedelta(days=days) if days > 0 else None


def _limit(value: Any, default: int = 20) -> int:
    try:
        return max(1, min(LIST_LIMIT, int(value)))
    except (TypeError, ValueError):
        return default


def _items(collection: Any):
    """A collection's items, by index (works through ReadOnly)."""
    count = collection.Count
    for index in range(1, count + 1):
        yield collection.Item(index)


class Outlook:
    """The person's Outlook, read only."""

    def __init__(self, namespace: Any, save_dir: str | None):
        self.ns = wrap(namespace)
        self.save_dir = save_dir

    # ---- ids ----

    @staticmethod
    def _id(item: Any) -> str:
        store = ""
        try:
            store = item.Parent.StoreID
        except Exception:
            pass
        return f"{store}|{item.EntryID}" if store else item.EntryID

    def _get(self, item_id: str) -> Any:
        if not isinstance(item_id, str) or not item_id:
            raise ValueError("Give the id a list or search returned.")
        store, _, entry = item_id.rpartition("|")
        return self.ns.GetItemFromID(entry, store) if store else self.ns.GetItemFromID(entry)

    # ---- folders ----

    def _folder(self, name: Any) -> Any:
        text = str(name or "Inbox").strip()
        number = DEFAULT_FOLDERS.get(text.lower())
        if number is not None:
            return self.ns.GetDefaultFolder(number)
        # A path such as "Inbox/Vendors" or "Mailbox - Me/Projects/RSGT".
        parts = [part for part in re.split(r"[\\/]", text) if part]
        roots = list(_items(self.ns.Folders))
        start = DEFAULT_FOLDERS.get(parts[0].lower()) if parts else None
        current = self.ns.GetDefaultFolder(start) if start is not None else None
        if current is None:
            current = next((root for root in roots if root.Name.lower() == parts[0].lower()), None)
        if current is None:
            # A top folder of the default mailbox.
            inbox = self.ns.GetDefaultFolder(6)
            current = next(
                (f for f in _items(inbox.Parent.Folders) if f.Name.lower() == parts[0].lower()),
                None,
            )
        if current is None:
            raise ValueError(f"No folder named {parts[0]!r}. Use list_folders to see them.")
        for part in parts[1:]:
            current = next((f for f in _items(current.Folders) if f.Name.lower() == part.lower()), None)
            if current is None:
                raise ValueError(f"No folder named {part!r} there. Use list_folders to see them.")
        return current

    def list_folders(self, args: dict) -> dict:
        depth = max(1, min(4, int(args.get("depth") or 2)))
        out: list[dict] = []

        def walk(folder: Any, path: str, level: int) -> None:
            for child in _items(folder.Folders):
                child_path = f"{path}/{child.Name}"
                entry = {"path": child_path.lstrip("/")}
                try:
                    entry["items"] = child.Items.Count
                    entry["unread"] = child.UnReadItemCount
                except Exception:
                    pass
                out.append(entry)
                if level < depth and len(out) < 500:
                    walk(child, child_path, level + 1)

        for store in _items(self.ns.Folders):
            out.append({"path": store.Name, "mailbox": True})
            walk(store, store.Name, 1)
        return {"folders": out[:500]}

    # ---- mail ----

    def _summary(self, item: Any) -> dict:
        entry = {"id": self._id(item), "subject": _text(getattr(item, "Subject", ""), 300)}
        try:
            entry["from"] = _text(item.SenderName, 200)
            entry["received"] = _when(item.ReceivedTime)
            entry["unread"] = bool(item.UnRead)
            entry["attachments"] = item.Attachments.Count
            entry["preview"] = _text(item.Body, 200).replace("\n", " ")
        except Exception:
            pass
        return entry

    def _scan(self, folder: Any, args: dict, matches: Callable[[Any], bool] | None = None) -> list[dict]:
        limit = _limit(args.get("limit"))
        since = _since(args.get("days"))
        items = folder.Items
        items.Sort("[ReceivedTime]", True)
        found: list[dict] = []
        item = items.GetFirst()
        scanned = 0
        while item is not None and len(found) < limit and scanned < SCAN_LIMIT:
            scanned += 1
            if getattr(item, "Class", 43) == 43:  # a mail; meeting notices and reports are left out
                received = _naive(item.ReceivedTime)
                if since and received and received < since:
                    break
                if (not args.get("unread_only") or item.UnRead) and (matches is None or matches(item)):
                    found.append(self._summary(item))
            item = items.GetNext()
        return found

    def list_mail(self, args: dict) -> dict:
        folder = self._folder(args.get("folder"))
        return {"folder": folder.Name, "mail": self._scan(folder, args)}

    def search_mail(self, args: dict) -> dict:
        words = [w.lower() for w in str(args.get("query") or "").split() if w]
        sender = str(args.get("from") or "").lower().strip()
        if not words and not sender:
            raise ValueError("Give words to search for, or a sender.")

        def matches(item: Any) -> bool:
            if sender:
                who = f"{item.SenderName} {getattr(item, 'SenderEmailAddress', '')}".lower()
                if sender not in who:
                    return False
            if not words:
                return True
            haystack = f"{item.Subject}\n{item.SenderName}\n{item.Body}".lower()
            names = " ".join(a.FileName for a in _items(item.Attachments)).lower()
            return all(word in haystack or word in names for word in words)

        folders = args.get("folders") or [args.get("folder") or "Inbox"]
        if isinstance(folders, str):
            folders = [folders]
        results: list[dict] = []
        for name in folders[:5]:
            folder = self._folder(name)
            for entry in self._scan(folder, args, matches):
                entry["folder"] = folder.Name
                results.append(entry)
        results.sort(key=lambda entry: entry.get("received", ""), reverse=True)
        return {"mail": results[: _limit(args.get("limit"))]}

    @staticmethod
    def _address(item: Any) -> str:
        try:
            if item.SenderEmailType == "EX":
                user = item.Sender.GetExchangeUser()
                if user is not None:
                    return user.PrimarySmtpAddress
        except Exception:
            pass
        return getattr(item, "SenderEmailAddress", "") or ""

    def read_mail(self, args: dict) -> dict:
        item = self._get(args.get("id"))
        body = _text(item.Body, BODY_CHARS + 1)
        recipients: dict[str, list[str]] = {"to": [], "cc": [], "bcc": []}
        for recipient in _items(item.Recipients):
            kind = {1: "to", 2: "cc", 3: "bcc"}.get(recipient.Type, "to")
            address = getattr(recipient, "Address", "") or ""
            recipients[kind].append(
                f"{recipient.Name} <{address}>" if address and "@" in address else recipient.Name
            )
        return {
            "id": self._id(item),
            "subject": _text(item.Subject, 500),
            "from": f"{item.SenderName} <{self._address(item)}>",
            **{key: value for key, value in recipients.items() if value},
            "received": _when(getattr(item, "ReceivedTime", None)),
            "sent": _when(getattr(item, "SentOn", None)),
            "importance": {0: "low", 1: "normal", 2: "high"}.get(getattr(item, "Importance", 1), "normal"),
            "categories": _text(getattr(item, "Categories", ""), 300),
            "unread": bool(getattr(item, "UnRead", False)),
            "conversation": _text(getattr(item, "ConversationTopic", ""), 300),
            "attachments": [
                {"index": index, "name": attachment.FileName, "size": getattr(attachment, "Size", None)}
                for index, attachment in enumerate(_items(item.Attachments), start=1)
            ],
            "body": body if len(body) <= BODY_CHARS else body[:BODY_CHARS] + "\n[… the rest is cut]",
        }

    def read_thread(self, args: dict) -> dict:
        item = self._get(args.get("id"))
        topic = str(item.ConversationTopic or "")
        limit = _limit(args.get("limit"), 10)
        found: list[dict] = []
        for number in (6, 5):  # Inbox and Sent Items
            folder = self.ns.GetDefaultFolder(number)
            for entry in self._scan(
                folder, {"limit": LIST_LIMIT, "days": args.get("days")},
                lambda other: str(other.ConversationTopic or "") == topic,
            ):
                entry["folder"] = folder.Name
                found.append(entry)
        found.sort(key=lambda entry: entry.get("received", ""))
        return {"conversation": topic, "mail": found[-limit:]}

    def save_attachment(self, args: dict) -> dict:
        if not self.save_dir:
            raise ValueError("There is no chat folder to save into.")
        item = self._get(args.get("id"))
        index = int(args.get("index") or 0)
        attachments = item.Attachments
        if not 1 <= index <= attachments.Count:
            raise ValueError(f"This mail has {attachments.Count} attachment(s); give an index from 1.")
        attachment = attachments.Item(index)
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(attachment.FileName or f"attachment-{index}"))
        name = name.strip(" .") or f"attachment-{index}"
        folder = os.path.join(self.save_dir, "attachments")
        os.makedirs(folder, exist_ok=True)
        target = os.path.join(folder, name)
        stem, ext = os.path.splitext(name)
        counter = 2
        while os.path.exists(target):
            target = os.path.join(folder, f"{stem} ({counter}){ext}")
            counter += 1
        # The real path must stay inside the chat's folder.
        if os.path.commonpath([os.path.realpath(target), os.path.realpath(self.save_dir)]) != os.path.realpath(self.save_dir):
            raise ValueError("That name would save outside the chat's folder.")
        attachment.SaveAsFile(target)
        return {"saved": os.path.relpath(target, self.save_dir).replace(os.sep, "/")}

    # ---- calendar ----

    def _event(self, item: Any, full: bool = False) -> dict:
        entry = {
            "id": self._id(item),
            "subject": _text(item.Subject, 300),
            "start": _when(item.Start),
            "end": _when(item.End),
            "location": _text(getattr(item, "Location", ""), 300),
            "organizer": _text(getattr(item, "Organizer", ""), 200),
            "all_day": bool(getattr(item, "AllDayEvent", False)),
            "recurring": bool(getattr(item, "IsRecurring", False)),
        }
        if full:
            entry["required"] = _text(getattr(item, "RequiredAttendees", ""), 2_000)
            entry["optional"] = _text(getattr(item, "OptionalAttendees", ""), 2_000)
            entry["body"] = _text(getattr(item, "Body", ""), BODY_CHARS)
            entry["categories"] = _text(getattr(item, "Categories", ""), 300)
        return entry

    def list_events(self, args: dict) -> dict:
        start = _day(args.get("start")) or datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        end = _day(args.get("end")) or start + timedelta(days=int(args.get("days") or 7))
        if end <= start:
            end = start + timedelta(days=1)
        items = self.ns.GetDefaultFolder(CALENDAR).Items
        items.Sort("[Start]")
        items.IncludeRecurrences = True  # a view setting of this collection, not the calendar
        found: list[dict] = []
        item = items.GetFirst()
        scanned = 0
        while item is not None and scanned < SCAN_LIMIT and len(found) < LIST_LIMIT:
            scanned += 1
            begins, ends = _naive(item.Start), _naive(item.End)
            if begins and begins >= end:
                break
            if ends and ends > start:
                found.append(self._event(item))
            item = items.GetNext()
        return {"from": _when(start), "to": _when(end), "events": found}

    def read_event(self, args: dict) -> dict:
        return self._event(self._get(args.get("id")), full=True)


def _day(value: Any) -> datetime | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value)[:16], fmt)
        except ValueError:
            continue
    return None


# --------------------------------------------------------------------------
# MCP
# --------------------------------------------------------------------------

_ID = {"type": "string", "description": "The id a list or search returned."}
_DAYS = {"type": "number", "description": "Only the last this many days."}
_LIMIT = {"type": "integer", "minimum": 1, "maximum": LIST_LIMIT}

TOOLS = [
    {
        "name": "list_folders",
        "description": "List the mail folders in Outlook, with item and unread counts.",
        "inputSchema": {"type": "object", "properties": {"depth": {"type": "integer", "minimum": 1, "maximum": 4}}},
    },
    {
        "name": "list_mail",
        "description": "List the newest mail in a folder (Inbox by default), newest first, with ids to read them.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "folder": {"type": "string", "description": "Inbox, Sent Items, or a path like Inbox/Vendors."},
                "limit": _LIMIT,
                "days": _DAYS,
                "unread_only": {"type": "boolean"},
            },
        },
    },
    {
        "name": "search_mail",
        "description": "Find mail whose subject, sender, text or attachment names contain all the words, newest first.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "from": {"type": "string", "description": "Part of the sender's name or address."},
                "folder": {"type": "string"},
                "folders": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
                "days": _DAYS,
                "limit": _LIMIT,
            },
        },
    },
    {
        "name": "read_mail",
        "description": "Read one mail in full: sender, recipients, dates, text and the list of attachments.",
        "inputSchema": {"type": "object", "properties": {"id": _ID}, "required": ["id"]},
    },
    {
        "name": "read_thread",
        "description": "List the mail in the same conversation as this one, from Inbox and Sent Items, oldest first.",
        "inputSchema": {"type": "object", "properties": {"id": _ID, "days": _DAYS, "limit": _LIMIT}, "required": ["id"]},
    },
    {
        "name": "save_attachment",
        "description": "Copy one attachment of a mail into this chat's folder (attachments/), so it can be opened and worked on.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": _ID, "index": {"type": "integer", "minimum": 1}},
            "required": ["id", "index"],
        },
    },
    {
        "name": "list_events",
        "description": "List calendar events between two dates (default: the next 7 days), recurring ones included.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "start": {"type": "string", "description": "YYYY-MM-DD or YYYY-MM-DD HH:MM"},
                "end": {"type": "string"},
                "days": {"type": "integer", "minimum": 1, "maximum": 92},
            },
        },
    },
    {
        "name": "read_event",
        "description": "Read one calendar event in full: attendees, location and notes.",
        "inputSchema": {"type": "object", "properties": {"id": _ID}, "required": ["id"]},
    },
]


def connect(save_dir: str | None) -> Outlook:
    """Outlook as it runs for the person who is signed in to Windows."""
    import pythoncom  # type: ignore
    import win32com.client  # type: ignore

    pythoncom.CoInitialize()
    application = win32com.client.Dispatch("Outlook.Application")
    return Outlook(application.GetNamespace("MAPI"), save_dir)


class Server:
    def __init__(self, open_outlook: Callable[[], Outlook]):
        self._open = open_outlook
        self._outlook: Outlook | None = None

    def outlook(self) -> Outlook:
        if self._outlook is None:
            self._outlook = self._open()
        return self._outlook

    def call(self, name: str, args: dict) -> dict:
        tool = next((tool for tool in TOOLS if tool["name"] == name), None)
        if tool is None:
            return {"content": [{"type": "text", "text": f"No tool named {name}. This reader only reads."}], "isError": True}
        try:
            result = getattr(self.outlook(), name)(args or {})
            return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, indent=1)}]}
        except Refused as error:
            return {"content": [{"type": "text", "text": str(error)}], "isError": True}
        except ImportError:
            return {"content": [{"type": "text", "text": "Outlook can be read only on Windows with Outlook classic installed."}], "isError": True}
        except Exception as error:  # Outlook's own errors reach the model as words
            self._outlook = None if "RPC" in str(error) or "disconnected" in str(error).lower() else self._outlook
            return {"content": [{"type": "text", "text": f"Outlook said: {error}"}], "isError": True}

    def handle(self, message: dict) -> dict | None:
        if "id" not in message or message.get("id") is None:
            return None
        method, params, rid = message.get("method"), message.get("params") or {}, message["id"]
        if method == "initialize":
            return {"jsonrpc": "2.0", "id": rid, "result": {
                "protocolVersion": params.get("protocolVersion") or PROTOCOL,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "outlook", "version": "1.0.0"},
                "instructions": "Reads Outlook classic. It cannot send, reply, move, delete or change anything.",
            }}
        if method == "ping":
            return {"jsonrpc": "2.0", "id": rid, "result": {}}
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
        if method == "tools/call":
            return {"jsonrpc": "2.0", "id": rid, "result": self.call(str(params.get("name")), params.get("arguments") or {})}
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Method not found"}}


def main() -> None:
    save_dir = os.environ.get("OPENDUET_CHAT_FOLDER") or None
    server = Server(lambda: connect(save_dir))
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        reply = server.handle(message)
        if reply is not None:
            out.write(json.dumps(reply, ensure_ascii=False) + "\n")
            out.flush()


if __name__ == "__main__":
    main()
