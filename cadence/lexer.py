from enum import Enum, auto
from dataclasses import dataclass
from typing import List


class TokenType(Enum):
    NUMBER      = auto()
    STRING      = auto()
    IDENTIFIER  = auto()
    # Keywords
    TEMPO       = auto()
    LOOP        = auto()
    TRACK       = auto()
    TRIGGER     = auto()
    WAIT        = auto()
    PLAY        = auto()
    PLAY_SEQ    = auto()
    SCALE       = auto()
    STOP        = auto()
    NOTE        = auto()
    KEY         = auto()
    MODE        = auto()
    # Punctuation
    DOT         = auto()
    COMMA       = auto()
    SEMICOLON   = auto()
    LBRACE      = auto()
    RBRACE      = auto()
    LPAREN      = auto()
    RPAREN      = auto()
    LBRACKET    = auto()
    RBRACKET    = auto()
    COLON       = auto()
    # Special
    EOF         = auto()


KEYWORDS = {
    'tempo':        TokenType.TEMPO,
    'loop':         TokenType.LOOP,
    'track':        TokenType.TRACK,
    'trigger':      TokenType.TRIGGER,
    'wait':         TokenType.WAIT,
    'play':         TokenType.PLAY,
    'playSequence': TokenType.PLAY_SEQ,
    'scale':        TokenType.SCALE,
    'stop':         TokenType.STOP,
    'Note':         TokenType.NOTE,
    'Key':          TokenType.KEY,
    'Mode':         TokenType.MODE,
}


@dataclass
class Token:
    type: TokenType
    value: str
    line: int


class LexerError(Exception):
    pass


class Lexer:
    def __init__(self, source: str):
        self.source = source
        self.pos = 0
        self.line = 1

    def _peek(self, offset: int = 0) -> str:
        idx = self.pos + offset
        return self.source[idx] if idx < len(self.source) else '\0'

    def _advance(self) -> str:
        ch = self.source[self.pos]
        self.pos += 1
        if ch == '\n':
            self.line += 1
        return ch

    def _skip(self):
        while self.pos < len(self.source):
            ch = self._peek()
            if ch in ' \t\r\n':
                self._advance()
            elif ch == '-' and self._peek(1) == '-':
                while self.pos < len(self.source) and self._peek() != '\n':
                    self._advance()
            else:
                break

    def _read_string(self) -> str:
        self._advance()  # opening "
        buf = []
        while self.pos < len(self.source):
            ch = self._peek()
            if ch == '"':
                self._advance()
                return ''.join(buf)
            if ch == '\n':
                raise LexerError(f"Line {self.line}: Unterminated string")
            buf.append(self._advance())
        raise LexerError(f"Line {self.line}: Unterminated string")

    def _read_number(self) -> str:
        buf = []
        while self.pos < len(self.source) and (self._peek().isdigit() or self._peek() == '.'):
            buf.append(self._advance())
        return ''.join(buf)

    def _read_ident(self) -> str:
        buf = []
        while self.pos < len(self.source) and (self._peek().isalnum() or self._peek() == '_'):
            buf.append(self._advance())
        return ''.join(buf)

    def tokenize(self) -> List[Token]:
        tokens: List[Token] = []
        while True:
            self._skip()
            if self.pos >= len(self.source):
                break
            line = self.line
            ch = self._peek()

            if ch == '"':
                tokens.append(Token(TokenType.STRING, self._read_string(), line))
            elif ch.isdigit():
                tokens.append(Token(TokenType.NUMBER, self._read_number(), line))
            elif ch.isalpha() or ch == '_':
                val = self._read_ident()
                tokens.append(Token(KEYWORDS.get(val, TokenType.IDENTIFIER), val, line))
            elif ch == '.':  self._advance(); tokens.append(Token(TokenType.DOT,       '.', line))
            elif ch == ',':  self._advance(); tokens.append(Token(TokenType.COMMA,     ',', line))
            elif ch == ';':  self._advance(); tokens.append(Token(TokenType.SEMICOLON, ';', line))
            elif ch == '{':  self._advance(); tokens.append(Token(TokenType.LBRACE,    '{', line))
            elif ch == '}':  self._advance(); tokens.append(Token(TokenType.RBRACE,    '}', line))
            elif ch == '(':  self._advance(); tokens.append(Token(TokenType.LPAREN,    '(', line))
            elif ch == ')':  self._advance(); tokens.append(Token(TokenType.RPAREN,    ')', line))
            elif ch == '[':  self._advance(); tokens.append(Token(TokenType.LBRACKET,  '[', line))
            elif ch == ']':  self._advance(); tokens.append(Token(TokenType.RBRACKET,  ']', line))
            elif ch == ':':  self._advance(); tokens.append(Token(TokenType.COLON,     ':', line))
            else:
                raise LexerError(f"Line {line}: Unexpected character {repr(ch)}")

        tokens.append(Token(TokenType.EOF, '', self.line))
        return tokens
