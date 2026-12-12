"""Shared fixtures for the labs. Your capstone gets its own conftest.py on Day 6."""
import pytest
from playwright.sync_api import Page

BASE_URL = "http://localhost:8000"


@pytest.fixture
def signed_in(page: Page) -> Page:
    page.goto(BASE_URL)
    page.get_by_label("User").fill("qe.learner")
    page.get_by_label("Password").fill("Welcome@123")
    page.get_by_role("button", name="Sign in").click()
    return page
