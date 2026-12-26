# JobPilot

AI-powered Career Desk & LinkedIn Assistant built with Python.

## Features
- **Resume Parser & Strict Matcher:** Upload PDF/DOCX/TXT resume and score matching opportunities against your skills and experience.
- **Multi-Source Job Discovery:** Fetches fresh remote/local jobs and generates direct portal search links (LinkedIn, Naukri, Indeed, Wellfound) in Brave Browser.
- **Direct HR & Recruiter Finder:** One-click LinkedIn HR, Talent Acquisition, and Hiring Manager search links + outreach message generator.
- **Application Tracker & Copilot:** Track statuses (`Discovered`, `Shortlisted`, `Applied`, `Interview`, `Offer`, `Rejected`), notes, cover letters, and export to CSV.
- **Daily LinkedIn Post Studio:** Generate resume-aligned text, photo, or video LinkedIn posts with optional morning scheduling.

## Setup
```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python -m jobpilot.gui
```
Set `GEMINI_API_KEY` (and optional `NVIDIA_API_KEY`, `PIXABAY_API_KEY`, `LINKEDIN_ACCESS_TOKEN`) in your environment variables.
