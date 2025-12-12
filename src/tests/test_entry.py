from apt_source.source import AptSourceEntry
from tests.providers import AptSourceEntryProvider
from faker import Faker
import pytest
import sys

ITER_COUNT = 100


def test_parse_valid_repo():
    f = Faker()
    f.add_provider(AptSourceEntryProvider)

    for i in range(ITER_COUNT):
        expected_object = f.apt_repo()
        expected_object.enabled = i % 2 == 0

        got_object = AptSourceEntry.from_string(expected_object.to_string())
        assert got_object.__dict__ == expected_object.__dict__


@pytest.mark.parametrize(
    "generator",
    [
        "apt_repo_invalid_bad_type",
        "apt_repo_invalid_bad_sign",
        "apt_repo_invalid_missing_url",
        "apt_repo_invalid_missing_components",
        "apt_repo_invalid_missing_protocol",
        "apt_repo_invalid_broken_protocol",
        "apt_repo_invalid_broken_brackets",
    ],
)
def test_parse_invalid_repo(generator):
    f = Faker()
    f.add_provider(AptSourceEntryProvider)

    for _ in range(ITER_COUNT):
        invalid_string = getattr(f, generator)()

        try:
            with pytest.raises(Exception):
                AptSourceEntry.from_string(invalid_string)
        except:
            print(f"Input: {invalid_string}", file=sys.stderr)
            raise
