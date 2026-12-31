-- Grain: one row per observed calendar month in the single source year.
-- Do not generate dates or interpret missing months as zero traffic.
SELECT month_number, month, partition,
       COUNT(*) AS sessions,
       SUM(purchased) AS purchases,
       ROUND(1.0 * SUM(purchased) / COUNT(*), 8) AS purchase_rate
FROM sessions
GROUP BY month_number, month, partition
ORDER BY month_number;
