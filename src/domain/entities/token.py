from dataclasses import dataclass

@dataclass(frozen=True)
class Token:
    id: str