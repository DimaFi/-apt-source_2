from apt_source.sources import Entry
from tests.providers.sources.entry import Provider
from faker import Faker
import pytest
import sys

ITER_COUNT = 100


def test_parse_valid_repo():
    f = Faker()
    f.add_provider(Provider)

    for i in range(ITER_COUNT):
        expected_object = f.valid()
        expected_object.enabled = i % 2 == 0

        got_object = Entry.from_string(expected_object.to_string())
        assert got_object.__dict__ == expected_object.__dict__


@pytest.mark.parametrize(
    "generator",
    [
        "invalid_bad_type",
        "invalid_bad_sign",
        "invalid_missing_url",
        "invalid_missing_components",
        "invalid_missing_protocol",
        "invalid_broken_protocol",
        "invalid_broken_brackets",
    ],
)
def test_parse_invalid_repo(generator):
    f = Faker()
    f.add_provider(Provider)

    for _ in range(ITER_COUNT):
        invalid_string = getattr(f, generator)()

        try:
            with pytest.raises(Exception):
                Entry.from_string(invalid_string)
        except:
            print(f"Input: {invalid_string}", file=sys.stderr)
            raise
