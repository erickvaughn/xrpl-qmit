"""Illustrative storage accounting, not an XRPL benchmark.

Source: XRPLF disk-space impact study, measured 2026-12-04.
Decimal bytes, using rounded published values. All calculations describe
additional retained storage over a chosen interval, not existing history.
"""
from dataclasses import dataclass
from fractions import Fraction

GB = 10**9
TB = 10**12
DAILY = {"classical": 10_300_000_000, "ml_dsa_44_inline": 42_800_000_000,
         "falcon_512_inline": 26_300_000_000, "ov_ip_reference": 10_900_000_000}
# Rounded lower bounds, inferred publication-history portion by subtraction.
OV_LIVE_BYTES = 46_600
OV_FULL_BYTES = 140_900
OV_HISTORY_BYTES = OV_FULL_BYTES - OV_LIVE_BYTES


def count(value, name):
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer")


@dataclass(frozen=True)
class OVScenario:
    days: int
    publications: int
    live_keys_at_end: int
    live_keys_at_start: int = 0

    def __post_init__(self):
        for name in ("days", "publications", "live_keys_at_end", "live_keys_at_start"):
            count(getattr(self, name), name)
        if self.live_keys_at_end > self.live_keys_at_start + self.publications:
            raise ValueError("live keys exceed initial keys plus publications")
        if self.days == 0 and (self.publications or
                              self.live_keys_at_end != self.live_keys_at_start):
            raise ValueError("zero-day interval cannot change key inventory")

    @property
    def transaction_history(self):
        return self.days * DAILY["ov_ip_reference"]

    @property
    def publication_history(self):
        return self.publications * OV_HISTORY_BYTES

    @property
    def live_state_at_end(self):
        return self.live_keys_at_end * OV_LIVE_BYTES

    @property
    def net_live_state_change(self):
        return (self.live_keys_at_end - self.live_keys_at_start) * OV_LIVE_BYTES

    @property
    def incremental_full_history_storage(self):
        return (self.transaction_history + self.publication_history
                + self.net_live_state_change)

    def savings_vs_inline(self, scheme):
        if scheme not in ("ml_dsa_44_inline", "falcon_512_inline"):
            raise ValueError("comparison requires an inline study scenario")
        return self.days * DAILY[scheme] - self.incremental_full_history_storage


def break_even_publications_per_day(scheme, retained_fraction):
    """Continuous threshold for net state growth per publication in [0,1].

    No starting-state deletions; no additional overhead. Equality means
    equal modeled growth, not equal actual storage or cryptographic merit.
    """
    if scheme not in ("ml_dsa_44_inline", "falcon_512_inline"):
        raise ValueError("comparison requires an inline study scenario")
    if not isinstance(retained_fraction, (int, Fraction)) or isinstance(retained_fraction, bool):
        raise ValueError("use an integer or Fraction")
    if not 0 <= retained_fraction <= 1:
        raise ValueError("retained fraction out of range")
    return Fraction(DAILY[scheme] - DAILY["ov_ip_reference"],
                    OV_HISTORY_BYTES + retained_fraction * OV_LIVE_BYTES)
