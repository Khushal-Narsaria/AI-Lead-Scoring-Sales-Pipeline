-- name: funnel_by_source
SELECT l.source,
       COUNT(*)                                            AS leads,
       SUM(l.converted = 1)                                AS mqls_to_opp,
       SUM(o.stage = 'Closed Won')                         AS won,
       ROUND(1.0 * SUM(l.converted = 1) / COUNT(*), 4)     AS lead_to_opp_rate,
       ROUND(1.0 * SUM(o.stage = 'Closed Won') / NULLIF(SUM(l.converted = 1), 0), 4) AS opp_win_rate,
       COALESCE(SUM(CASE WHEN o.stage = 'Closed Won' THEN o.amount END), 0) AS won_revenue
FROM leads l LEFT JOIN opportunities o ON o.lead_id = l.lead_id
WHERE l.converted >= 0
GROUP BY l.source ORDER BY lead_to_opp_rate DESC;

-- name: campaign_roi
SELECT s.source, s.spend, f.won_revenue,
       ROUND(1.0 * s.spend / s.leads, 0)                           AS cost_per_lead,
       ROUND(1.0 * s.spend / NULLIF(f.won, 0), 0)                  AS cost_per_win,
       ROUND(1.0 * f.won_revenue / NULLIF(s.spend, 0), 2)          AS roi_multiple
FROM campaign_spend s
JOIN (SELECT l.source, SUM(o.stage = 'Closed Won') AS won,
             COALESCE(SUM(CASE WHEN o.stage = 'Closed Won' THEN o.amount END), 0) AS won_revenue
      FROM leads l LEFT JOIN opportunities o ON o.lead_id = l.lead_id GROUP BY l.source) f ON f.source = s.source
ORDER BY roi_multiple DESC;

-- name: conversion_by_seniority
SELECT seniority, COUNT(*) AS leads, ROUND(AVG(converted), 4) AS conversion_rate
FROM leads WHERE converted >= 0 GROUP BY seniority ORDER BY conversion_rate DESC;

-- name: monthly_trend
SELECT substr(l.created_at, 1, 7) AS month, COUNT(*) AS leads,
       SUM(l.converted = 1) AS opportunities,
       ROUND(1.0 * SUM(l.converted = 1) / COUNT(*), 4) AS conversion_rate
FROM leads l WHERE l.converted >= 0 GROUP BY month ORDER BY month;

-- name: pipeline_velocity
SELECT o.stage,
       COUNT(*) AS deals,
       ROUND(AVG(julianday(o.opened_at) - julianday(l.created_at)), 1) AS days_lead_to_opp,
       ROUND(AVG(julianday(o.closed_at) - julianday(o.opened_at)), 1) AS days_opp_to_close,
       ROUND(AVG(o.amount), 0) AS avg_amount
FROM opportunities o JOIN leads l ON l.lead_id = o.lead_id GROUP BY o.stage;

-- name: score_band_performance
SELECT s.band, COUNT(*) AS leads, ROUND(AVG(l.converted), 4) AS actual_conversion, ROUND(AVG(s.score), 1) AS avg_score
FROM lead_scores s JOIN leads l ON l.lead_id = s.lead_id
WHERE s.split = 'test' GROUP BY s.band ORDER BY s.band;
