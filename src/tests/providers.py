from faker.providers import BaseProvider
import random
from apt_source import source
from apt_source.source import AptSourceEntry
from pathlib import Path
import faker


class AptSourceEntryProvider(BaseProvider):
    def apt_repo(self) -> AptSourceEntry:
        dom = self.generator.domain_name()
        return AptSourceEntry(
            type=self.random_element(["rpm", "rpm-dir", "rpm-src", "rpm-src-dir"]),
            sign=f"{self.generator.word().replace('-', '').replace('_', '')}"
            if self.random_element([True, False])
            else None,
            uri=f"{self.random_element([f'http://{dom}', f'https://{dom}', f'ftp://{dom}', f'rsync://{dom}', f'file:///{self.generator.word()}'])}/{self.generator.word()}",
            suite=f"{self.generator.word()}/{self.generator.word()}",
            components=self.generator.words(nb=random.randint(1, 3)),
            enabled=True,
        )

    def apt_repo_invalid_bad_type(self) -> str:
        return self.apt_repo().to_string().replace("rpm", "rpmm", 1)

    def apt_repo_invalid_bad_sign(self) -> str:
        obj = self.apt_repo()
        if not obj.sign:
            obj.sign = self.generator.word().replace("-", "").replace("_", "")
        return obj.to_string().replace("[", "[bad ").replace("]", "")

    def apt_repo_invalid_missing_url(self) -> str:
        obj = self.apt_repo()
        obj.uri = ""
        return obj.to_string()

    def apt_repo_invalid_missing_components(self) -> str:
        obj = self.apt_repo()
        obj.components.clear()
        return obj.to_string()

    def apt_repo_invalid_broken_protocol(self) -> str:
        obj = self.apt_repo()
        obj.uri = (
            obj.uri.replace("http://", "htp://")
            .replace("https://", "hxxp://")
            .replace("ftp://", "ftp2://")
            .replace("rsync://", "rcync://")
            .replace("file://", "fle://")
        )
        return obj.to_string()

    def apt_repo_invalid_missing_protocol(self) -> str:
        return self.apt_repo().to_string().replace("://", ":/")

    def apt_repo_invalid_broken_brackets(self) -> str:
        obj = self.apt_repo()
        if not obj.sign:
            obj.sign = self.generator.word().replace("-", "").replace("_", "")
        return obj.to_string().replace("[", "").replace("]", "")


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

        (result / source.SOURCES_LIST_FILE_NAME).write_text(
            self.apt_source_content(
                valid_ratio=valid_ratio,
                comment_ratio=comment_ratio,
                min_lines=min_lines,
                max_lines=max_lines,
            )
        )

        extra_dir = result / source.SOURCES_LIST_DIR_NAME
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
