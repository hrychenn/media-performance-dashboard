-- 03_anomaly_flags.sql
-- Flags three anomaly types for QA:
--   zero_spend    — spend = 0 (billing gap / tracking outage)
--   cpc_spike     — CPC > 2× the campaign's trailing 30-day average CPC
--   ctr_drop      — CTR < 50% of the campaign's trailing 30-day average CTR

CREATE OR REPLACE VIEW `media-performance-dashboard.paid_media.anomaly_flags` AS

WITH rolling AS (
  SELECT
    date,
    campaign_id,
    channel,
    spend,
    clicks,
    impressions,
    SAFE_DIVIDE(spend,       clicks)       AS cpc,
    SAFE_DIVIDE(clicks,      impressions)  AS ctr,

    -- 30-day trailing averages (excludes the current row via ROWS BETWEEN)
    AVG(SAFE_DIVIDE(spend,  clicks))
      OVER (
        PARTITION BY campaign_id
        ORDER BY date
        ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
      )                                    AS avg_cpc_30d,

    AVG(SAFE_DIVIDE(clicks, impressions))
      OVER (
        PARTITION BY campaign_id
        ORDER BY date
        ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
      )                                    AS avg_ctr_30d

  FROM `media-performance-dashboard.paid_media.daily_performance`
),

flagged AS (
  SELECT
    date,
    campaign_id,
    channel,
    spend,
    impressions,
    clicks,
    ROUND(cpc, 4)         AS cpc,
    ROUND(ctr, 4)         AS ctr,
    ROUND(avg_cpc_30d, 4) AS avg_cpc_30d,
    ROUND(avg_ctr_30d, 4) AS avg_ctr_30d,

    -- Flag logic
    (spend = 0)                                          AS flag_zero_spend,
    (cpc > 2 * avg_cpc_30d AND avg_cpc_30d IS NOT NULL) AS flag_cpc_spike,
    (ctr < 0.5 * avg_ctr_30d AND avg_ctr_30d IS NOT NULL) AS flag_ctr_drop

  FROM rolling
)

SELECT
  date,
  campaign_id,
  channel,
  spend,
  impressions,
  clicks,
  cpc,
  ctr,
  avg_cpc_30d,
  avg_ctr_30d,
  flag_zero_spend,
  flag_cpc_spike,
  flag_ctr_drop,

  -- Human-readable label (may contain multiple flags)
  ARRAY_TO_STRING(
    ARRAY(
      SELECT flag FROM UNNEST([
        IF(flag_zero_spend, 'zero_spend', NULL),
        IF(flag_cpc_spike,  'cpc_spike',  NULL),
        IF(flag_ctr_drop,   'ctr_drop',   NULL)
      ]) AS flag
      WHERE flag IS NOT NULL
    ),
    ', '
  ) AS flag_types

FROM flagged
WHERE flag_zero_spend OR flag_cpc_spike OR flag_ctr_drop
ORDER BY date, campaign_id
