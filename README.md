# JobPilot

A desktop job-search assistant for freshers in India, built with Python. It shows only jobs that fit your resume, tracks applications, drafts cover letters and publishes LinkedIn posts after you approve them.

![Jobs screen](docs/jobs.png)
![Dark mode](docs/dark.png)

*Screenshots use sample data.*

## Features
- Strict matching on role, experience, location and resume skills
- India jobs with full descriptions (JSearch), plus Remotive, RemoteOK and Arbeitnow
- Application tracker with statuses, notes and CSV export
- AI cover letters (Gemini, with NVIDIA fallback)
- HR email/phone shown only when the job post contains it
- LinkedIn post with photo: preview, confirm, publish

## Setup (Windows)
1. Install Python 3.10+ and clone this repo.
2. Run:
```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python -m jobpilot.gui
```
3. Upload your resume in the app.

## API keys
Set with `setx NAME "value"`, then restart the app.

| Variable | Used for |
|---|---|
| `GEMINI_API_KEY` | Matching, cover letters, posts |
| `JSEARCH_API_KEY` | India jobs ([free key](https://app.openwebninja.com/api/jsearch)) |
| `PIXABAY_API_KEY` | Post photos |
| `NVIDIA_API_KEY` | Optional AI fallback |

For LinkedIn, create an app at [LinkedIn Developers](https://www.linkedin.com/developers/apps), add *Share on LinkedIn* and *Sign In with LinkedIn using OpenID Connect*, add the redirect URL `http://localhost:8766/linkedin/callback`, then use **Connect with LinkedIn** in the app.

Never commit the `data/` folder: it holds your tokens.

## Tests
```powershell
python -m unittest discover -s tests -t .
```

## Windows .exe (no Python needed)
Download `JobPilot.exe` from the Releases page, put it in its own folder and run it. Your data and settings are saved in that folder. Brave, Chrome or Edge is required.

To build it yourself, double-click `build.bat`. Pushing a tag such as `v1.0` builds and publishes the `.exe` through GitHub Actions.
