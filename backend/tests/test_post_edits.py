import pytest
from pydantic import ValidationError

from app.ai.post_edits import PostEdits
from app.api import posts
from app.models import Post


URL = "/api/v1/posts"
HEADERS = {"X-Media-Hub": "posts"}


@pytest.fixture
def draft(client):
    post = client.post(URL, headers=HEADERS, json={"manual": True, "page_count": 2}).json()
    url = f"{URL}/{post['id']}/suggest-edits?revision={post['revision']}"
    data = {
        "scope": "page", "page": 2, "prompt": "Make shorter",
        "caption": "My edited caption",
        "pages": [{"headline": "Cover", "body": ""}, {"headline": "Unsaved title", "body": "Notes"}],
    }
    return url, post, data


@pytest.mark.parametrize("scope, fields", [
    ("page", [(2, "body")]),
    ("caption", [(0, "caption")]),
    ("post", [(1, "headline"), (2, "body"), (0, "caption")]),
])
def test_suggestions_use_current_copy_without_writing(client, draft, scope, fields):
    url, post, data = draft
    result = client.post(url, headers=HEADERS, json={**data, "scope": scope})
    assert result.status_code == 200
    changes = result.json()["changes"]
    assert [(edit["page"], edit["field"]) for edit in changes] == fields
    if scope == "page":
        assert "Notes" in changes[0]["value"]
        assert "Unsaved title" not in changes[0]["value"]
    if scope == "caption":
        assert "My edited caption" in changes[0]["value"]
    assert client.get(URL).json() == [post]


def test_prompt_edit_validation(client, draft):
    url, post, data = draft
    assert client.post(url, json=data).status_code == 403
    for invalid in [{"prompt": "  "}, {"scope": "all"}, {"page": 3}, {"pages": []},
                    {"pages": [{"headline": "text", "body": "", "image_key": "original"}]}]:
        assert client.post(url, headers=HEADERS, json={**data, **invalid}).status_code == 422
    assert client.post(url + "bad", headers=HEADERS, json=data).status_code == 409
    assert client.get(URL).json() == [post]


@pytest.mark.parametrize("changes", [
    [{"field": "headline", "page": 1, "value": " "}],
    [{"field": "headline", "page": 2, "value": "No headline here"}],
    [{"field": "body", "page": 2, "value": " "}],
    [{"field": "body", "page": 2, "value": "a" * 421}],
    [{"field": "caption", "page": 1, "value": "text"}],
    [{"field": "image_key", "page": 1, "value": "photo"}],
    [{"field": "headline", "page": 1, "value": "Title"}] * 2,
])
def test_invalid_output_rejected(changes):
    with pytest.raises(ValidationError):
        PostEdits(changes=changes)


def test_scope_guard_and_unchanged_edits(client, draft, monkeypatch):
    url, post, data = draft
    class Writer:
        async def edit_post(self, request):
            return PostEdits(changes=[{"field": "headline", "page": 1, "value": "Cover"}])

    monkeypatch.setattr(posts, "get_ai_provider", lambda _: Writer())
    assert client.post(url, headers=HEADERS, json=data).status_code == 503
    assert client.post(url, headers=HEADERS, json={**data, "scope": "post"}).json() == {"changes": []}
    assert client.get(URL).json() == [post]


def test_concurrent_save_during_prompt_is_detected(client, draft, monkeypatch):
    url, post, data = draft
    class Writer:
        async def edit_post(self, request):
            with posts.SessionLocal() as db:
                saved = db.get(Post, post["id"])
                saved.design = {**saved.design, "caption": "More recent"}
                db.commit()
            return PostEdits(changes=[])

    monkeypatch.setattr(posts, "get_ai_provider", lambda _: Writer())
    assert client.post(url, headers=HEADERS, json=data).status_code == 409
    assert client.get(URL).json()[0]["album"]["caption"] == "More recent"


def test_add_four_other_pages_from_saved_article(client, db, monkeypatch):
    from app.services.articles import Article

    url = "https://news.test/interview"
    calls = []

    def read_article(link, *, include_image=True):
        calls.append((link, include_image))
        return Article(url, "Interview with the librarian about the four different books added to the library.", None)

    monkeypatch.setattr(posts, "read_article", read_article)
    post = client.post(URL, headers=HEADERS, json={"manual": True, "url": url}).json()
    data = {"scope": "post", "page": 1, "prompt": "add 4 other pages with text from the article",
            "pages": [{"headline": "Existing cover", "body": ""}], "caption": "Keep me"}
    result = client.post(f"{URL}/{post['id']}/suggest-edits?revision={post['revision']}", headers=HEADERS, json=data)
    assert result.status_code == 200
    edits = result.json()
    assert edits["changes"] == []
    assert len(edits["new_pages"]) == 4
    assert all(set(page) == {"body"} for page in edits["new_pages"])
    assert "librarian" in " ".join(page["body"] for page in edits["new_pages"])
    assert calls == [(url, True), (url, False)]
    assert client.get(URL).json() == [post]


def test_explicit_additions_and_scope_limits(client, draft):
    url, post, data = draft
    data["additional_pages"] = 4
    for scope in ["page", "caption"]:
        assert client.post(url, headers=HEADERS, json={**data, "scope": scope}).status_code == 422
    data["scope"] = "post"
    result = client.post(url, headers=HEADERS, json=data)
    assert len(result.json()["new_pages"]) == 4
    assert result.json()["changes"] == []
    data["additional_pages"] = 19
    result = client.post(url, headers=HEADERS, json=data)
    assert result.status_code == 422
    assert result.json()["error"]["code"] == "page_limit"
    assert client.get(URL).json() == [post]


def test_unavailable_article_does_not_fabricate_pages(client, draft, db, monkeypatch):
    url, post, data = draft
    saved = db.get(Post, post["id"])
    saved.source = {"kind": "article", "url": "https://news.test/article"}
    db.commit()

    def blocked(*args, **kwargs):
        raise posts.ArticleError("Blocked")

    monkeypatch.setattr(posts, "read_article", blocked)
    result = client.post(url.replace(post["revision"], saved.revision), headers=HEADERS,
                         json={**data, "scope": "post", "additional_pages": 2})
    assert result.status_code == 422
    assert result.json()["error"]["code"] == "source_unavailable"
    assert client.get(URL).json()[0]["album"] == post["album"]
