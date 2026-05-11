-- 02_channel_weekly.sql
-- Channel × ISO-week rollup — primary Looker Studio data source.
-- ISO week starts on Monday; use DATE_TRUNC for consistent week boundaries.

CREATE OR REPLACE VIEW `media-performance-dashboard.paid_media.channel_weekly` AS

SELECT
  DATE_TRUNC(date, ISOWEEK)                        AS week_start,
  EXTRACT(ISOWEEK FROM date)                        AS iso_week,
  EXTRACT(YEAR   FROM date)                         AS year,
  channel,

  -- Volume
  SUM(spend)                                        AS spend,
  SUM(impressions)                                  AS impressions,
  SUM(clicks)                                       AS clicks,
  SUM(conversions)                                  AS conversions,
  SUM(revenue)                                      AS revenue,

  -- Blended KPIs (computed from weekly totals, not averaged from daily rows)
  SAFE_DIVIDE(SUM(clicks),       SUM(impressions))  AS ctr,
  SAFE_DIVIDE(SUM(spend),        SUM(clicks))       AS cpc,
  SAFE_DIVIDE(SUM(spend),        SUM(impressions))
    * 1000                                          AS cpm,
  SAFE_DIVIDE(SUM(conversions),  SUM(clicks))       AS cvr,
  SAFE_DIVIDE(SUM(spend),        SUM(conversions))  AS cpl,
  SAFE_DIVIDE(SUM(revenue),      SUM(spend))        AS roas

FROM `media-performance-dashboard.paid_media.daily_performance`
GROUP BY 1, 2, 3, 4
ORDER BY week_start, channel
