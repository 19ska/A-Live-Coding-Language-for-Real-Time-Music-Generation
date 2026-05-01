from typing import List, Optional
from .lexer import Token, TokenType, Lexer, LexerError
from .ast_nodes import (
    Node, Program, TempoSet, WaitCall, TriggerCall, PlaySequence,
    ScaleApply, LoopBlock, TrackBlock, StopStatement,
)


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    def _peek(self) -> Token:
        return self.tokens[self.pos]

    def _type(self) -> TokenType:
        return self.tokens[self.pos].type

    def _advance(self) -> Token:
        t = self.tokens[self.pos]
        if t.type != TokenType.EOF:
            self.pos += 1
        return t

    def _expect(self, tt: TokenType) -> Token:
        t = self._peek()
        if t.type != tt:
            raise ParseError(
                f"Line {t.line}: Expected {tt.name}, got {t.type.name} ({repr(t.value)})"
            )
        return self._advance()

    def _match(self, *types: TokenType) -> bool:
        return self._type() in types

    # ------------------------------------------------------------------ public

    def parse(self) -> Program:
        stmts: List[Node] = []
        while not self._match(TokenType.EOF):
            s = self._stmt()
            if s is not None:
                stmts.append(s)
        return Program(stmts)

    # ----------------------------------------------------------------- private

    def _stmt(self) -> Optional[Node]:
        t = self._peek()
        if   t.type == TokenType.TEMPO:     return self._tempo_set()
        elif t.type == TokenType.LOOP:      return self._loop_block()
        elif t.type == TokenType.TRACK:     return self._track_block()
        elif t.type == TokenType.TRIGGER:   return self._trigger_call()
        elif t.type == TokenType.WAIT:      return self._wait_call()
        elif t.type == TokenType.PLAY_SEQ:  return self._play_sequence()
        elif t.type == TokenType.SCALE:     return self._scale_apply()
        elif t.type == TokenType.STOP:      return self._stop_stmt()
        elif t.type == TokenType.PLAY:      return self._play_note()
        elif t.type == TokenType.SEMICOLON: self._advance(); return None
        else:
            raise ParseError(f"Line {t.line}: Unexpected {t.type.name} ({repr(t.value)})")

    def _body(self) -> List[Node]:
        stmts: List[Node] = []
        while not self._match(TokenType.RBRACE, TokenType.EOF):
            s = self._stmt()
            if s is not None:
                stmts.append(s)
        return stmts

    def _num(self) -> float:
        return float(self._expect(TokenType.NUMBER).value)

    def _named_params(self) -> dict:
        """Parse zero or more  , name : number  pairs."""
        params = {}
        while self._match(TokenType.COMMA):
            self._advance()
            name = self._expect(TokenType.IDENTIFIER).value
            self._expect(TokenType.COLON)
            params[name] = self._num()
        return params

    # ----------------------------------------------------------------- rules

    def _tempo_set(self) -> TempoSet:
        self._expect(TokenType.TEMPO)
        self._expect(TokenType.DOT)
        t = self._expect(TokenType.IDENTIFIER)
        if t.value != 'set':
            raise ParseError(f"Line {t.line}: Expected 'set', got {repr(t.value)}")
        self._expect(TokenType.LPAREN)
        bpm = self._num()
        self._expect(TokenType.RPAREN)
        self._expect(TokenType.SEMICOLON)
        return TempoSet(bpm=bpm)

    def _loop_block(self) -> LoopBlock:
        self._expect(TokenType.LOOP)
        name = self._expect(TokenType.STRING).value
        self._expect(TokenType.LBRACE)
        body = self._body()
        self._expect(TokenType.RBRACE)
        return LoopBlock(name=name, body=body)

    def _track_block(self) -> TrackBlock:
        self._expect(TokenType.TRACK)
        name = self._expect(TokenType.STRING).value
        self._expect(TokenType.LBRACE)
        body = self._body()
        self._expect(TokenType.RBRACE)
        return TrackBlock(name=name, body=body)

    def _trigger_call(self) -> TriggerCall:
        self._expect(TokenType.TRIGGER)
        self._expect(TokenType.LPAREN)
        self._expect(TokenType.NOTE)
        self._expect(TokenType.DOT)
        note = self._expect(TokenType.IDENTIFIER).value
        params = self._named_params()
        self._expect(TokenType.RPAREN)
        self._expect(TokenType.SEMICOLON)
        return TriggerCall(
            note=note,
            duration=params.get('duration', 0.1),
            velocity=int(params.get('velocity', 100)),
        )

    def _wait_call(self) -> WaitCall:
        self._expect(TokenType.WAIT)
        self._expect(TokenType.LPAREN)
        beats = self._num()
        self._expect(TokenType.RPAREN)
        self._expect(TokenType.SEMICOLON)
        return WaitCall(beats=beats)

    def _play_sequence(self) -> PlaySequence:
        self._expect(TokenType.PLAY_SEQ)
        self._expect(TokenType.LPAREN)
        self._expect(TokenType.LBRACKET)
        indices: List[int] = []
        if not self._match(TokenType.RBRACKET):
            indices.append(int(self._num()))
            while self._match(TokenType.COMMA):
                self._advance()
                if self._match(TokenType.RBRACKET):
                    break
                indices.append(int(self._num()))
        self._expect(TokenType.RBRACKET)
        params = self._named_params()
        self._expect(TokenType.RPAREN)
        self._expect(TokenType.SEMICOLON)
        return PlaySequence(
            indices=indices,
            velocity=int(params.get('velocity', 100)),
            duration=params.get('duration', 0.25),
        )

    def _scale_apply(self) -> ScaleApply:
        self._expect(TokenType.SCALE)
        self._expect(TokenType.DOT)
        t = self._expect(TokenType.IDENTIFIER)
        if t.value != 'apply':
            raise ParseError(f"Line {t.line}: Expected 'apply', got {repr(t.value)}")
        self._expect(TokenType.LPAREN)
        self._expect(TokenType.KEY)
        self._expect(TokenType.DOT)
        key = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.COMMA)
        self._expect(TokenType.MODE)
        self._expect(TokenType.DOT)
        mode = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.RPAREN)
        self._expect(TokenType.SEMICOLON)
        return ScaleApply(key=key, mode=mode)

    def _stop_stmt(self) -> StopStatement:
        self._expect(TokenType.STOP)
        target = None
        if self._match(TokenType.LPAREN):
            self._advance()
            if self._match(TokenType.STRING):
                target = self._advance().value
            self._expect(TokenType.RPAREN)
        self._expect(TokenType.SEMICOLON)
        return StopStatement(target=target)

    def _play_note(self) -> TriggerCall:
        self._expect(TokenType.PLAY)
        self._expect(TokenType.LPAREN)
        if self._match(TokenType.NOTE):
            self._advance()
            self._expect(TokenType.DOT)
            note = self._expect(TokenType.IDENTIFIER).value
        elif self._match(TokenType.STRING):
            note = self._advance().value
        else:
            raise ParseError(f"Line {self._peek().line}: Expected note reference")
        params = self._named_params()
        self._expect(TokenType.RPAREN)
        self._expect(TokenType.SEMICOLON)
        return TriggerCall(
            note=note,
            duration=params.get('duration', 0.25),
            velocity=int(params.get('velocity', 100)),
        )


def parse_source(source: str) -> Program:
    tokens = Lexer(source).tokenize()
    return Parser(tokens).parse()
