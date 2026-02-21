from datetime import datetime
from typing import Optional
from sqlalchemy import Integer, String, Boolean, DateTime, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.database import Base


class UserProfile(Base):
    __tablename__ = "user_profile"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False, default="")
    email: Mapped[str] = mapped_column(String, nullable=False, default="")
    phone: Mapped[str] = mapped_column(String, default="")
    location: Mapped[str] = mapped_column(String, default="")
    linkedin_url: Mapped[str] = mapped_column(String, default="")
    resume_path: Mapped[str] = mapped_column(String, default="")
    skills: Mapped[str] = mapped_column(Text, default="[]")          # JSON array string
    years_experience: Mapped[int] = mapped_column(Integer, default=0)
    cover_letter_template: Mapped[str] = mapped_column(Text, default="")


class SearchConfig(Base):
    __tablename__ = "search_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_titles: Mapped[str] = mapped_column(Text, default='["Software Engineer"]')   # JSON
    locations: Mapped[str] = mapped_column(Text, default='["Remote"]')               # JSON
    keywords: Mapped[str] = mapped_column(Text, default="[]")                        # JSON
    exclude_keywords: Mapped[str] = mapped_column(Text, default="[]")                # JSON
    min_salary: Mapped[int] = mapped_column(Integer, default=0)
    remote_only: Mapped[bool] = mapped_column(Boolean, default=False)
    platforms: Mapped[str] = mapped_column(Text, default='["indeed","linkedin","greenhouse","lever"]')  # JSON
    location_scope: Mapped[str] = mapped_column(String, default="any")   # "any" | "us_only" | "international"
    target_companies: Mapped[str] = mapped_column(Text, default="[]")    # JSON array of company slugs


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("platform", "external_id", name="uq_platform_job"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    platform: Mapped[str] = mapped_column(String, nullable=False)       # indeed | linkedin | greenhouse | lever
    external_id: Mapped[str] = mapped_column(String, nullable=False)    # platform's own job ID
    title: Mapped[str] = mapped_column(String, default="")
    company: Mapped[str] = mapped_column(String, default="")
    location: Mapped[str] = mapped_column(String, default="")
    description: Mapped[str] = mapped_column(Text, default="")
    salary_text: Mapped[str] = mapped_column(String, default="")
    url: Mapped[str] = mapped_column(String, default="")
    score: Mapped[int] = mapped_column(Integer, default=0)              # 0–100 relevance
    status: Mapped[str] = mapped_column(String, default="new")          # new | approved | rejected
    min_experience: Mapped[int] = mapped_column(Integer, nullable=True, default=None)  # minimum years required
    found_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    application: Mapped["Application"] = relationship("Application", back_populates="job", uselist=False, lazy="selectin")


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("job_id", name="uq_application_job"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(Integer, ForeignKey("jobs.id"), nullable=False)
    status: Mapped[str] = mapped_column(String, default="queued")       # queued | applying | applied | failed
    applied_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    error_log: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")

    job: Mapped["Job"] = relationship("Job", back_populates="application", lazy="selectin")
