"""Built-in, path-free notebook starters; saved notebooks own their plain text."""

from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class NotebookTemplate:
    template_id: str
    title: str
    description: str
    body: str


_TEMPLATES = (
    NotebookTemplate(
        "field-diary",
        "Field diary",
        "Record observations separately from interpretation.",
        "# Setting and date\n\n# Observations\n\n# Interpretation\n\n# Questions and follow-up\n",
    ),
    NotebookTemplate(
        "reflexive-journal",
        "Reflexive journal",
        "Examine assumptions, positionality, and changes in understanding.",
        "# Context\n\n# Reactions and assumptions\n\n# Alternative interpretations\n\n# Changes in understanding\n",
    ),
    NotebookTemplate(
        "method-memo",
        "Method memo",
        "Document analytical choices and their limitations.",
        "# Research question\n\n# Method and rationale\n\n# Decisions and limitations\n\n# Next steps\n",
    ),
    NotebookTemplate(
        "lecture-notes",
        "Lecture notes",
        "Organize concepts, examples, and questions for review.",
        "# Topic and date\n\n# Key concepts\n\n# Examples\n\n# Questions to revisit\n",
    ),
    NotebookTemplate(
        "literature-notes",
        "Literature notes",
        "Separate a source's argument from your own evaluation.",
        "# Source and context\n\n# Argument and evidence\n\n# Evaluation\n\n# Connections and open questions\n",
    ),
    NotebookTemplate(
        "essay-outline",
        "Essay outline",
        "Plan an argument, evidence, and counterarguments.",
        "# Research question and thesis\n\n# Argument and evidence\n\n# Counterarguments\n\n# Conclusion and open questions\n",
    ),
)


def template_catalog() -> list[dict[str, str]]:
    """Return fresh presentation objects; no state is read or written."""
    return [asdict(template) for template in _TEMPLATES]


def template_body(template_id: str) -> str:
    """Resolve only built-in IDs, never filenames or user-supplied paths."""
    for item in _TEMPLATES:
        if item.template_id == template_id:
            return item.body
    raise ValueError("Unknown notebook template; list available templates first")
