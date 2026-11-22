"""T1-4 — S4 사용: 패키지 연결(이름 후보 + 저장소 패키지 파일, D11)·다운로드·의존 수."""

import base64
from datetime import date

from radar.collectors.base import same_repo
from radar.collectors.packages import (
    Package,
    dependents,
    link,
    name_candidates,
    weekly_downloads,
)
from tests.fakes import FakeTransport, ok, status
from tests.test_http import _client

W1, W2 = date(2026, 10, 25), date(2026, 11, 1)


def _content(text: str):
    return ok({"encoding": "base64", "content": base64.b64encode(text.encode()).decode()})


def test_packages_name_candidates():
    assert name_candidates("Org/foo-python", "pypi") == ["foo-python", "foo"]
    assert name_candidates("Org/foo", "npm") == ["foo", "@org/foo"]


def test_packages_same_repo_matching():
    assert same_repo("git+https://github.com/Org/Foo.git", "org/foo")
    assert same_repo("https://github.com/org/foo/tree/main/py", "org/foo")
    assert not same_repo("https://github.com/org/foobar", "org/foo")
    assert not same_repo(None, "org/foo")


def test_packages_link_uses_manifest_names_and_checks_registry_repo():
    t = FakeTransport([
        ("/contents/pyproject.toml", _content('[project]\nname = "Real_Pkg"\n')),
        ("/contents/package.json", _content('{"name": "@org/ui", "private": false}')),
        ("/contents/setup.py", status(404)),
        ("pypi.org/pypi/real-pkg/json", ok({"info": {"project_urls": {"Source": "https://github.com/org/tool"}}})),
        ("pypi.org/pypi/tool/json", ok({"info": {"project_urls": {"Home": "https://github.com/other/tool"}}})),
        ("registry.npmjs.org/@org/ui/latest", ok({"repository": {"url": "git+https://github.com/org/tool.git"}})),
    ])
    c, _ = _client(t)
    r = link(c, "tok", "org/tool")
    assert r.status == "ok"
    assert r.packages == [Package("pypi", "real-pkg"), Package("npm", "@org/ui")]


def test_packages_pointer_package_is_skipped_and_followed():
    # 2026-11-14: anthropics/claude-code 가 안내용 자리표시 패키지 npm:claude-code(주 약 1만)에 연결됐다.
    # 공식 @anthropic-ai/claude-code(주 약 1,700만)는 이름 앞부분이 깃허브 주인과 달라 이름 후보에 없었다.
    pointer = {"description": "Pointer to the official Claude Code package at @anthropic-ai/claude-code",
               "repository": {"url": "git+https://github.com/anthropics/claude-code.git"}}
    official = {"description": "Use Claude from your terminal", "homepage": "https://github.com/anthropics/claude-code"}
    t = FakeTransport([("registry.npmjs.org/claude-code/latest", ok(pointer)),
                       ("registry.npmjs.org/@anthropic-ai/claude-code/latest", ok(official))])
    c, _ = _client(t)
    assert link(c, "tok", "anthropics/claude-code").packages == [Package("npm", "@anthropic-ai/claude-code")]


def test_packages_pointer_target_must_match_repo_and_deprecated_is_skipped():
    pointer = {"description": "Moved to @evil/tool", "repository": {"url": "https://github.com/org/tool"}}
    other = {"homepage": "https://github.com/evil/tool"}
    deprecated = {"deprecated": "no longer maintained", "repository": {"url": "https://github.com/org/tool"}}
    t = FakeTransport([("registry.npmjs.org/tool/latest", ok(pointer)),
                       ("registry.npmjs.org/@evil/tool/latest", ok(other)),
                       ("registry.npmjs.org/@org/tool/latest", ok(deprecated))])
    c, _ = _client(t)
    assert link(c, "tok", "org/tool").packages == []  # 가리킨 패키지도 이 저장소여야 따라간다


def test_packages_private_package_json_is_ignored():
    t = FakeTransport([("/contents/package.json", _content('{"name": "app", "private": true}'))])
    c, _ = _client(t)
    assert link(c, "tok", "org/web-ui").packages == []
    assert not any("registry.npmjs.org/app/" in u for u in t.urls())


def test_packages_no_package_is_ok_and_empty():
    c, _ = _client(FakeTransport([]))
    r = link(c, "tok", "org/skill")
    assert r.status == "ok" and r.packages == []


def test_packages_pypi_weekly_downloads():
    data = [{"category": "without_mirrors", "date": "2026-10-26", "downloads": 10},
            {"category": "without_mirrors", "date": "2026-11-02", "downloads": 5},
            {"category": "without_mirrors", "date": "2026-11-03", "downloads": 6},
            {"category": "with_mirrors", "date": "2026-11-03", "downloads": 999}]
    t = FakeTransport([("pypistats.org/api/packages/pkg/overall", ok({"data": data}))])
    c, _ = _client(t)
    got, st = weekly_downloads(c, Package("pypi", "pkg"), [W1, W2])
    assert st == "ok" and got == {W1: 10, W2: 11}


def test_packages_npm_weekly_downloads_and_missing_week():
    days = [{"day": "2026-11-02", "downloads": 3}, {"day": "2026-11-03", "downloads": 4}]
    url = "api.npmjs.org/downloads/range/2026-10-25:2026-11-07/@org/ui"
    t = FakeTransport([(url, ok({"downloads": days}))])
    c, _ = _client(t)
    got, st = weekly_downloads(c, Package("npm", "@org/ui"), [W1, W2])
    assert st == "ok" and got == {W1: None, W2: 7}  # 그 주 날짜가 하나도 없으면 결측


def test_packages_download_failure():
    c, _ = _client(FakeTransport([("pypistats", status(500))]))
    got, st = weekly_downloads(c, Package("pypi", "pkg"), [W2])
    assert st == "failed" and got == {}


def test_packages_dependents_from_ecosystems():
    t = FakeTransport([("registries/pypi.org/packages/pkg", ok({"dependent_packages_count": 12}))])
    c, _ = _client(t)
    assert dependents(c, Package("pypi", "pkg")) == 12
    c2, _ = _client(FakeTransport([]))
    assert dependents(c2, Package("npm", "x")) is None


def test_packages_downloads_new_weeks_are_saturday_to_friday():
    # D31 — 11-14 주는 토 11-14 ~ 금 11-20. 11-14 는 11-08 주에도 든다
    data = [{"category": "without_mirrors", "date": d, "downloads": n}
            for d, n in (("2026-11-13", 1), ("2026-11-14", 10), ("2026-11-20", 100), ("2026-11-21", 1000))]
    t = FakeTransport([("pypistats.org/api/packages/pkg/overall", ok({"data": data}))])
    c, _ = _client(t)
    got, st = weekly_downloads(c, Package("pypi", "pkg"), [date(2026, 11, 8), date(2026, 11, 14)])
    assert st == "ok" and got == {date(2026, 11, 8): 11, date(2026, 11, 14): 110}
