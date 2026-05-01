from dataclasses import dataclass, field
from typing import List, Optional, Any


@dataclass
class Node:
    pass


@dataclass
class Program(Node):
    statements: List[Node]


@dataclass
class TempoSet(Node):
    bpm: float


@dataclass
class WaitCall(Node):
    beats: float


@dataclass
class TriggerCall(Node):
    note: str
    duration: float
    velocity: int = 100


@dataclass
class PlaySequence(Node):
    indices: List[int]
    velocity: int = 100
    duration: float = 0.25


@dataclass
class ScaleApply(Node):
    key: str
    mode: str


@dataclass
class LoopBlock(Node):
    name: str
    body: List[Node]


@dataclass
class TrackBlock(Node):
    name: str
    body: List[Node]


@dataclass
class StopStatement(Node):
    target: Optional[str] = None
