import pytest


@pytest.mark.asyncio
async def test_extension_status(client):
    response = await client.get("/api/v1/extension/status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "connected"
    assert "Universal Job Capture Ingestion API" in data["service"]
    assert "version" in data


@pytest.mark.asyncio
async def test_extension_ingest_and_deduplication(client, db_session):
    payload = {
        "source": {
            "url": "https://careers.example.com/search",
            "domain": "careers.example.com"
        },
        "capture_type": "listing",
        "jobs": [
            {
                "title": "Lead Platform Engineer",
                "company": "Acme Cloud",
                "location": "San Francisco, CA",
                "salary": "$180,000 - $220,000",
                "job_url": "https://careers.example.com/job/101",
                "employment_type": "Full-time",
                "remote_type": "REMOTE",
                "description": "Building next-gen developer platforms."
            },
            {
                "title": "Senior Staff Backend Engineer",
                "company": "Acme Cloud",
                "location": "New York, NY",
                "salary": "$200,000 - $250,000",
                "job_url": "https://careers.example.com/job/102",
                "employment_type": "Full-time",
                "remote_type": "HYBRID",
                "description": "High-throughput distributed systems in Python and Go."
            }
        ]
    }

    # First ingest: both should be created
    resp1 = await client.post("/api/v1/extension/ingest", json=payload)
    assert resp1.status_code == 200
    data1 = resp1.json()
    assert data1["received"] == 2
    assert data1["created"] == 2
    assert data1["duplicates"] == 0
    assert len(data1["job_ids"]) == 2

    # Second ingest of the exact same payload: both should be identified as duplicates
    resp2 = await client.post("/api/v1/extension/ingest", json=payload)
    assert resp2.status_code == 200
    data2 = resp2.json()
    assert data2["received"] == 2
    assert data2["created"] == 0
    assert data2["duplicates"] == 2


@pytest.mark.asyncio
async def test_extension_ai_extract_fallback(client):
    extract_req = {
        "source_url": "https://careers.example.com/jobs/devops-architect",
        "page_title": "Senior DevOps Architect - CloudTech",
        "content": "CloudTech is looking for a Senior DevOps Architect in Austin, TX. Compensation: $160,000. Responsibilities include Terraform, Kubernetes, and AWS infrastructure."
    }

    resp = await client.post("/api/v1/extension/ai-extract", json=extract_req)
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] is not None
    assert data["apply_url"] == "https://careers.example.com/jobs/devops-architect"
    assert "description" in data


@pytest.mark.asyncio
async def test_extension_download_zip(client):
    resp = await client.get("/api/v1/extension/download")
    assert resp.status_code == 200
    assert resp.headers.get("content-type") == "application/zip"
    assert "attachment" in resp.headers.get("content-disposition", "")
    assert len(resp.content) > 1000  # Zip file has real content
    
    # Check that it's a valid zip containing manifest.json
    import io, zipfile
    zf = zipfile.ZipFile(io.BytesIO(resp.content))
    namelist = zf.namelist()
    assert "manifest.json" in namelist
    assert any("popup" in name for name in namelist)
    assert any("content" in name for name in namelist)
    assert any("background" in name for name in namelist)


@pytest.mark.asyncio
async def test_extension_get_sources(client, db_session):
    resp = await client.get("/api/v1/extension/sources")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)


@pytest.mark.asyncio
async def test_extension_ingest_with_domain_source_match(client, db_session):
    from app.models.source import Source, ScraperType, ATSType

    # Create a preexisting source with a custom name
    source = Source(
        name="Find Remote Accounting Jobs",
        custom_name="Find Remote Accounting Jobs",
        url="https://findremoteaccountingjobs.com",
        domain="findremoteaccountingjobs.com",
        scraper_type=ScraperType.GENERIC,
        ats_type=ATSType.GENERIC,
    )
    db_session.add(source)
    await db_session.commit()
    await db_session.refresh(source)

    # Ingest jobs with matching domain
    payload = {
        "source": {
            "url": "https://findremoteaccountingjobs.com/search?page=1",
            "domain": "findremoteaccountingjobs.com"
        },
        "capture_type": "listing",
        "jobs": [
            {
                "title": "Senior Tax Accountant",
                "company": "KPMG",
                "location": "Remote",
                "job_url": "https://findremoteaccountingjobs.com/job/tax-1",
                "description": "Full tax planning and filing responsibilities."
            }
        ]
    }

    resp = await client.post("/api/v1/extension/ingest", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["created"] == 1

    # Verify that get_sources returns our custom name
    sources_resp = await client.get("/api/v1/extension/sources")
    assert sources_resp.status_code == 200
    sources_data = sources_resp.json()
    matched = [s for s in sources_data if s["id"] == source.id]
    assert len(matched) == 1
    assert matched[0]["name"] == "Find Remote Accounting Jobs"

@pytest.mark.asyncio
async def test_extension_site_profile_learning(client):
    extract_req = {
        "source_url": "https://customjobsite.com/careers/lead-dev",
        "page_title": "Lead Software Developer - CustomJobSite",
        "content": "CustomJobSite is hiring a Lead Software Developer in Chicago, IL. Salary: $170,000. Stack: Python, FastAPI, React.",
        "html_snippet": "<div class='job-container'><h1 class='job-title'>Lead Software Developer</h1><div class='job-description'>Stack: Python, FastAPI</div></div>",
        "save_script": True
    }

    resp = await client.post("/api/v1/extension/ai-extract", json=extract_req)
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] is not None
    assert data["extracted_via"] in ["ai", "deterministic_fallback"]

    # Verify that site-profile endpoint returns saved profile for domain
    profile_resp = await client.get("/api/v1/extension/site-profile?domain=customjobsite.com")
    assert profile_resp.status_code == 200
    profile_data = profile_resp.json()
    assert profile_data["found"] is True
    assert profile_data["domain"] == "customjobsite.com"
    assert "listing" in profile_data["profile"]
