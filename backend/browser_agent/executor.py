"""Headless Playwright executor with mock / fixture / live modes."""

from __future__ import annotations

import re
import threading
import time
from contextlib import contextmanager
from typing import Any, Iterator, Literal
from urllib.parse import urljoin

from django.conf import settings

from browser_agent.action_audit import record_browser_action
from browser_agent.actions import AgentAction, validate_agent_action
from browser_agent.security import (
    BrowserSecurityError,
    BrowserSecurityPolicy,
    assert_chromium_session_allowed,
    validate_navigation_url,
    validate_redirect,
)

ExecutionMode = Literal["mock", "fixture", "live"]

_concurrency_semaphore: threading.Semaphore | None = None
_semaphore_lock = threading.Lock()


def _semaphore() -> threading.Semaphore:
    global _concurrency_semaphore
    with _semaphore_lock:
        if _concurrency_semaphore is None:
            _concurrency_semaphore = threading.Semaphore(settings.BROWSER_MAX_CONCURRENCY)
        return _concurrency_semaphore


class BrowserExecutor:
    """Controlled browser actions. Headless Chromium only for fixture/live."""

    def __init__(
        self,
        policy: BrowserSecurityPolicy | None = None,
        *,
        mode: ExecutionMode | None = None,
        mock_mode: bool | None = None,
        job_id: str = "",
        run_id: str = "",
    ):
        # Backward compatible: mock_mode=True forces mock
        if mode is None:
            if mock_mode is True or (mock_mode is None and not getattr(settings, "BROWSER_FIXTURE_MODE", False) and not settings.ALLOW_LIVE_PORTAL):
                mode = "mock"
            elif getattr(settings, "BROWSER_FIXTURE_MODE", False) and not settings.ALLOW_LIVE_PORTAL:
                mode = "fixture"
            elif settings.ALLOW_LIVE_PORTAL:
                mode = "live"
            else:
                mode = "mock"
        if mock_mode is True:
            mode = "mock"

        self.mode: ExecutionMode = mode
        self.mock_mode = mode == "mock"
        self.policy = policy or BrowserSecurityPolicy.from_settings()
        if mode == "fixture":
            self.policy.fixture_mode = True
        self.navigation_depth = 0
        self.started_at = time.monotonic()
        self._browser = None
        self._context = None
        self._page = None
        self._pw = None
        self.last_screenshot: bytes | None = None
        self.diagnostics: dict[str, Any] = {"execution_mode": mode}
        self.job_id = job_id
        self.run_id = run_id

    def _check_limits(self) -> None:
        elapsed = time.monotonic() - self.started_at
        if elapsed > self.policy.max_execution_seconds:
            raise BrowserSecurityError("Maximum execution duration exceeded")
        if self.navigation_depth > self.policy.max_navigation_depth:
            raise BrowserSecurityError("Maximum navigation depth exceeded")

    @contextmanager
    def session(self) -> Iterator[BrowserExecutor]:
        if self.mode == "mock":
            yield self
            self.cleanup()
            return

        assert_chromium_session_allowed(
            fixture_mode=self.mode == "fixture",
            live_mode=self.mode == "live",
        )
        if not self.policy.headless_only or not settings.BROWSER_HEADLESS:
            raise BrowserSecurityError("Headless mode required")

        acquired = _semaphore().acquire(timeout=5)
        if not acquired:
            raise BrowserSecurityError("Browser concurrency limit reached")
        try:
            from playwright.sync_api import sync_playwright

            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(headless=True)
            # Isolated context: no shared cookies/storage across jobs
            self._context = self._browser.new_context(
                accept_downloads=self.policy.allow_downloads,
                java_script_enabled=True,
            )
            self._page = self._context.new_page()
            self._page.set_default_timeout(min(30_000, self.policy.max_execution_seconds * 1000))

            def _on_download(_download):  # noqa: ANN001
                if not self.policy.allow_downloads:
                    raise BrowserSecurityError("Downloads are restricted")

            self._page.on("download", _on_download)
            yield self
        finally:
            self.cleanup()
            _semaphore().release()

    def cleanup(self) -> None:
        for attr in ("_page", "_context", "_browser"):
            obj = getattr(self, attr, None)
            if obj is not None:
                try:
                    obj.close()
                except Exception:  # noqa: BLE001
                    pass
                setattr(self, attr, None)
        if self._pw is not None:
            try:
                self._pw.stop()
            except Exception:  # noqa: BLE001
                pass
            self._pw = None

    def execute(self, action: AgentAction | dict[str, Any], *, mock_state: dict[str, Any] | None = None) -> dict[str, Any]:
        self._check_limits()
        try:
            if isinstance(action, dict):
                action = validate_agent_action(action)
            elif not isinstance(action, AgentAction):
                raise BrowserSecurityError("Invalid action type")
            else:
                # Re-validate parameters
                validate_agent_action(action.model_dump())
        except ValueError as exc:
            record_browser_action(
                job_id=self.job_id,
                run_id=self.run_id,
                action=AgentAction(action="stop", args={}),
                accepted=False,
                failure_reason=str(exc),
            )
            raise BrowserSecurityError(str(exc)) from exc

        handler = getattr(self, f"_action_{action.action}", None)
        if handler is None:
            record_browser_action(
                job_id=self.job_id,
                run_id=self.run_id,
                action=action,
                accepted=False,
                failure_reason="unknown_action",
            )
            raise BrowserSecurityError(f"Unknown action: {action.action}")

        try:
            result = handler(action.args, mock_state=mock_state or {})
            url = ""
            if self._page is not None:
                try:
                    url = self._page.url
                except Exception:  # noqa: BLE001
                    url = ""
            record_browser_action(
                job_id=self.job_id,
                run_id=self.run_id,
                action=action,
                accepted=True,
                outcome=result,
                url=url or (mock_state or {}).get("url", ""),
                page_class=str(result.get("page_class", "")),
            )
            return result
        except Exception as exc:  # noqa: BLE001
            record_browser_action(
                job_id=self.job_id,
                run_id=self.run_id,
                action=action,
                accepted=False,
                failure_reason=str(exc),
            )
            raise

    def _action_navigate(self, args: dict[str, Any], mock_state: dict[str, Any]) -> dict[str, Any]:
        url = args.get("url", "")
        validate_navigation_url(url, self.policy)
        if self.mock_mode:
            self.navigation_depth += 1
            mock_state["url"] = url
            return {"ok": True, "url": url, "mode": "mock"}
        assert self._page is not None
        response = self._page.goto(url, wait_until="domcontentloaded")
        final = self._page.url
        validate_redirect(url, final, self.policy)
        self.navigation_depth += 1
        return {"ok": True, "url": final, "status": response.status if response else None, "mode": self.mode}

    def _action_list_links(self, args: dict[str, Any], mock_state: dict[str, Any]) -> dict[str, Any]:
        if self.mock_mode:
            return {"links": mock_state.get("links", [])}
        assert self._page is not None
        base = self._page.url
        links = []
        for a in self._page.query_selector_all("a[href]"):
            href = a.get_attribute("href") or ""
            text = (a.inner_text() or "").strip()
            abs_url = urljoin(base, href)
            try:
                validate_navigation_url(abs_url, self.policy)
                links.append({"text": text, "href": abs_url})
            except BrowserSecurityError:
                links.append({"text": text, "href": abs_url, "blocked": True})
        return {"links": links}

    def _action_inspect_page(self, args: dict[str, Any], mock_state: dict[str, Any]) -> dict[str, Any]:
        if self.mock_mode:
            return {
                "title": mock_state.get("title", "mock"),
                "url": mock_state.get("url", ""),
                "headings": mock_state.get("headings", []),
                "forms_count": 1 if mock_state.get("form") else 0,
            }
        assert self._page is not None
        headings = [((h.inner_text() or "").strip()) for h in self._page.query_selector_all("h1,h2,h3")]
        instructions = []
        for p in self._page.query_selector_all("p, .msg, .instructions"):
            t = (p.inner_text() or "").strip()
            if t:
                instructions.append(t[:300])
        return {
            "title": self._page.title(),
            "url": self._page.url,
            "headings": headings,
            "forms_count": len(self._page.query_selector_all("form")),
            "buttons": [
                (b.inner_text() or b.get_attribute("value") or "").strip()
                for b in self._page.query_selector_all("button, input[type=submit]")
            ],
            "instructions": instructions[:10],
        }

    def _action_inspect_form(self, args: dict[str, Any], mock_state: dict[str, Any]) -> dict[str, Any]:
        if self.mock_mode:
            return {"form": mock_state.get("form", {"fields": []})}
        assert self._page is not None
        forms = self._page.query_selector_all("form")
        idx = int(args.get("index", 0))
        if idx >= len(forms):
            return {"form": None}
        form = forms[idx]
        fields = []
        for el in form.query_selector_all("input, select, textarea"):
            name = el.get_attribute("name") or ""
            tag = el.evaluate("e => e.tagName.toLowerCase()")
            input_type = el.get_attribute("type") or tag
            if input_type == "hidden":
                fields.append(
                    {
                        "name": name or "(unnamed-hidden)",
                        "type": "hidden",
                        "required": False,
                        "options": [],
                        "label": "",
                    }
                )
                continue
            if not name and input_type not in {"submit", "button"}:
                fields.append(
                    {
                        "name": "",
                        "type": input_type,
                        "required": False,
                        "options": [],
                        "label": "",
                        "malformed": True,
                    }
                )
                continue
            if not name:
                continue
            required = el.get_attribute("required") is not None
            label = ""
            el_id = el.get_attribute("id")
            if el_id:
                lab = self._page.query_selector(f'label[for="{el_id}"]')
                if lab:
                    label = (lab.inner_text() or "").strip()
            options = []
            if tag == "select":
                for opt in el.query_selector_all("option"):
                    options.append(
                        {
                            "value": opt.get_attribute("value") or "",
                            "label": (opt.inner_text() or "").strip(),
                            "disabled": opt.get_attribute("disabled") is not None,
                        }
                    )
            fields.append(
                {
                    "name": name,
                    "type": input_type,
                    "required": required,
                    "options": options,
                    "label": label,
                }
            )
        # radios/checkboxes already included as inputs
        action = form.get_attribute("action") or ""
        method = (form.get_attribute("method") or "GET").upper()
        form_id = form.get_attribute("id") or ""
        return {
            "form": {
                "id": form_id,
                "action": urljoin(self._page.url, action),
                "method": method,
                "fields": fields,
            }
        }

    def _action_fill_field(self, args: dict[str, Any], mock_state: dict[str, Any]) -> dict[str, Any]:
        name = args.get("name")
        value = args.get("value", "")
        if self.mock_mode:
            mock_state.setdefault("filled", {})[name] = value
            return {"ok": True}
        assert self._page is not None
        selector = f'[name="{name}"]'
        el = self._page.query_selector(selector)
        if el is None:
            raise BrowserSecurityError(f"Field not found: {name}")
        input_type = (el.get_attribute("type") or "").lower()
        if input_type == "radio":
            self._page.check(f'[name="{name}"][value="{value}"]')
        elif input_type == "checkbox":
            if value:
                self._page.check(selector)
            else:
                self._page.uncheck(selector)
        else:
            self._page.fill(selector, str(value))
        return {"ok": True, "name": name}

    def _action_select_option(self, args: dict[str, Any], mock_state: dict[str, Any]) -> dict[str, Any]:
        name = args.get("name")
        value = args.get("value", "")
        if self.mock_mode:
            mock_state.setdefault("filled", {})[name] = value
            return {"ok": True}
        assert self._page is not None
        self._page.select_option(f'[name="{name}"]', value=str(value))
        return {"ok": True, "name": name, "value": value}

    def _action_submit(self, args: dict[str, Any], mock_state: dict[str, Any]) -> dict[str, Any]:
        if self.mock_mode:
            mock_state["submitted"] = True
            return {"ok": True, "mode": "mock"}
        assert self._page is not None
        before = self._page.url
        # Prefer clicking submit to trigger native navigation for GET forms
        submit = self._page.query_selector("button[type=submit], input[type=submit], button:not([type])")
        if submit:
            with self._page.expect_navigation(wait_until="domcontentloaded", timeout=15_000):
                submit.click()
        else:
            selector = args.get("selector", "form")
            self._page.locator(selector).first.evaluate("form => form.submit()")
            self._page.wait_for_load_state("domcontentloaded")
        validate_redirect(before, self._page.url, self.policy)
        self.navigation_depth += 1
        return {"ok": True, "url": self._page.url}

    def _action_extract_result(self, args: dict[str, Any], mock_state: dict[str, Any]) -> dict[str, Any]:
        if self.mock_mode:
            return {
                "fields": mock_state.get("result_fields", {}),
                "page_class": mock_state.get("page_class", "result"),
            }
        assert self._page is not None
        fields: dict[str, str] = {}
        # Table extraction
        for row in self._page.query_selector_all("table tr"):
            cells = row.query_selector_all("td,th")
            if len(cells) >= 2:
                key = (cells[0].inner_text() or "").strip()
                val = (cells[1].inner_text() or "").strip()
                if key and val and key.lower() != "field":
                    fields[self._normalize_key(key)] = val
        # Plain pre text
        pre = self._page.query_selector("pre")
        if pre:
            text = pre.inner_text() or ""
            for line in text.splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    fields[self._normalize_key(k)] = v.strip()
        return {"fields": fields, "url": self._page.url, "text_length": len(self._page.inner_text("body") or "")}

    @staticmethod
    def _normalize_key(label: str) -> str:
        key = label.strip().lower()
        key = re.sub(r"[^a-z0-9]+", "_", key).strip("_")
        aliases = {
            "student_name": "full_name",
            "name": "full_name",
            "candidate_name": "full_name",
            "hall_ticket": "hall_ticket",
            "hall_ticket_number": "hall_ticket",
            "ht": "hall_ticket",
            "ht_no": "hall_ticket",
            "htno": "hall_ticket",
            "course": "course",
            "degree": "degree",
            "passing_year": "passed_out_year",
            "year": "passed_out_year",
            "year_of_passing": "passed_out_year",
            "passed_month_year": "passed_month_year",
            "month_year": "passed_month_year",
            "university": "university_name",
            "father_name": "father_name",
            "father": "father_name",
            "fathers_name": "father_name",
            "part_1_cgpa": "part_1_cgpa",
            "part1_cgpa": "part_1_cgpa",
            "part_2_cgpa": "part_2_cgpa",
            "part2_cgpa": "part_2_cgpa",
            "overall_cgpa": "overall_cgpa",
            "cgpa": "overall_cgpa",
            "gpa": "overall_cgpa",
            "percentage": "percentage",
            "percent": "percentage",
            "total_marks": "marks",
            "obtained_marks": "marks",
            "marks": "marks",
            "result": "result",
            "branch": "branch",
        }
        return aliases.get(key, key)

    def _action_screenshot(self, args: dict[str, Any], mock_state: dict[str, Any]) -> dict[str, Any]:
        if self.mock_mode:
            self.last_screenshot = b"mock-screenshot"
            return {"ok": True, "bytes": len(self.last_screenshot)}
        assert self._page is not None
        self.last_screenshot = self._page.screenshot(full_page=True)
        return {"ok": True, "bytes": len(self.last_screenshot)}

    def _action_classify_page(self, args: dict[str, Any], mock_state: dict[str, Any]) -> dict[str, Any]:
        if self.mock_mode:
            return {"page_class": mock_state.get("page_class", "unknown")}
        assert self._page is not None
        text = (self._page.inner_text("body") or "").lower()
        title = (self._page.title() or "").lower()
        blob = f"{title}\n{text}"
        if any(x in blob for x in ("captcha", "otp", "login", "authentication")):
            return {"page_class": "blocked_access_control"}
        if any(x in blob for x in ("no records found", "no record", "not found")):
            return {"page_class": "no_record"}
        if any(x in blob for x in ("unavailable", "try again later", "service unavailable", "error:")):
            return {"page_class": "portal_error"}
        if self._page.query_selector("table#result, table tr td, pre"):
            return {"page_class": "result"}
        if self._page.query_selector("form"):
            return {"page_class": "form"}
        return {"page_class": "unknown"}

    def _action_stop(self, args: dict[str, Any], mock_state: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "stopped": True, "reason": args.get("reason", "")}
