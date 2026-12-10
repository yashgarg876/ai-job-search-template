# TokyoDev URL Reference & Parsing Anchors

## Endpoints

### 1. Job Search
- **URL:** `https://www.tokyodev.com/jobs`
- **Method:** `GET`
- **Headers:** Honest UA `Mozilla/5.0 (compatible; tokyodev-cli/1.0)`
- **Query Parameters:**
  - `query[]`: Keyword search string
  - `category[]`: Role category (`quality-assurance`, `backend-development`, etc.)
  - `applicant_location[]`: `apply_from_abroad` or `japan_residents_only`
  - `salary`: Minimum salary in JPY
  - `japanese_level[]`: `none`, `conversational`, `business`, `fluent`, `native`

### 2. Job Detail
- **URL:** `https://www.tokyodev.com/companies/<company_id>/jobs/<job_slug>`
- **Method:** `GET`
- **Schema:** Embedded `<script type="application/ld+json">` with `@type: JobPosting`.
  - `title`: Job title
  - `hiringOrganization.name`: Company name
  - `datePosted`: ISO date string
  - `validThrough`: ISO date string
  - `description`: HTML job description with responsibilities and requirements

## HTML Anchors
- Company block: `<li id="company_<slug>">`
- Company name: `<h3 ...>...</h3>` or `<a href="/companies/<slug>">...</a>`
- Job link & title: `<a href="/companies/<slug>/jobs/<job-slug>">...</a>`
- Tags: `href="/jobs/<filter-name>">...</a>`
- Salary: `href="/jobs/salary-data">...</a>`
