import io
import zipfile

from PIL import Image
from sqlalchemy import select

from app.models import Post, PostImage


URL = "/api/v1/posts"
HEADERS = {"X-Media-Hub": "posts"}


def picture(color):
    output = io.BytesIO()
    Image.new("RGB", (500, 400), color).save(output, "PNG")
    return output.getvalue()


def create(client, count=3):
    result = client.post(URL, headers=HEADERS, json={
        "prompt": "The library opened on Saturday and students chose the books.", "page_count": count,
    })
    assert result.status_code == 201
    return result.json()


def save(client, post, album):
    return client.put(f"{URL}/{post['id']}?revision={post['revision']}", json=album, headers=HEADERS)


def upload(client, post, index, color):
    result = client.post(f"{URL}/{post['id']}/image?revision={post['revision']}&page={index}",
                         files={"image": ("pic.png", picture(color))}, headers=HEADERS)
    assert result.status_code == 200
    return result.json()


def test_carousel_edit_duplicate_reorder_export_and_delete(client, db):
    post = create(client)
    url = f"{URL}/{post['id']}"
    assert len(post["album"]["pages"]) == 3
    assert post["album"]["pages"][1]["body"]
    post = upload(client, post, 0, "orange")
    post = upload(client, post, 1, "blue")
    one, two, three = post["album"]["pages"]
    # Simulate legacy images and headlines that can still move back to the cover.
    two = {**two, "headline": "New cover"}
    one = {**one, "body": "Body only"}
    album = {"pages": [two, one, {**one, "headline": "Copy"}, three],
             "caption": "Të rejat për sot", "format": "square"}
    response = save(client, post, album)
    assert response.status_code == 200
    assert save(client, post, album).status_code == 409
    reopened = client.get(url).json()
    assert reopened["album"] == {**album, "editorial_style": "curiosity"}
    assert reopened["design"]["headline"] == two["headline"]
    reopened = upload(client, reopened, 2, "green")
    pages = reopened["album"]["pages"]
    assert pages[1]["image_key"] != pages[2]["image_key"]
    assert pages[1]["image_key"] == one["image_key"]
    exported = client.get(f"{url}/carousel.zip?revision={reopened['revision']}")
    assert exported.status_code == 200
    with zipfile.ZipFile(io.BytesIO(exported.content)) as archive:
        assert archive.namelist() == [f"0{i}-demokracia-sot.jpg" for i in range(1, 5)] + ["caption.txt"]
        assert archive.read("caption.txt").decode() == album["caption"]
        for i, color in enumerate(["blue", "#1d1b1b", "#1d1b1b"]):
            data = archive.read(archive.namelist()[i])
            assert data == client.get(f"{url}/image?page={i}").content
            image = Image.open(io.BytesIO(data))
            assert image.size == (1080, 1080)
            rgb = Image.new("RGB", (1, 1), color).getpixel((0, 0))
            assert all(abs(a - b) < 5 for a, b in zip(image.getpixel((10, 10)), rgb))
        assert archive.read("02-demokracia-sot.jpg") == archive.read("03-demokracia-sot.jpg")
    reduced = save(client, reopened, {**album, "pages": pages[:1]}).json()
    assert len(list(db.scalars(select(PostImage.id)))) == 1
    assert client.delete(f"{url}?revision={reduced['revision']}", headers=HEADERS).status_code == 204
    assert db.scalar(select(PostImage.id)) is None


def test_legacy_post_retains_cover_after_reordering(client, db):
    post = Post(design={"headline": "Original", "caption": "First caption", "theme": "dark",
                        "format": "portrait", "credit": "", "stamp": None, "focus": 50, "show_image": True},
                source={"kind": "prompt", "has_image": True}, image=picture("red"))
    db.add(post)
    db.commit()
    url = f"{URL}/{post.id}"
    old = client.get(url).json()
    first, = old["album"]["pages"]
    assert first["image_key"] == "original"
    extra = {**first, "headline": "New cover", "image_key": None, "show_image": False}
    assert save(client, old, {**old["album"], "pages": [extra, first]}).status_code == 200
    assert Image.open(io.BytesIO(client.get(url + "/image?page=1").content)).getpixel((15, 15))[0] < 40
    moved = client.get(url).json()
    assert save(client, moved, old["album"]).status_code == 200
    assert Image.open(io.BytesIO(client.get(url + "/image").content)).getpixel((15, 15))[0] > 245


