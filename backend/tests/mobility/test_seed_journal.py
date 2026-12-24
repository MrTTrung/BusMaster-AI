"""SM-K Journal seed: idempotent, DRAFT only, audited, refused before editing. Runtime role.

The seed runs in organization B of the fixture, whose rows are all removed at
cleanup, so the real category names never stay in the test database.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.cli import journal_content as content
from app.cli import seed_journal
from app.db.session import SessionLocal
from tests.mobility.conftest import client

API = "/api/v1/blog"


def _session():
    """A session with no organization, as the CLI gets it (test SessionLocal is pre-bound to org A)."""
    return Session(bind=SessionLocal.kw["bind"], autoflush=False)


def _code(world, org_id):
    with world.owner.begin() as o:
        return o.execute(text("SELECT code FROM organizations WHERE id = :i"), {"i": org_id}).scalar()


def _run(admin, code, **kw):
    with _session() as db:
        actor = seed_journal.resolve_actor(db, admin.email, code, ("ADMIN",))
        return seed_journal.seed_categories(db, actor, **kw), seed_journal.seed_drafts(db, actor, **kw)


def _counts(world):
    with world.owner.begin() as o:
        return (o.execute(text("SELECT count(*) FROM blog_categories WHERE organization_id = :o"), {"o": world.org_b}).scalar(),
                o.execute(text("SELECT count(*) FROM blog_posts WHERE organization_id = :o"), {"o": world.org_b}).scalar())


def test_seed_creates_drafts_once_and_never_publishes(world):
    admin = world.user("ADMIN", org="b")
    code = _code(world, world.org_b)
    cats, drafts = _run(admin, code, dry_run=True)
    assert len(cats.created) == len(content.CATEGORIES) and _counts(world) == (0, 0)  # dry run writes nothing
    cats, drafts = _run(admin, code)
    assert len(cats.created) == 6 and len(drafts.created) == len(content.ARTICLES)
    with world.owner.begin() as o:
        rows = o.execute(text("SELECT status, author_id, published, body FROM blog_posts WHERE organization_id = :o"),
                         {"o": world.org_b}).all()
        keys = o.execute(text("SELECT changes->>'seed_key' FROM audit_logs WHERE organization_id = :o "
                              "AND action = 'blog_post.create'"), {"o": world.org_b}).scalars().all()
    assert {r.status for r in rows} == {"DRAFT"} and {r.author_id for r in rows} == {admin.id}
    assert all(r.published is None and "[[BIÊN TẬP:" in r.body for r in rows)
    assert sorted(keys) == sorted(a["key"] for a in content.ARTICLES)
    # rerun: nothing new, even after the editor renamed a draft
    with world.owner.begin() as o:
        o.execute(text("UPDATE blog_posts SET title = 'Tên do biên tập viên đặt' WHERE organization_id = :o "
                       "AND title = :t"), {"o": world.org_b, "t": content.ARTICLES[0]["title"]})
    cats, drafts = _run(admin, code)
    assert cats.created == [] and drafts.created == [] and _counts(world) == (6, len(content.ARTICLES))


def test_seed_keeps_an_inactive_category_and_matches_titles(world):
    admin = world.user("ADMIN", org="b")
    code = _code(world, world.org_b)
    with world.owner.begin() as o:
        o.execute(text("INSERT INTO blog_categories (id, organization_id, name, is_active) "
                       "VALUES (gen_random_uuid(), :o, 'bảo dưỡng', false)"), {"o": world.org_b})
    with _session() as db:
        actor = seed_journal.resolve_actor(db, admin.email, code, ("ADMIN",))
        report = seed_journal.seed_categories(db, actor)
        assert report.inactive == ["Bảo dưỡng"] and len(report.created) == 5
        with pytest.raises(seed_journal.SeedError):  # its article needs an active category
            seed_journal.seed_drafts(db, actor)


def test_seed_refuses_wrong_actor(world):
    staff = world.user("STAFF", org="b")
    admin_a = world.user("ADMIN")
    with _session() as db:
        with pytest.raises(seed_journal.SeedError):
            seed_journal.resolve_actor(db, staff.email, None, ("ADMIN",))
    with _session() as db:
        with pytest.raises(seed_journal.SeedError):  # account of another organization
            seed_journal.resolve_actor(db, admin_a.email, _code(world, world.org_b), ("ADMIN",))
    with _session() as db:
        with pytest.raises(seed_journal.SeedError):
            seed_journal.resolve_actor(db, "khong-co@pytest-mobility.example.com", None, ("ADMIN",))


def test_editorial_notes_block_submit_and_approve(world):
    driver, _ = world.driver()
    staff = world.user("STAFF")
    note = "Nội dung\n\n[[BIÊN TẬP: bổ sung nguồn]]"
    post = client.post(f"{API}/posts", headers=driver.headers, json={"title": "Bài có ghi chú", "body": note}).json()["id"]
    assert client.post(f"{API}/posts/{post}/submit", headers=driver.headers).status_code == 422
    client.put(f"{API}/posts/{post}", headers=driver.headers, json={"title": "Bài có ghi chú", "body": "Nội dung"})
    assert client.post(f"{API}/posts/{post}/submit", headers=driver.headers).status_code == 200
    assert client.post(f"{API}/posts/{post}/approve", headers=staff.headers).status_code == 200
    # an edit of a published post goes straight to review: approving it still refuses the note
    edited = client.put(f"{API}/posts/{post}", headers=driver.headers, json={"title": "Bài có ghi chú", "body": note}).json()
    assert edited["status"] == "PENDING_REVIEW"
    assert client.post(f"{API}/posts/{post}/approve", headers=staff.headers).status_code == 422
    assert client.get(f"{API}/public/posts/{post}").json()["body"] == "Nội dung"


def test_seed_content_is_complete():
    assert len(set(content.CATEGORIES)) == 6
    for article in content.ARTICLES:
        assert article["category"] in content.CATEGORIES
        assert 3 <= len(article["title"]) <= 160 and len(article["excerpt"]) <= 300 and len(article["body"]) <= 20000
        assert "[[BIÊN TẬP:" in article["body"]  # cannot be published unedited
        if "Luật" in article["body"]:
            assert content.LEGAL_DISCLAIMER in article["body"] and "Nguồn tham khảo:" in article["body"]
    assert {a["category"] for a in content.ARTICLES} == set(content.CATEGORIES)
    assert len({a["key"] for a in content.ARTICLES}) == len(content.ARTICLES)


def test_seed_skips_an_article_whose_title_already_exists(world):
    admin = world.user("ADMIN", org="b")
    article = content.ARTICLES[1]
    with world.owner.begin() as o:  # written by hand earlier, without a seed key
        o.execute(text("INSERT INTO blog_posts (id, organization_id, author_id, title, status) "
                       "VALUES (gen_random_uuid(), :o, :a, :t, 'DRAFT')"),
                  {"o": world.org_b, "a": admin.id, "t": article["title"].upper()})
    cats, drafts = _run(admin, _code(world, world.org_b))
    assert article["key"] in drafts.existing and len(drafts.created) == len(content.ARTICLES) - 1
    assert _counts(world) == (6, len(content.ARTICLES))


def test_cli_dry_run_reports_and_writes_nothing(world, capsys):
    admin = world.user("ADMIN")
    with world.owner.begin() as o:
        before = o.execute(text("SELECT count(*) FROM blog_posts")).scalar()
    assert seed_journal.main(["--as", admin.email, "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "Chạy thử" in out and "Bài nháp" in out
    with world.owner.begin() as o:
        assert o.execute(text("SELECT count(*) FROM blog_posts")).scalar() == before
    assert seed_journal.main(["--as", "khong-co@pytest-mobility.example.com", "--dry-run"]) == 2
