# Michael Page Japan Portal Reference

## Endpoints

1. **Drupal Views AJAX Search Endpoint:**
   - **URL:** `https://www.michaelpage.co.jp/en/views/ajax`
   - **Method:** `GET`
   - **Headers:**
     - `User-Agent`: `Mozilla/5.0 (compatible; michaelpage-jp-cli/1.0)`
     - `X-Requested-With`: `XMLHttpRequest`
     - `Accept`: `application/json, text/javascript, */*; q=0.01`
   - **Query Parameters:**
     - `view_name`: `job_search` (Required)
     - `view_display_id`: `page_1` (Required)
     - `search`: Keyword string (e.g. `QA`, `SDET`, `Automation`)
     - `page`: 0-indexed page number (`0`, `1`, `2`...)
     - `location`: Free-text location filter (optional)

2. **Job Detail Page:**
   - **Pattern:** `https://www.michaelpage.co.jp/job-detail/<title-slug>/ref/<ref-id>?lang=en`
   - **Method:** `GET`
   - **Headers:** `User-Agent: Mozilla/5.0 (compatible; michaelpage-jp-cli/1.0)`

## Markup Anchors

### Search Result Card (`<div class="job-tile search-job-tile">`)
- **Title & URL:** `<div class="job-title"><h3><a href="/job-detail/.../ref/<ref-id>?lang=en">...</a></h3></div>`
- **Location:** `<div class="job-location">...</div>`
- **Salary:** `<div class="job-salary">...</div>`
- **Contract Type:** `<div class="job-contract-type">...</div>`
- **Company Type:** `<div class="job-company-type">...</div>`
- **Summary:** `<div class="job_advert__job-summary-text">...</div>` and `<div class="job_advert__job-desc-bullet-points">...</div>`

### Detail Page (`page-node-type-job-advert`)
- **JSON-LD Schema (`application/ld+json`):**
  - `datePosted`: ISO date (`YYYY-MM-DD`)
  - `title`: Job title
  - `baseSalary`: Structured salary range & currency
  - `jobLocation`: Postal address with locality & country
  - `description`: Plain/HTML summary
- **Semantic Sections:**
  - `job_advert__job-desc-company`: About Our Client
  - `job_advert__job-desc-role`: Job Description / Responsibilities
  - `job_advert__job-desc-candidate`: The Successful Applicant / Candidate Profile
  - `job_advert__job-desc-deal`: What's on Offer / Benefits

