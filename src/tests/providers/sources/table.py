from faker.providers import BaseProvider
import random
import faker
from .entry import Provider as EntryProvider


class Provider(BaseProvider):
    def text_content(
        self,
        *,
        valid_ratio: float = 0.9,
        comment_ratio: float = 0.4,
        min_lines: int = 1,
        max_lines: int = 8,
    ) -> str:
        lines_count = random.randint(min_lines, max_lines)
        lines = []

        entry_faker = faker.Faker()
        entry_faker.add_provider(EntryProvider)

        for _ in range(lines_count):
            rand = random.random()
            if rand < comment_ratio:
                lines.append(f"# {' '.join(self.generator.words())}")
            elif random.random() < valid_ratio:
                obj = entry_faker.valid()
                lines.append(obj.to_string())
            else:
                line = entry_faker.invalid_broken_brackets()
                lines.append(line)

        return "\n".join(lines) + "\n"

    def text_without_valid(
        self,
        *,
        comment_ratio: float = 0.5,
        min_lines: int = 1,
        max_lines: int = 8,
    ) -> str:
        return self.text_content(
            valid_ratio=0.0,
            comment_ratio=comment_ratio,
            min_lines=min_lines,
            max_lines=max_lines,
        )

    def text_with_at_least_one_valid(
        self,
        *,
        valid_ratio: float = 0.9,
        comment_ratio: float = 0.4,
        min_lines: int = 1,
        max_lines: int = 8,
    ) -> str:
        content = self.text_content(
            valid_ratio=valid_ratio,
            comment_ratio=comment_ratio,
            min_lines=min_lines,
            max_lines=max_lines,
        )
        lines = content.rstrip("\n").splitlines()
        entry_faker = faker.Faker()
        entry_faker.add_provider(EntryProvider)
        valid_entry = entry_faker.valid().to_string()
        insert_at = random.randint(0, len(lines))
        lines.insert(insert_at, valid_entry)
        return "\n".join(lines) + "\n"
