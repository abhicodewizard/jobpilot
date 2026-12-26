"""Brave Browser integration: opens JobPilot, apply links, and direct HR/Recruiter links in Brave."""
import os
import subprocess
import urllib.parse
import webbrowser

def _find(*parts):
    for env in ("LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)"):
        base = os.environ.get(env)
        if base and os.path.exists(os.path.join(base, *parts)):
            return os.path.join(base, *parts)
    return None


def brave_exe():
    return _find("BraveSoftware", "Brave-Browser", "Application", "brave.exe")


def browser_exe():
    return (brave_exe() or _find("Google", "Chrome", "Application", "chrome.exe")
            or _find("Microsoft", "Edge", "Application", "msedge.exe"))


def brave_available():
    return bool(brave_exe())


def open_in_brave(url):
    exe = browser_exe()
    if not url or not exe:
        return False
    subprocess.Popen([exe, url])
    return True


def open_app_in_brave(url):
    exe = browser_exe()
    if exe:
        subprocess.Popen([exe, f"--app={url}", "--window-size=1360,840"])
    else:
        webbrowser.open(url)


def hr_links_for_job(company, title=""):
    comp = (company or "").strip()
    role = (title or "").strip()
    q_hr = urllib.parse.quote_plus(f"HR Recruiter {comp}")
    q_ta = urllib.parse.quote_plus(f"Talent Acquisition {comp}")
    q_comp = urllib.parse.quote_plus(comp)
    q_mail = urllib.parse.quote_plus(f'"{comp}" HR recruiter email careers')
    q_role_hr = urllib.parse.quote_plus(f"Hiring Manager {role} {comp}")
    return [
        {"label": "LinkedIn HR / Recruiters", "url": f"https://www.linkedin.com/search/results/people/?keywords={q_hr}"},
        {"label": "Talent Acquisition Team", "url": f"https://www.linkedin.com/search/results/people/?keywords={q_ta}"},
        {"label": "Hiring Manager Search", "url": f"https://www.linkedin.com/search/results/people/?keywords={q_role_hr}"},
        {"label": "Company LinkedIn Page", "url": f"https://www.linkedin.com/search/results/companies/?keywords={q_comp}"},
        {"label": "HR Email & Careers Page", "url": f"https://www.google.com/search?q={q_mail}"},
    ]
