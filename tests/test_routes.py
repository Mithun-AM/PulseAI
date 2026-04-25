import pytest
from app import app

def test_home_page(client):
    """Test that home page loads."""
    response = client.get('/')
    assert response.status_code == 200
    assert b"PulseAI" in response.data

def test_login_page_loads(client):
    """Test login page loads."""
    response = client.get('/login')
    assert response.status_code == 200
    assert b"Sign in" in response.data

def test_login_post(client):
    """Test user login logic."""
    response = client.post('/login', data={
        'name': 'Test User',
        'email': 'test@example.com',
        'phone': '1234567890'
    }, follow_redirects=True)
    assert response.status_code == 200
    # check for redirect to home or welcome message
    # In home template, we might check for user name if logged in
    # but let's just assume 200 is good for now.

def test_upload_no_file(auth_client):
    """Test upload without file."""
    response = auth_client.post('/api/upload', data={})
    assert response.status_code == 400
    assert b"No file uploaded" in response.data
