-- 04_conversion_summary.sql
-- Conversion events joined to campaign metadata,
-- aggregated by channel + conversion_type + device.
-- Useful for attribution breakdowns and funnel analysis.

CREATE OR REPLACE VIEW `media-performance-dashboard.paid_media.conversion_summary` AS

SELECT
  cv.channel,
  cv.conversion_type,
  cv.device,
  c.objective,

  COUNT(*)                    AS conversions,
  SUM(cv.revenue)             AS total_revenue,
  ROUND(AVG(cv.revenue), 2)   AS avg_revenue_per_conversion,

  -- Purchase-only revenue (non-purchase conversions have revenue = 0)
  COUNTIF(cv.conversion_type = 'purchase')        AS purchase_count,
  SUM(IF(cv.conversion_type = 'purchase',
         cv.revenue, 0))                           AS purchase_revenue

FROM `media-performance-dashboard.paid_media.conversions`  AS cv
LEFT JOIN `media-performance-dashboard.paid_media.campaigns` AS c
  USING (campaign_id)

GROUP BY 1, 2, 3, 4
ORDER BY channel, conversion_type, device
