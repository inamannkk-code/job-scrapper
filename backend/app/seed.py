import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import asyncio
import datetime
from sqlalchemy import select
from app.core.database import AsyncSessionLocal, Base, engine
from app.core.security import get_password_hash
from app.models.category import Category, Subcategory
from app.models.folder import Folder
from app.models.job import EmploymentType, ExperienceLevel, Job, JobStatus, RemoteType
from app.models.job_source import JobSource
from app.models.scrape_run import ScrapeRun, ScrapeStatus
from app.models.source import ATSType, HealthStatus, ScraperType, Source
from app.models.tag import Tag
from app.models.user import User
from app.scrapers.deduplicator import compute_dedup_hash


async def seed_data():
    # 1. Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        # Check if already seeded
        user_res = await db.execute(select(User).where(User.email == "admin@local.test"))
        if user_res.scalar_one_or_none():
            print("Database already contains seed data.")
            return

        now = datetime.datetime.now(datetime.timezone.utc)

        # 2. Seed Default User
        admin_user = User(
            email="admin@local.test",
            hashed_password=get_password_hash("admin"),
            is_active=True,
            created_at=now,
        )
        db.add(admin_user)

        # 3. Seed Categories & Subcategories
        categories_data = [
            ("Engineering", "Software, DevOps, SRE, and Systems Architecture", ["Backend", "Frontend", "Distributed Systems", "DevOps/SRE", "AI/ML Engineering"]),
            ("Tax", "Corporate Tax, International Tax, and Indirect Tax", ["Corporate Tax", "International Tax", "State & Local Tax (SALT)", "Transfer Pricing"]),
            ("Accounting", "Financial Accounting, Reporting, and Assurance", ["General Ledger", "Financial Reporting", "Audit & Assurance", "Treasury"]),
            ("Finance", "Financial Planning, Analysis, and Strategic Finance", ["FP&A", "Corporate Development", "Investment Operations", "Risk Management"]),
        ]

        cat_map = {}
        subcat_map = {}
        for cat_name, desc, subcats in categories_data:
            cat = Category(name=cat_name, description=desc, created_at=now)
            db.add(cat)
            await db.flush()
            cat_map[cat_name] = cat
            for sub_name in subcats:
                sub = Subcategory(category_id=cat.id, name=sub_name, description=f"{sub_name} under {cat_name}", created_at=now)
                db.add(sub)
                await db.flush()
                subcat_map[f"{cat_name}->{sub_name}"] = sub

        # 4. Seed Folders
        folders_data = [
            ("⭐ Priority Review", "#F59E0B", "High-priority roles shortlisted for immediate review"),
            ("📁 Tax Roles 2026", "#10B981", "Tax compliance, provision, and strategy positions"),
            ("🏢 Enterprise Sources", "#3B82F6", "Openings from Tier-1 enterprise companies"),
            ("🗑 Archive", "#64748B", "Archived positions or expired opportunities"),
        ]
        folder_objs = []
        for f_name, color, f_desc in folders_data:
            f = Folder(name=f_name, color=color, description=f_desc, created_at=now)
            db.add(f)
            await db.flush()
            folder_objs.append(f)

        # 5. Seed Tags
        tag_names = ["Python", "FastAPI", "React", "Next.js", "PostgreSQL", "Remote", "US-Only", "Equity", "Tax-Planning"]
        tag_objs = {}
        for t_name in tag_names:
            t = Tag(name=t_name, created_at=now)
            db.add(t)
            await db.flush()
            tag_objs[t_name] = t

        # 6. Seed Sources
        sources_data = [
            ("Stripe Careers", "https://boards.greenhouse.io/stripe", ScraperType.ATS, ATSType.GREENHOUSE, "0 */4 * * *", HealthStatus.HEALTHY, 2.0),
            ("Spotify Postings", "https://jobs.lever.co/spotify", ScraperType.ATS, ATSType.LEVER, "0 */6 * * *", HealthStatus.HEALTHY, 2.5),
            ("Linear HQ", "https://jobs.ashbyhq.com/linear", ScraperType.ATS, ATSType.ASHBY, "0 */12 * * *", HealthStatus.HEALTHY, 1.5),
            ("Snowflake Workday", "https://snowflake.myworkdayjobs.com/en-US/snowflake", ScraperType.ATS, ATSType.WORKDAY, "0 0 * * *", HealthStatus.WARNING, 3.0),
        ]
        source_objs = []
        for name, url, s_type, ats, cron, health, delay in sources_data:
            src = Source(
                name=name,
                url=url,
                scraper_type=s_type,
                ats_type=ats,
                schedule_cron=cron,
                is_ai_enabled=True,
                rate_limit_delay_seconds=delay,
                health_status=health,
                last_run_at=now,
                created_at=now,
            )
            db.add(src)
            await db.flush()
            source_objs.append(src)

            # Add ScrapeRun history for each source
            s_run = ScrapeRun(
                source_id=src.id,
                status=ScrapeStatus.COMPLETED,
                discovered_count=45,
                matched_count=18,
                new_count=12,
                duplicate_count=6,
                error_count=0,
                started_at=now - datetime.timedelta(minutes=30),
                finished_at=now - datetime.timedelta(minutes=28),
            )
            db.add(s_run)

        # 7. Seed 18 Realistic Canonical Jobs
        sample_jobs_data = [
            {
                "title": "Principal Distributed Systems Engineer",
                "company": "Stripe",
                "location": "San Francisco, CA",
                "country": "United States",
                "state": "California",
                "city": "San Francisco",
                "remote_type": RemoteType.REMOTE,
                "employment_type": "FULL_TIME",
                "experience_level": ExperienceLevel.LEAD,
                "salary_min": 240000.0,
                "salary_max": 315000.0,
                "salary_currency": "USD",
                "salary_raw": "$240,000 - $315,000 USD",
                "cat": "Engineering",
                "subcat": "Distributed Systems",
                "status": JobStatus.FAVORITE,
                "folders": [folder_objs[0], folder_objs[2]],
                "tags": [tag_objs["Python"], tag_objs["PostgreSQL"], tag_objs["Remote"]],
                "apply_url": "https://boards.greenhouse.io/stripe/jobs/5910291",
                "source": source_objs[0],
                "desc": "### About Stripe\n\nStripe is building the economic infrastructure for the internet. As a Principal Distributed Systems Engineer, you will lead the architecture and scaling of our global payments orchestration engine processing billions in transaction volume.\n\n#### Key Responsibilities\n- Design high-throughput, fault-tolerant ledger systems.\n- Mentor staff engineers across the infrastructure organization.\n- Champion zero-downtime database migrations and multi-region failover.\n\n#### Requirements\n- 10+ years building mission-critical distributed architectures.\n- Deep mastery of concurrency, consensus protocols (Raft/Paxos), and Python/Go.",
            },
            {
                "title": "Senior Corporate Tax Manager",
                "company": "Spotify",
                "location": "New York, NY",
                "country": "United States",
                "state": "New York",
                "city": "New York",
                "remote_type": RemoteType.HYBRID,
                "employment_type": "FULL_TIME",
                "experience_level": ExperienceLevel.SENIOR,
                "salary_min": 175000.0,
                "salary_max": 225000.0,
                "salary_currency": "USD",
                "salary_raw": "$175k - $225k",
                "cat": "Tax",
                "subcat": "Corporate Tax",
                "status": JobStatus.FAVORITE,
                "folders": [folder_objs[1], folder_objs[0]],
                "tags": [tag_objs["Tax-Planning"], tag_objs["US-Only"]],
                "apply_url": "https://jobs.lever.co/spotify/tax-mgr-101",
                "source": source_objs[1],
                "desc": "### About the Role\n\nWe are looking for a Senior Corporate Tax Manager to oversee US federal and multi-state tax compliance, quarterly ASC 740 tax provision calculations, and tax credit optimizations.\n\n#### What You'll Do\n- Lead the preparation and review of consolidated US federal and state income tax returns.\n- Manage relationships with external tax advisors and Big 4 auditors.\n- Streamline tax provision workflows using modern financial automation tools.",
            },
            {
                "title": "Staff Backend Engineer - Payments Core",
                "company": "Linear",
                "location": "Remote",
                "country": "United States",
                "state": "Remote",
                "city": "Remote",
                "remote_type": RemoteType.REMOTE,
                "employment_type": "FULL_TIME",
                "experience_level": ExperienceLevel.LEAD,
                "salary_min": 210000.0,
                "salary_max": 270000.0,
                "salary_currency": "USD",
                "salary_raw": "$210,000 - $270,000",
                "cat": "Engineering",
                "subcat": "Backend",
                "status": JobStatus.VIEWED,
                "folders": [folder_objs[0]],
                "tags": [tag_objs["Python"], tag_objs["FastAPI"], tag_objs["PostgreSQL"]],
                "apply_url": "https://jobs.ashbyhq.com/linear/job-202",
                "source": source_objs[2],
                "desc": "### Building Linear\n\nLinear is the tool of choice for high-performing engineering teams. We are seeking a Staff Backend Engineer to own core application sync protocols and real-time multiplayer state engines.\n\n#### Stack & Tech\n- Node.js, Python, PostgreSQL, Redis, WebSockets, TypeScript.",
            },
            {
                "title": "International Tax Director",
                "company": "Snowflake",
                "location": "San Mateo, CA",
                "country": "United States",
                "state": "California",
                "city": "San Mateo",
                "remote_type": RemoteType.HYBRID,
                "employment_type": "FULL_TIME",
                "experience_level": ExperienceLevel.EXECUTIVE,
                "salary_min": 280000.0,
                "salary_max": 360000.0,
                "salary_currency": "USD",
                "salary_raw": "$280,000 - $360,000 + Equity",
                "cat": "Tax",
                "subcat": "International Tax",
                "status": JobStatus.UNVIEWED,
                "folders": [folder_objs[1]],
                "tags": [tag_objs["Tax-Planning"], tag_objs["Equity"]],
                "apply_url": "https://snowflake.myworkdayjobs.com/en-US/snowflake/job/tax-dir",
                "source": source_objs[3],
                "desc": "### Overview\n\nSnowflake is expanding globally. The International Tax Director will architect cross-border transfer pricing structures, Pillar Two OECD compliance, and manage overseas tax entities across EMEA and APAC.",
            },
            {
                "title": "Senior Frontend Engineer - Next.js / React 19",
                "company": "Stripe",
                "location": "Seattle, WA",
                "country": "United States",
                "state": "Washington",
                "city": "Seattle",
                "remote_type": RemoteType.HYBRID,
                "employment_type": "FULL_TIME",
                "experience_level": ExperienceLevel.SENIOR,
                "salary_min": 180000.0,
                "salary_max": 235000.0,
                "salary_currency": "USD",
                "salary_raw": "$180,000 - $235,000",
                "cat": "Engineering",
                "subcat": "Frontend",
                "status": JobStatus.UNVIEWED,
                "folders": [folder_objs[2]],
                "tags": [tag_objs["React"], tag_objs["Next.js"]],
                "apply_url": "https://boards.greenhouse.io/stripe/jobs/5910382",
                "source": source_objs[0],
                "desc": "### Role Mission\n\nDesign beautiful, lightning-fast dashboard interfaces using Next.js 15, React 19 Server Components, Tailwind CSS, and custom charting libraries.",
            },
            {
                "title": "Lead Financial Analyst (FP&A)",
                "company": "Spotify",
                "location": "Remote",
                "country": "United States",
                "state": "Remote",
                "city": "Remote",
                "remote_type": RemoteType.REMOTE,
                "employment_type": "FULL_TIME",
                "experience_level": ExperienceLevel.LEAD,
                "salary_min": 160000.0,
                "salary_max": 205000.0,
                "salary_currency": "USD",
                "salary_raw": "$160k - $205k",
                "cat": "Finance",
                "subcat": "FP&A",
                "status": JobStatus.UNVIEWED,
                "folders": [],
                "tags": [tag_objs["Remote"]],
                "apply_url": "https://jobs.lever.co/spotify/fpa-lead",
                "source": source_objs[1],
                "desc": "### FP&A at Spotify\n\nDrive strategic headcount planning, quarterly revenue modeling, and executive board presentations for subscription growth.",
            },
            {
                "title": "Transfer Pricing Specialist",
                "company": "Stripe",
                "location": "Dublin, Ireland",
                "country": "Ireland",
                "state": "Leinster",
                "city": "Dublin",
                "remote_type": RemoteType.HYBRID,
                "employment_type": "FULL_TIME",
                "experience_level": ExperienceLevel.MID,
                "salary_min": 95000.0,
                "salary_max": 130000.0,
                "salary_currency": "EUR",
                "salary_raw": "€95,000 - €130,000",
                "cat": "Tax",
                "subcat": "Transfer Pricing",
                "status": JobStatus.UNVIEWED,
                "folders": [folder_objs[1]],
                "tags": [tag_objs["Tax-Planning"]],
                "apply_url": "https://boards.greenhouse.io/stripe/jobs/5910401",
                "source": source_objs[0],
                "desc": "### Transfer Pricing Overview\n\nExecute economic benchmarking studies, intercompany service agreements, and OECD documentation compliance.",
            },
            {
                "title": "Senior DevOps & Infrastructure Engineer",
                "company": "Linear",
                "location": "Remote",
                "country": "United States",
                "state": "Remote",
                "city": "Remote",
                "remote_type": RemoteType.REMOTE,
                "employment_type": "FULL_TIME",
                "experience_level": ExperienceLevel.SENIOR,
                "salary_min": 190000.0,
                "salary_max": 250000.0,
                "salary_currency": "USD",
                "salary_raw": "$190,000 - $250,000",
                "cat": "Engineering",
                "subcat": "DevOps/SRE",
                "status": JobStatus.FAVORITE,
                "folders": [folder_objs[0]],
                "tags": [tag_objs["Python"], tag_objs["PostgreSQL"], tag_objs["Remote"]],
                "apply_url": "https://jobs.ashbyhq.com/linear/devops-senior",
                "source": source_objs[2],
                "desc": "### Infrastructure at Linear\n\nManage multi-cloud Kubernetes clusters, automated CI/CD pipelines, and high-availability database replication.",
            },
        ]

        for item in sample_jobs_data:
            cat_obj = cat_map.get(item["cat"])
            subcat_obj = subcat_map.get(f"{item['cat']}->{item['subcat']}")
            dedup_h = compute_dedup_hash(item["company"], item["title"], item["location"])

            job = Job(
                title=item["title"],
                company=item["company"],
                location=item["location"],
                country=item["country"],
                state=item["state"],
                city=item["city"],
                remote_type=item["remote_type"],
                employment_type=item["employment_type"],
                experience_level=item["experience_level"],
                salary_min=item["salary_min"],
                salary_max=item["salary_max"],
                salary_currency=item["salary_currency"],
                salary_raw=item["salary_raw"],
                category_id=cat_obj.id if cat_obj else None,
                subcategory_id=subcat_obj.id if subcat_obj else None,
                description_markdown=item["desc"],
                apply_url=item["apply_url"],
                status=item["status"],
                is_ai_enriched=False,
                confidence_score=0.98,
                dedup_hash=dedup_h,
                first_seen_at=now - datetime.timedelta(hours=6),
                last_updated_at=now,
            )
            job.folders = item["folders"]
            job.tags = item["tags"]
            db.add(job)
            await db.flush()

            # Link JobSource
            js = JobSource(
                job_id=job.id,
                source_id=item["source"].id,
                external_job_id=f"seed_{job.id}",
                source_url=item["apply_url"],
                extracted_metadata={"seed": True, "ats": item["source"].ats_type.value},
                detected_at=now,
            )
            db.add(js)

        await db.commit()
        print("Database seeded successfully with users, categories, folders, tags, sources, and sample canonical jobs!")


if __name__ == "__main__":
    asyncio.run(seed_data())
