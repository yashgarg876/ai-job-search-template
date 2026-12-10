# Ascendion Endpoint & URL Reference

- **Portal Domain:** `https://jobs.ascendion.com` (Official careers portal powered by Eightfold AI).
- **Corporate Website:** `https://ascendion.com`
- **ATS Backend:** Eightfold AI PCSX API (`https://jobs.ascendion.com/api/pcsx/*`).

## API Endpoints

### 1. Job Search Endpoint
- **URL:** `https://jobs.ascendion.com/api/pcsx/search`
- **Method:** `GET`
- **Query Parameters:**
  - `domain`: `ascendion.com` (required)
  - `query`: Keyword string (e.g. `SDET`, `QA`, `Automation`, `Java`, `Python`)
  - `location`: Location filter (e.g. `Bangalore`, `Remote`, `Hyderabad`, `Pune`, `Chennai`)
  - `work_location_option`: Work mode filter (`onsite`, `hybrid`, `remote_local`)
  - `start`: 0-based result offset
  - `limit`: Number of results to return (Eightfold caps at 100 per request)

### 2. Job Detail Endpoint
- **URL:** `https://jobs.ascendion.com/api/pcsx/position_details`
- **Method:** `GET`
- **Query Parameters:**
  - `domain`: `ascendion.com` (required)
  - `position_id`: Numeric position identifier (e.g. `1970324837507063`)

## URL Structure & Page Patterns

- **Position Web Page:** `https://jobs.ascendion.com/careers/job/<positionId>`
- **Direct Candidate Application:** Handled on-page via Eightfold modal or external redirect.

## Response Payload Structure

### Search Item (`data.positions[]`):
- `id`: Numeric job identifier (int/string)
- `name`: Job title string
- `locations`: Array of location strings (e.g. `["Bangalore, Karnataka, India", "Hyderabad, Telangana, India"]`)
- `postedTs`: Seconds since UNIX epoch (e.g. `1727280000`)
- `positionUrl`: Relative URL path (e.g. `/careers/job/1970324837507063`)
- `workLocationOption`: Work mode (`onsite`, `hybrid`, `remote_local`)
- `displayJobId`: Internal ATS job requisition ID (e.g. `50340968`)

### Detail Item (`data`):
- Inherits search item fields
- `jobDescription`: Rich HTML text containing responsibilities, qualifications, and domain requirements
- `department`: Department name (if provided)
- `atsJobId`: Internal ATS identifier
