"""Each user must only ever reach their own books.

Another user's book must look exactly like a book that doesn't exist (404),
so nobody can find out which book ids are real by guessing.
"""
import uuid

import pytest


def test_new_user_has_empty_library(client, as_user):
    as_user("user_a")
    response = client.get("/books")
    assert response.status_code == 200
    assert response.json() == []


def test_library_shows_only_my_books(client, as_user, make_book):
    book_a = make_book("user_a")
    make_book("user_b")

    as_user("user_a")
    books = client.get("/books").json()
    assert [book["book_id"] for book in books] == [book_a]


# parametrize = run this one test four times, once for each path.
@pytest.mark.parametrize("path", ["/highlights", "/messages", "/chapters", "/file"])
def test_other_users_book_is_404(client, as_user, make_book, path):
    book_a = make_book("user_a")

    as_user("user_b")
    response = client.get(f"/books/{book_a}{path}")
    assert response.status_code == 404
    assert response.json()["detail"] == "Book not found."


def test_other_users_book_looks_like_a_missing_book(client, as_user, make_book):
    book_a = make_book("user_a")
    as_user("user_b")
    theirs = client.get(f"/books/{book_a}/highlights")
    missing = client.get(f"/books/{uuid.uuid4().hex}/highlights")
    assert theirs.status_code == missing.status_code == 404
    assert theirs.json() == missing.json()


def test_cannot_save_last_page_on_other_users_book(client, as_user, make_book):
    book_a = make_book("user_a")
    as_user("user_b")
    response = client.put(f"/books/{book_a}/last-page", json={"last_page": 3})
    assert response.status_code == 404


def test_cannot_chat_about_other_users_book(client, as_user, make_book):
    book_a = make_book("user_a")
    as_user("user_b")
    response = client.post("/chat", json={"book_id": book_a, "question": "Who is Vivenna?"})
    assert response.status_code == 404


def test_owner_can_add_and_list_highlights(client, as_user, make_book):
    book_a = make_book("user_a")
    as_user("user_a")

    created = client.post(f"/books/{book_a}/highlights", json={"page_number": 2, "text": "  Hello  "})
    assert created.status_code == 201
    assert created.json()["text"] == "Hello"   # spaces stripped by the model

    listed = client.get(f"/books/{book_a}/highlights").json()
    assert [h["id"] for h in listed] == [created.json()["id"]]


def test_cannot_add_highlight_to_other_users_book(client, as_user, make_book):
    book_a = make_book("user_a")
    as_user("user_b")
    response = client.post(f"/books/{book_a}/highlights", json={"page_number": 1, "text": "Mine now"})
    assert response.status_code == 404


def test_cannot_delete_other_users_highlight(client, as_user, make_book):
    book_a = make_book("user_a")
    as_user("user_a")
    highlight = client.post(f"/books/{book_a}/highlights", json={"page_number": 1, "text": "Keep me"}).json()

    as_user("user_b")
    response = client.delete(f"/books/{book_a}/highlights/{highlight['id']}")
    assert response.status_code == 404

    as_user("user_a")
    assert len(client.get(f"/books/{book_a}/highlights").json()) == 1   # still there


def test_cannot_delete_highlight_through_my_own_book(client, as_user, make_book):
    """The second check: owning *a* book isn't enough, the highlight must be in *that* book."""
    book_a = make_book("user_a")
    book_b = make_book("user_b")
    as_user("user_a")
    highlight = client.post(f"/books/{book_a}/highlights", json={"page_number": 1, "text": "Keep me"}).json()

    as_user("user_b")   # B owns book_b, and tries A's highlight id through it
    response = client.delete(f"/books/{book_b}/highlights/{highlight['id']}")
    assert response.status_code == 404
    assert response.json()["detail"] == "Highlight not found."

    as_user("user_a")
    assert len(client.get(f"/books/{book_a}/highlights").json()) == 1
