"""FeatureBuilder: turns baskets into model-ready tables (one-hot encoding of brought products, member profiles)."""

import pandas as pd

from domain.models import BASKET, DATE, ITEM, MEMBER, QTY


class FeatureBuilder:
    def basket_item_matrix(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Rows = baskets, columns = items, cell = 1 if the item is in the basket (market-basket format)."""
        return (
            frame.assign(present=1)
            .pivot_table(
                index=BASKET,
                columns=ITEM,
                values="present",
                aggfunc="max",
                fill_value=0,
            )
            .astype("int8")
        )

    def member_profiles(self, frame: pd.DataFrame) -> pd.DataFrame:
        """One row per member: activity, variety, recency and favourite item (for clustering / churn models)."""
        if frame.empty:
            return pd.DataFrame()
        last_day = frame[DATE].max()
        by_member = frame.groupby(MEMBER)
        profile = pd.DataFrame(
            {
                "baskets": by_member[BASKET].nunique(),
                "units": by_member[QTY].sum(),
                "distinct_items": by_member[ITEM].nunique(),
                "first_purchase": by_member[DATE].min(),
                "last_purchase": by_member[DATE].max(),
            }
        )
        profile["avg_units_per_basket"] = (profile.units / profile.baskets).round(2)
        profile["days_since_last_purchase"] = (last_day - profile.last_purchase).dt.days
        favourite = (
            frame.groupby([MEMBER, ITEM])[QTY]
            .sum()
            .reset_index()
            .sort_values([MEMBER, QTY, ITEM], ascending=[True, False, True])
            .drop_duplicates(MEMBER)
            .set_index(MEMBER)[ITEM]
        )
        profile["favourite_item"] = favourite
        return profile.reset_index()
