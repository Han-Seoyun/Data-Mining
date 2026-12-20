"""Map stable evidence IDs to contiguous report reference numbers.

Scientific validation uses the stable source IDs defined in ``sections.json``.
This module is deliberately a final, pure display transform: the report keeps
the same words, claims, and sources while readers see a conventional
first-citation-order bibliography.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence


CITATION = re.compile(r"\[(\d+)\]")
REFERENCE = re.compile(r"^\[(\d+)\](\s+.*)$", re.S)


def _replace(text: str, mapping: dict[int, int]) -> str:
    return CITATION.sub(
        lambda match: f"[{mapping.get(int(match[1]), int(match[1]))}]", text)


def _reading_order(rows):
    """Native Word tables print their cells before the bottom caption."""
    caption = None
    for event in rows:
        if caption is not None and event[0] != "ROW":
            yield caption
            caption = None
        if event[0] == "TABLE":
            caption = event
        else:
            yield event
    if caption is not None:
        yield caption


def renumber_events(
    events: Iterable[Sequence[str]],
    *,
    strict: bool = False,
) -> tuple[list[tuple[str, ...]], dict[int, int]]:
    """Return events with references numbered contiguously in first-use order.

    ``strict`` is used at the publication evidence gate. The relaxed default
    keeps small synthetic layout fixtures useful when they intentionally omit
    a bibliography or include an uncited spacing example.
    """
    rows = [tuple(event) for event in events]
    references: dict[int, tuple[str, ...]] = {}
    for event in rows:
        if not event or event[0] != "REF":
            continue
        if len(event) != 2 or not (match := REFERENCE.match(event[1])):
            raise ValueError("Reference entry must start with a bracketed stable source ID")
        source_id = int(match[1])
        if source_id in references:
            raise ValueError(f"Duplicate reference source ID: {source_id}")
        references[source_id] = event

    order: list[int] = []
    for event in _reading_order(rows):
        if event and event[0] != "REF":
            for value in event[1:]:
                for token in CITATION.findall(value):
                    source_id = int(token)
                    if source_id not in order:
                        order.append(source_id)
    unknown = [source_id for source_id in order if source_id not in references]
    if strict and unknown:
        raise ValueError("Cited source has no reference entry: " + ", ".join(map(str, unknown)))
    unused = sorted(set(references) - set(order))
    if strict and unused:
        raise ValueError("Reference entry is not cited: " + ", ".join(map(str, unused)))

    visible_order = [source_id for source_id in order if source_id in references] + unused
    mapping = {source_id: number for number, source_id in enumerate(visible_order, 1)}
    transformed: list[tuple[str, ...]] = []
    ref_position: int | None = None
    for event in rows:
        if event[0] == "REF":
            if ref_position is None:
                ref_position = len(transformed)
            continue
        transformed.append(tuple([event[0], *(_replace(value, mapping) for value in event[1:])]))
    if ref_position is not None:
        visible_refs = []
        for source_id in visible_order:
            match = REFERENCE.match(references[source_id][1])
            visible_refs.append(("REF", f"[{mapping[source_id]}]{match[2]}"))
        transformed[ref_position:ref_position] = visible_refs
    return transformed, mapping

