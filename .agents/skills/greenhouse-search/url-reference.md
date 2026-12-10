# Greenhouse Job Boards URL Reference

## Overview

Greenhouse is a cloud-based ATS hosting company job boards under:
- `https://job-boards.greenhouse.io/{board_token}`
- `https://boards.greenhouse.io/{board_token}`

## Official Public API Endpoints

Greenhouse provides public, unauthenticated REST API endpoints for career boards:

### 1. Board Job Listings
- **Endpoint:** `GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs`
- **Optional Query Parameter:** `?content=true` (embeds full job description, departments, and offices)
- **Response Format:**
```json
{
  "jobs": [
    {
      "id": 5426468004,
      "title": "Software Engineer in Test",
      "absolute_url": "https://boards.greenhouse.io/figma/jobs/5426468004",
      "location": { "name": "San Francisco, CA • Remote" },
      "updated_at": "2026-07-22T05:37:08-04:00",
      "departments": [{ "id": 123, "name": "Engineering" }],
      "offices": [{ "id": 456, "name": "San Francisco", "location": "San Francisco, CA" }],
      "content": "..."
    }
  ]
}
```

### 2. Single Job Posting Detail
- **Endpoint:** `GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs/{id}`
- **Response:**
  Returns full job object with metadata, departments, offices, questions, and HTML `content`.

## Web View URL Patterns

- **New Greenhouse Job Boards URL:** `https://job-boards.greenhouse.io/{board_token}/jobs/{id}`
- **Legacy Boards URL:** `https://boards.greenhouse.io/{board_token}/jobs/{id}`
- **Direct Application Anchor:** `https://job-boards.greenhouse.io/{board_token}/jobs/{id}#app`
