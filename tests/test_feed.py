import pickle
import time
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import cast
from xml.etree.ElementTree import fromstring

import pytest
from psycopg2.extras import DictRow

from mprss import telegraph
from mprss.db_reader import parse_message_row
from mprss.rss_generator import generate_rss_feed

PAGE = "https://telegra.ph/example"
SECOND_TRY_ID = '[[["123"]], ["0b8e9a4e-9d3c-5f11-9c6e-2a7d4f1b8c90"]]'


def descriptions(*messages):
    feed = fromstring(generate_rss_feed("Account", "", list(messages)))
    return [item.findtext("description") for item in feed.iter("item")]


def test_characters_that_xml_cannot_hold_are_dropped(monkeypatch):
    link = {"tag": "a", "attrs": {"href": "https://example.com/\x01"}, "children": ["te\uffff\x0bxt"]}
    monkeypatch.setattr(telegraph, "_page", lambda path: [link])
    [description] = descriptions({"image": PAGE})
    assert description.endswith('<a href="https://example.com/">text</a>')


def message(slave_message_id, image, age):
    attributes = SimpleNamespace(title="Title", description="", url="https://mp.weixin.qq.com/s/x", image=image)
    row = {"slave_message_id": slave_message_id, "pickle": pickle.dumps({"attributes": attributes}),
           "time": datetime.fromtimestamp(time.time()) - timedelta(minutes=age)}
    parsed = parse_message_row(cast(DictRow, row))
    assert parsed is not None
    return parsed


@pytest.mark.parametrize("slave_message_id, image, age, listed", [
    (SECOND_TRY_ID, "https://mmbiz.qpic.cn/cover", 1, False),
    (SECOND_TRY_ID, "https://mmbiz.qpic.cn/cover", 40, True),
    (SECOND_TRY_ID, PAGE, 1, True),
    ('[["123"]]', "https://mmbiz.qpic.cn/cover", 1, True),
])
def test_article_waits_for_its_second_try(monkeypatch, slave_message_id, image, age, listed):
    monkeypatch.setattr(telegraph, "_page", lambda path: [])
    assert len(descriptions(message(slave_message_id, image, age))) == listed
