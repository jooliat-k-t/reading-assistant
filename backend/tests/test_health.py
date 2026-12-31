import config


def test_health_says_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_books_needs_login(client):
    response = client.get("/books")
    assert response.status_code == 401


def test_tests_use_fake_settings():
    """Safety net: fail loudly if the real .env values ever leak into tests."""
    assert "localhost" in config.DATABASE_URL
    assert config.SUPABASE_URL == ""
    assert config.GEMINI_API_KEY == "test-key-not-real"
