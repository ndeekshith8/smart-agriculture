# Market prices and profit estimate

## Market price records

Administrators can publish crop prices from a checked source such as AGMARKNET or eNAM. Each record stores the crop, optional variety and grade, market, district, state, minimum price, maximum price, modal price, publication date and source link.

Prices are normalized to **rupees per quintal** before they are saved. The API rejects future dates and records where the modal price is outside the minimum/maximum range. Duplicate entries for the same crop, market, date, variety, grade and source are rejected.

A record older than seven days is marked as stale in the farmer and administrator screens. Stale records remain visible with a warning so that farmers can see the date rather than mistake an older record for a current offer.

The current version uses administrator-entered source records. Automatic AGMARKNET/eNAM synchronization and scheduled data refresh are not connected yet.

## Profit calculator

Farmers enter crop quantity in quintals, selling price per quintal and expected costs:
- Transport
- Loading and unloading
- Mandi fees
- Weighing
- Tolls
- Spoilage or expected loss
- Other expenses

The calculator uses:

- Gross revenue = quantity × selling price per quintal
- Total costs = sum of all entered costs
- Estimated net profit = gross revenue − total costs
- Break-even price per quintal = total costs ÷ quantity

The result is an estimate, not a guaranteed sale value. Farmers should confirm the current grade, quality, quantity, market price and charges directly with the market before arranging transport or selling.
