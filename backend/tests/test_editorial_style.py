import pytest

from app.ai.claude_provider import ClaudeProvider
from app.ai.codex_provider import CodexProvider
from app.ai.post_edits import PostEditRequest
from app.api import posts
from app.editorial import EditorialStyle, style_brief
from app.settings import get_settings


URL = "/api/v1/posts"
HEADERS = {"X-Media-Hub": "posts"}


@pytest.mark.parametrize("provider_type", [ClaudeProvider, CodexProvider])
@pytest.mark.parametrize("style", list(EditorialStyle))
async def test_style_reaches_all_writing_prompts(monkeypatch, provider_type, style):
    provider = provider_type(get_settings())
    prompts = []

    async def capture(schema, prompt):
        prompts.append(prompt)

    monkeypatch.setattr(provider, "_structured_request", capture)
    request = PostEditRequest(prompt="Rewrite", scope="post", page=1, editorial_style=style,
                              pages=[dict(headline="Headline", body="")], caption="Caption")
    await provider.write_post("Brief", "Source", editorial_style=style)
    await provider.write_carousel("Brief", "Source", 3, editorial_style=style)
    await provider.edit_post(request)
    await provider.extend_post(request, "Source", 2)
    assert len(prompts) == 4
    assert all(style_brief(style) in prompt for prompt in prompts)


@pytest.mark.parametrize("count", [1, 3])
def test_compose_and_save_style_without_rewriting(client, monkeypatch, count):
    provider = CodexProvider(get_settings())

    async def generate(schema, prompt):
        assert style_brief(EditorialStyle.INVESTIGATIVE) in prompt
        fields = {"headline": "News", "caption": "Context"}
        if count > 1:
            fields["followups"] = [{"body": "More"}] * (count - 1)
        return schema(**fields)

    monkeypatch.setattr(provider, "_structured_request", generate)
    monkeypatch.setattr(posts, "get_ai_provider", lambda _: provider)
    data = dict(prompt="Topic", editorial_style="investigative", page_count=count)
    response = client.post(URL, headers=HEADERS, json=data)
    assert response.status_code == 201
    post = response.json()
    assert post["album"]["editorial_style"] == "investigative"
    url = f"{URL}/{post['id']}"
    album = {**post["album"], "editorial_style": "bold"}
    saved = client.put(url, headers=HEADERS, params={"revision": post["revision"]}, json=album)
    assert saved.status_code == 200
    assert client.get(url).json()["album"] == album
    assert saved.json()["design"] == post["design"]
    legacy = {k: v for k, v in album.items() if k != "editorial_style"}
    again = client.put(url, headers=HEADERS, params={"revision": saved.json()["revision"]}, json=legacy)
    assert again.json()["album"] == album


def test_invalid_style_rejected_before_writing(client):
    data = dict(prompt="Sample", editorial_style="unknown", manual=True)
    assert client.post(URL, headers=HEADERS, json=data).status_code == 422
    assert client.get(URL).json() == []
