-- 01_core_metrics.sql
-- Daily campaign metrics view.
-- Recomputes all KPIs from raw counts so the view stays correct
-- even if the upstream CSV values are stale or zeroed.

CREATE OR REPLACE VIEW `media-performance-dashboard.paid_media.core_metrics` AS

SELECT
  p.date,
  p.campaign_id,
  c.campaign_name,
  p.channel,
  c.objective,

  -- Raw signals
  p.spend,
  p.impressions,
  p.clicks,
  p.conversions,
  p.revenue,

  -- Derived KPIs (NULL-safe: avoid division by zero)
  SAFE_DIVIDE(p.clicks,       p.impressions)  AS ctr,
  SAFE_DIVIDE(p.spend,        p.clicks)       AS cpc,
  SAFE_DIVIDE(p.spend,        p.impressions)
    * 1000                                    AS cpm,
  SAFE_DIVIDE(p.conversions,  p.clicks)       AS cvr,
  SAFE_DIVIDE(p.spend,        p.conversions)  AS cpl,
  SAFE_DIVIDE(p.revenue,      p.spend)        AS roas

FROM `media-performance-dashboard.paid_media.daily_performance` AS p
LEFT JOIN `media-performance-dashboard.paid_media.campaigns`    AS c
  USING (campaign_id)