def test_carousel_limits_and_image_ownership(client):
    other = upload(client, create(client), 0, "orange")
    item = create(client)
    for count in [0, 21]:
        assert client.post(URL, json={"prompt": "Example", "page_count": count}, headers=HEADERS).status_code == 422
        assert save(client, item, {**item["album"], "pages": item["album"]["pages"][:1] * count}).status_code == 422
    assert save(client, item, other["album"]).status_code == 422
    assert client.get(f"{URL}/{item['id']}/image?page=-1").status_code == 422
    assert client.get(f"{URL}/{item['id']}").json() == item
    manual = client.post(URL, headers=HEADERS, json={"manual": True, "page_count": 20})
    assert len(manual.json()["album"]["pages"]) == 20


def test_carousel_cover_has_no_page_counter():
    from app.services.post_rendering import Design, artwork

    single = Design(headline="Cover", caption="", credit="", stamp=None)
    cover = single.model_copy(update={"page_count": 5})
    photo = picture("blue")
    assert artwork(cover, photo) == artwork(single, photo)
    assert artwork(cover, overlay=True) == artwork(single, overlay=True)


def test_followup_renders_only_body_and_background_in_all_formats(client):
    from app.services.post_rendering import Design, artwork
    from PIL import ImageChops

    post = create(client)
    assert post["album"]["pages"][0]["headline"]
    assert all(not p["headline"] and p["body"] for p in post["album"]["pages"][1:])
    for theme, bg in [("light", "white"), ("dark", "#1d1b1b")]:
        for fmt in ("square", "portrait", "reel"):
            design = Design(body="Çfarë ndodhi?\nNjë përgjigje e shkurtër.", caption="Not on the image",
                            format=fmt, page_number=2, page_count=4, stamp=None, credit="", theme=theme)
            canvas = artwork(design).convert("RGB")
            decorated = design.model_copy(update={"headline": "Old heading", "credit": "Original",
                                                   "page_number": 3, "page_count": 6})
            assert canvas.tobytes() == artwork(decorated, picture("red")).convert("RGB").tobytes()
            assert canvas.tobytes() == artwork(decorated, overlay=True).convert("RGB").tobytes()
            bounds = ImageChops.difference(canvas, Image.new("RGB", canvas.size, bg)).getbbox()
            assert bounds and bounds[0] > 60 and bounds[2] < 1020
            assert abs(bounds[1] + bounds[3] - canvas.height) < 60
            assert all(max(rgb) - min(rgb) <= 2 for _, rgb in canvas.getcolors(1000))


def test_followup_preview_and_zip_match_body_only_layout(client):
    post = create(client, 2)
    album = post["album"]
    second = album["pages"][1]
    second.update(headline="", body="Only this paragraph should appear.", theme="light")
    updated = save(client, post, album).json()
    url = f"{URL}/{post['id']}"
    design = {**second, "page_number": 2, "page_count": 2, "caption": "", "format": album["format"]}
    preview = client.post(url + "/preview", headers=HEADERS, json=design)
    assert preview.status_code == 200
    assert preview.content == client.get(url + "/image?page=1&thumbnail=true").content
    assert client.post(url + "/movie", headers=HEADERS, json=design).status_code == 422
    archive = client.get(f"{url}/carousel.zip?revision={updated['revision']}")
    with zipfile.ZipFile(io.BytesIO(archive.content)) as files:
        assert files.read("02-demokracia-sot.jpg") == client.get(url + "/image?page=1").content
