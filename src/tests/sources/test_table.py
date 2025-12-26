from tests.providers.sources.table import Provider as TextProvider
from tests.providers.sources.entry import Provider as EntryProvider

from apt_source.api.sources import Table
from faker import Faker
import pytest


@pytest.fixture
def faker_sources():
    fake = Faker()
    fake.add_provider(TextProvider)
    return fake


@pytest.fixture
def fake():
    fake = Faker()
    fake.add_provider(EntryProvider)
    return fake.valid()


def test_dumps_preserves_entries(faker_sources):
    text = faker_sources.text_content()
    table = Table()
    table.loads(text)

    dumped = table.dumps()

    new_table = Table()
    new_table.loads(dumped)

    assert table.list_all().keys() == new_table.list_all().keys()


def test_remove_entry(faker_sources):
    text = faker_sources.text_with_at_least_one_valid()
    table = Table()
    table.loads(text)
    ids = list(table.list_all().keys())
    assert ids
    target_id = Faker().random_element(ids)
    table.remove(target_id)
    assert target_id not in table.list_all()


def test_add_entry(faker_sources, fake):
    text = faker_sources.text_content()
    table = Table()
    table.loads(text)
    table.add(fake)
    dumped = table.dumps()
    assert fake.to_string() in dumped


def test_get_entry(faker_sources):
    text = faker_sources.text_with_at_least_one_valid()
    table = Table()
    table.loads(text)
    ids = list(table.list_all().keys())
    assert ids
    target_id = Faker().random_element(ids)
    assert table.get(target_id) is not None
    assert table.get("unknown") is None
