from faker.providers import BaseProvider
import random
from apt_source import sources
from pathlib import Path
import faker
from .entry import AptSourceEntryProvider


class AptSourceFileProvider(BaseProvider):
    def apt_source_content(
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
        entry_faker.add_provider(AptSourceEntryProvider)

        for _ in range(lines_count):
            rand = random.random()
            if rand < comment_ratio:
                lines.append(f"# {' '.join(self.generator.words())}")
            elif random.random() < valid_ratio:
                obj = entry_faker.apt_repo()
                lines.append(obj.to_string())
            else:
                line = entry_faker.apt_repo_invalid_broken_brackets()
                lines.append(line)

        return "\n".join(lines) + "\n"

    def apt_dir(
        self,
        *,
        top_dir: Path,
        min_extra_files: int = 0,
        max_extra_files: int = 4,
        valid_ratio: float = 0.9,
        comment_ratio: float = 0.4,
        min_lines: int = 1,
        max_lines: int = 8,
    ) -> Path:
        result = top_dir / "apt"
        result.mkdir()

        (result / sources.table.SOURCES_LIST_FILE_NAME).write_text(
            self.apt_source_content(
                valid_ratio=valid_ratio,
                comment_ratio=comment_ratio,
                min_lines=min_lines,
                max_lines=max_lines,
            )
        )

        extra_dir = result / sources.table.SOURCES_LIST_DIR_NAME
        files_count = random.randint(min_extra_files, max_extra_files)
        if files_count > 0:
            extra_dir.mkdir()
        for _ in range(files_count):
            file_path = extra_dir / f"{self.generator.word()}.list"
            file_path.write_text(
                self.apt_source_content(
                    valid_ratio=valid_ratio,
                    comment_ratio=comment_ratio,
                    min_lines=min_lines,
                    max_lines=max_lines,
                )
            )

        return result
