from faker.providers import BaseProvider
import random
from pathlib import Path
import faker
from .sources.table import Provider as TextProvider
from apt_source.api.database import SOURCES_LIST_FILE_NAME, SOURCES_LIST_DIR_NAME


class Provider(BaseProvider):
    def conf_dir(
        self,
        *,
        top_dir: Path,
        min_extra_files: int = 0,
        max_extra_files: int = 4,
        min_lines: int = 1,
        max_lines: int = 8,
        valid_ratio: float = 0.9,
        comment_ratio: float = 0.4,
    ) -> Path:
        result = top_dir / "apt"
        result.mkdir()

        f = faker.Faker()
        f.add_provider(TextProvider)

        (result / SOURCES_LIST_FILE_NAME).write_text(
            f.text_content(
                valid_ratio=valid_ratio,
                comment_ratio=comment_ratio,
                min_lines=min_lines,
                max_lines=max_lines,
            )
        )

        extra_dir = result / SOURCES_LIST_DIR_NAME
        files_count = random.randint(min_extra_files, max_extra_files)
        if files_count > 0:
            extra_dir.mkdir()
        for _ in range(files_count):
            file_path = extra_dir / f"{self.generator.word()}.list"
            file_path.write_text(
                f.text_content(
                    valid_ratio=valid_ratio,
                    comment_ratio=comment_ratio,
                    min_lines=min_lines,
                    max_lines=max_lines,
                )
            )

        return result
