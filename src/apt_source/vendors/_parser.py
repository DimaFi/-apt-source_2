#
# Copyright (C) 2025 Kirill Sharov <sheriffkorov@altlinux.org>
#
# This file is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, write to the Free Software
# Foundation, Inc., 51 Franklin St, Fifth Floor, Boston, MA 02110-1301, USA.
#

from typing import Optional
from dataclasses import dataclass
from enum import Enum, auto


class Lexer:
    @dataclass
    class Token:
        class Type(Enum):
            SIMPLE_KEY = auto()
            LEFT_BRACE = auto()
            RIGHT_BRACE = auto()
            FINGERPRINT = auto()
            NAME = auto()
            GROUP = auto()
            STRING = auto()
            SEMICOLON = auto()
            EOF = auto()

        type: Type
        value: Optional[str] = None
        position: int = 0

    KEYWORDS = {
        "simple-key": Token.Type.SIMPLE_KEY,
        "Fingerprint": Token.Type.FINGERPRINT,
        "Name": Token.Type.NAME,
        "Group": Token.Type.GROUP,
    }

    def __init__(self, text: str):
        self.text = text
        self.pos = 0
        self.length = len(text)

    def _peek(self) -> Optional[str]:
        return self.text[self.pos] if self.pos < self.length else None

    def _advance(self):
        self.pos += 1

    def tokenize(self) -> list[Token]:
        tokens: list[Lexer.Token] = []
        while self._peek() is not None:
            char = self._peek()
            if char is None:
                break
            elif char.isspace():
                self._advance()
                continue
            elif char == "{":
                tokens.append(
                    Lexer.Token(Lexer.Token.Type.LEFT_BRACE, position=self.pos)
                )
                self._advance()
                continue
            elif char == "}":
                tokens.append(
                    Lexer.Token(Lexer.Token.Type.RIGHT_BRACE, position=self.pos)
                )
                self._advance()
                continue
            elif char == ";":
                tokens.append(
                    Lexer.Token(Lexer.Token.Type.SEMICOLON, position=self.pos)
                )
                self._advance()
                continue
            elif char == '"':
                start: int = self.pos + 1
                self._advance()
                string_value: str = ""
                while self._peek() is not None and self._peek() != '"':
                    string_value += str(self._peek())
                    self._advance()
                if self._peek() != '"':
                    raise ValueError(f"Unterminated string at pos {start}")
                self._advance()
                tokens.append(
                    Lexer.Token(Lexer.Token.Type.STRING, string_value, position=start)
                )
                continue

            start: int = self.pos
            ident: str = ""
            while self._peek() is not None and (
                str(self._peek()).isalnum() or str(self._peek()) in ["-", "_"]
            ):
                ident += str(self._peek())
                self._advance()
            if ident in self.KEYWORDS:
                tokens.append(Lexer.Token(self.KEYWORDS[ident], ident, position=start))
            else:
                raise ValueError(f"Unknown identifier '{ident}' at pos {start}")

        tokens.append(Lexer.Token(Lexer.Token.Type.EOF, position=self.pos))
        return tokens


class Parser:
    def __init__(self, text: str):
        self.source = text
        self.tokens = []
        self.pos = 0

    def _peek(self) -> Lexer.Token:
        return self.tokens[self.pos]

    def _advance(self) -> Lexer.Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def _expect(self, expected_type: Lexer.Token.Type) -> Lexer.Token:
        tok = self._advance()
        if tok.type != expected_type:
            raise Exception(
                f"Expected {expected_type}, got {tok.type} at position {tok.position}"
            )
        return tok

    def parse(self) -> list[dict[str, str]]:
        self.tokens = Lexer(self.source).tokenize()

        entries: list[dict[str, str]] = []

        while self._peek().type != Lexer.Token.Type.EOF:
            entries.append(self._parse_simple_key_entry())

        return entries

    def _parse_simple_key_entry(self) -> dict:
        self._expect(Lexer.Token.Type.SIMPLE_KEY)
        vendor_token = self._expect(Lexer.Token.Type.STRING)
        self._expect(Lexer.Token.Type.LEFT_BRACE)

        fingerprint = None
        name = None
        group = None

        while self._peek().type != Lexer.Token.Type.RIGHT_BRACE:
            tok = self._peek()
            if tok.type == Lexer.Token.Type.FINGERPRINT:
                if fingerprint:
                    raise Exception(
                        f"Redefinition field {fingerprint} at pos {tok.position}"
                    )
                self._advance()
                val = self._expect(Lexer.Token.Type.STRING)
                self._expect(Lexer.Token.Type.SEMICOLON)
                fingerprint = val.value
            elif tok.type == Lexer.Token.Type.NAME:
                if name:
                    raise Exception(f"Redefinition field {name} at pos {tok.position}")
                self._advance()
                val = self._expect(Lexer.Token.Type.STRING)
                self._expect(Lexer.Token.Type.SEMICOLON)
                name = val.value
            elif tok.type == Lexer.Token.Type.GROUP:
                if group:
                    raise Exception(f"Redefinition field {group} at pos {tok.position}")
                self._advance()
                val = self._expect(Lexer.Token.Type.STRING)
                self._expect(Lexer.Token.Type.SEMICOLON)
                group = val.value
            else:
                raise Exception(f"Unexpected token {tok.type} at pos {tok.position}")

        self._expect(Lexer.Token.Type.RIGHT_BRACE)

        if fingerprint is None or name is None:
            raise Exception(
                f"Missing required field in simple-key {vendor_token.value}"
            )

        return {
            "vendor_id": str(vendor_token.value),
            "fingerprint": fingerprint,
            "group": group,
            "name": name,
        }
