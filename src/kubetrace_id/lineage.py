from __future__ import annotations

from collections import defaultdict
from kubetrace_id.models import RuntimeEvent


class LineageIndex:
    def __init__(self, events: list[RuntimeEvent]):
        self.by_id = {e.exec_id: e for e in events}
        self.children: dict[str, list[str]] = defaultdict(list)
        for e in events:
            if e.parent_exec_id:
                self.children[e.parent_exec_id].append(e.exec_id)

    def root_id(self, exec_id: str) -> str:
        current = exec_id
        seen: set[str] = set()
        while current in self.by_id and current not in seen:
            seen.add(current)
            parent = self.by_id[current].parent_exec_id
            if not parent or parent not in self.by_id:
                return current
            current = parent
        return exec_id

    def descendants(self, exec_id: str) -> list[str]:
        result: list[str] = []
        stack = list(self.children.get(exec_id, []))
        seen: set[str] = set()
        while stack:
            child = stack.pop()
            if child in seen:
                continue
            seen.add(child)
            result.append(child)
            stack.extend(self.children.get(child, []))
        return result

    def roots(self) -> list[str]:
        ids = set(self.by_id)
        return sorted(eid for eid, e in self.by_id.items() if not e.parent_exec_id or e.parent_exec_id not in ids)
