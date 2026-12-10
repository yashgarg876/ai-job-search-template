# TEKsystems Japan Endpoint & URL Reference

- **Portal Domain:** `https://jobs.en-jp.teksystems.com` (English interface for TEKsystems Japan / Allegis Group Japan KK).
- **Japanese Portal Domain:** `https://jobs.jp-jp.teksystems.com`
- **Corporate Info:** `https://www.teksystems.com/en-jp` / `https://www.teksystems.com/ja-jp`

## Dynamic Search Endpoint

TEKsystems Japan uses SnapHop recruiting portal software. The search endpoint path is dynamically rendered in the homepage HTML `<form class="form-search" id="jobSearchForm" action="(/l/recruiting/jobsearchaction/[^"]+)" method="get">`.

- **Action pattern:** `/l/recruiting/jobsearchaction/<portalId>/<sessionId>/false`
- **Method:** `GET`
- **Query Parameters:**
  - `term`: search query keyword (e.g. `QA`, `SDET`, `Java`, `Automation`)
  - `page`: 1-based page index (`page=1`, `page=2`, etc. 30 results per page)
  - `sort`: optional sort order

## Card Markup Anchors

- **Job Card Container:** `<li class="infinitescroll-item">`
- **Job Title:** `<span class="span10 job-name">...</span>`
- **Job Path & URL:** `<a href="(/job/[^"?]+)">`
- **Location:** `<strong class="local">Location:\s*<\/strong>\s*([^<]+)`
- **Date Posted:** `<strong class="local"\s*>Date Posted:\s*<\/strong>\s*([0-9/]+)` (format `DD/MM/YYYY`)
- **Job ID:** trailing UUID in URL (e.g. `b4d7c091-c949-11f1-ab76-02420a6c7775`)

## Detail Page Pattern

- **URL:** `https://jobs.en-jp.teksystems.com/job/<slug>/<id>` (or `https://jobs.en-jp.teksystems.com/job/view/<id>`)
- **Metadata:** Schema.org JSON-LD `<script type="application/ld+json">` with `@type: "JobPosting"` containing `title`, `description`, `hiringOrganization`, `jobLocation`, `datePosted`, `validThrough`, `employmentType`.
