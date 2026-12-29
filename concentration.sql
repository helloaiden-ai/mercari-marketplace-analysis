-- Each row represents a group of sellers with the same listing count.
-- Partial groups at the cutoff contribute only the remaining places.
WITH ordered AS (
    SELECT sample, listings, sellers,
           SUM(sellers) OVER (
               PARTITION BY sample ORDER BY listings DESC
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           ) - sellers AS sellers_before
    FROM seller_frequency
),
totals AS (
    SELECT sample, SUM(sellers) AS identified_sellers,
           SUM(listings * sellers) AS identified_listings,
           SUM(listings * MAX(0, MIN(sellers, :k - sellers_before))) AS top_listings
    FROM ordered
    GROUP BY sample
)
SELECT sample, identified_sellers, identified_listings, top_listings,
       1.0 * top_listings / NULLIF(identified_listings, 0) AS share
FROM totals ORDER BY sample;
