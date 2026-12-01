"""CallStress — earnings stress detector.

Scores management language in real SEC 8-K earnings press releases
(EX-99.1 exhibits) with a Loughran-McDonald dictionary subset, combines
it with the market's actual reaction, and publishes an Earnings Stress
Index (0-100). Audio/vocal analysis is NOT implemented — see
docs/AUDIO_MODULE.md.
"""

__version__ = "1.0.0"
