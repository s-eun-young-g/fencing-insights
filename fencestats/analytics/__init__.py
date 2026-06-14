"""Analytics layer: bouts -> DataFrame -> registered stat functions."""

from .core import to_dataframe, filter_bouts, season_of, anonymize  # noqa: F401
from .registry import StatResult, run_all, run_one, REGISTRY  # noqa: F401
from . import stats  # noqa: F401  (registers all stats on import)
