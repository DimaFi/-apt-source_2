from faker.providers import BaseProvider
import random
from apt_source.sources import Entry


class AptSourceEntryProvider(BaseProvider):
    def apt_repo(self) -> Entry:
        dom = self.generator.domain_name()
        return Entry(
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
