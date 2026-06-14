"""Report renderers. Each consumes a list of StatResult plus a header context."""

from .terminal import render_terminal  # noqa: F401
from .markdown import render_markdown  # noqa: F401
