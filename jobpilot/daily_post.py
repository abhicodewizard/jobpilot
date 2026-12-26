"""Run by Windows Task Scheduler to prepare the morning LinkedIn post."""
from . import gui, linkedin_post

cfg = gui.load_cfg()
linkedin_post.generate_post(cfg, gui.get_resume_text(cfg), cfg.get("daily_post_type", "photo"))
