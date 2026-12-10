# Japan Dev URL Reference & Parsing Anchors

## Endpoints

### 1. Job Search & Listings
- **URL:** `https://japan-dev.com/jobs`
- **Method:** `GET`
- **Headers:** Honest UA `Mozilla/5.0 (compatible; japandev-cli/1.0)`
- **Markup Structure:**
  - Card container: `<div class="job-item__inner">`
  - Title: `<a class="job-item__title">...</a>`
  - URL: `href="/jobs/<company>/<slug>"`
  - Company: `<img alt="<company>"`
  - Salary: `¥<min> ~ ¥<max>`
  - Tags: `<span>Apply from Abroad</span>`, `<span>Partial Remote</span>`, `<span>🇯🇵 Residents Only</span>`, `<span>Japanese Required</span>`

### 2. Job Detail
- **URL:** `https://japan-dev.com/jobs/<company>/<slug>`
- **Method:** `GET`
- **Schema:** Embedded `<script type="application/ld+json">` with `@type: JobPosting`.
  - `title`: Job title
  - `hiringOrganization.name`: Company name
  - `datePosted`: ISO date string
  - `validThrough`: ISO date string (application deadline)
  - `description`: Full HTML description
