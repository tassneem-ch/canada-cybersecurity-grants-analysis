# Dashboard Specification

## 1. Product goal

A public, bilingual (EN/FR), accessible dashboard that answers:

- How much Canadian cybersecurity research funding is visible, by whom and for what?
- Which institutions, researchers and regions receive it?
- Which topics are growing?
- How complete and trustworthy is the underlying data?

The dashboard is a view over the database. It does not replace the workbook or
the methodology.

## 2. MVP — Streamlit

**Timeline:** 2–3 weeks after the analysis notebooks.
**Deployment:** Streamlit Community Cloud.
**Data:** read-only SQLite snapshot or a small Postgres instance.

### Pages

1. **Overview**
   - headline cards: projects, award records, preferred total, years covered;
   - funding trend line;
   - top funders and categories;
   - data-quality callout.
2. **Funding trends**
   - filter by funder, year, amount type, category;
   - nominal and indexed series;
   - download filtered CSV.
3. **Institutions**
   - sortable table and bar chart;
   - province filter and map;
   - concentration metrics (HHI, top-10 share).
4. **Categories**
   - category treemap/bar;
   - growth over time;
   - emerging-topic callouts.
5. **Project explorer**
   - full-text search on title/abstract;
   - filters: funder, year, province, category, verification level;
   - project detail with awards, researchers and source links.
6. **Data quality**
   - coverage matrix by source/year;
   - missing amounts/institutions;
   - blocked and partial sources.
7. **Methodology**
   - amount types, deduplication, evidence levels, limitations, citation.

## 3. Production — Next.js + FastAPI

**Timeline:** 4–6 weeks after the MVP.
**Stack:** Next.js/React + TypeScript, FastAPI, PostgreSQL (Supabase/Neon),
Plotly or Recharts, Tailwind CSS.

### Architecture

```
PostgreSQL  ←  ingestion pipeline (GitHub Actions)
     ↑
  FastAPI  ←  read-only query layer, caching, pagination
     ↑
 Next.js   ←  SSR/ISR pages, EN/FR locales, charts
```

### API surface

- `GET /api/summary`
- `GET /api/trends?funder=&year=&category=`
- `GET /api/institutions?province=`
- `GET /api/projects?q=&page=&page_size=`
- `GET /api/projects/{id}`
- `GET /api/coverage`

## 4. UX and accessibility

- WCAG 2.1 AA contrast and keyboard navigation.
- Responsive from 360 px to desktop.
- EN/FR locale switcher; preserve source-language titles.
- Every chart has a table alternative and a plain-language caption.
- No login for public data; no tracking beyond privacy-friendly analytics.
- Deep links encode filters in the URL.

## 5. Performance

- Cache summary endpoints for 5–15 minutes.
- Paginate project search (50 rows default).
- Pre-aggregate trend tables during ingestion.
- Target: first contentful paint < 2.5 s on a mid-range mobile connection.

## 6. Data freshness

- A visible “data snapshot” date and commit hash.
- A changelog page for source/coverage changes.
- Scheduled refresh with a manual approval step before publishing.

## 7. Definition of done

- Public URL with all seven pages.
- EN/FR switching works for UI labels.
- Lighthouse accessibility ≥ 95 and performance ≥ 85 on the overview page.
- Methodology page links to `ROADMAP.md`, `docs/ANALYSIS_PLAN.md` and the workbook.
- No undisclosed amount is rendered as zero.
