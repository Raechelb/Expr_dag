"""Automated screenshot capture script for ExprDAG Optimizer using Playwright + Edge."""

import os
import sys
import time
from playwright.sync_api import sync_playwright

# Ensure UTF-8 output on Windows
sys.stdout.reconfigure(encoding="utf-8")

SCREENSHOTS_DIR = os.path.abspath("screenshots")
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)

def capture_tabs():
    with sync_playwright() as p:
        print("Launching Edge headless...")
        browser = p.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 980})
        page = context.new_page()

        print("Navigating to http://localhost:8501...")
        page.goto("http://localhost:8501")
        page.wait_for_timeout(4000)

        # Locate tabs using role='tab'
        tabs = page.get_by_role("tab").all()
        print(f"Success! Found {len(tabs)} tabs.")

        tab_filenames = [
            "01_tokens_tab.png",
            "02_parse_tree_tab.png",
            "03_dag_tab.png",
            "04_optimization_steps_tab.png",
            "05_optimized_code_tab.png",
            "06_report_tab.png"
        ]

        for idx, tab in enumerate(tabs):
            tab_text = tab.inner_text().strip()
            print(f"Capturing Tab {idx + 1}: {tab_text}")
            tab.click()
            page.wait_for_timeout(2500)

            filename = tab_filenames[idx] if idx < len(tab_filenames) else f"tab_{idx}.png"
            out_path = os.path.join(SCREENSHOTS_DIR, filename)
            page.screenshot(path=out_path, full_page=True)
            print(f" -> Saved {out_path} ({os.path.getsize(out_path)} bytes)")

        # Also capture Step 2 in Optimization Steps
        print("\nCapturing intermediate optimization step snapshot...")
        step_tab = page.get_by_role("tab").nth(3)  # Optimization Steps tab
        step_tab.click()
        page.wait_for_timeout(1500)

        next_btn = page.locator('button:has-text("Next Step")')
        if next_btn.count() > 0 and next_btn.is_enabled():
            next_btn.click()
            page.wait_for_timeout(2000)
            step_path = os.path.join(SCREENSHOTS_DIR, "04b_step_detail.png")
            page.screenshot(path=step_path, full_page=True)
            print(f" -> Saved step detail: {step_path}")

        browser.close()
        print("\nDone capturing all screenshots!")

if __name__ == "__main__":
    capture_tabs()
