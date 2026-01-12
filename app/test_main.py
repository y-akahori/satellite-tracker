import pytest
from fastapi.testclient import TestClient
from app.main import app

# 【修正】テスト用のクライアントを Fixture として定義
# これにより、テスト実行時に確実に lifespan (データ読み込み) が走ります
@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c

def test_read_docs(client):
    """Docs URLにアクセスできるか"""
    response = client.get("/docs")
    assert response.status_code == 200

def test_get_iss_position(client):
    """ISSの位置情報取得テスト"""
    response = client.get("/api/position/ISS (ZARYA)")
    
    # 失敗時はここが404になります。中身をprintして確認。
    if response.status_code != 200:
        print(f"DEBUG ERROR: {response.json()}")

    assert response.status_code == 200
    
    data = response.json()
    assert data["name"] == "ISS (ZARYA)"
    assert "latitude" in data
    assert -90 <= data["latitude"] <= 90

def test_get_orbit(client):
    """軌道データ取得テスト"""
    response = client.get("/api/orbit/ISS (ZARYA)")
    assert response.status_code == 200
    
    data = response.json()
    assert "orbit" in data
    assert len(data["orbit"]) > 0

def test_satellite_not_found(client):
    """存在しない衛星のエラーテスト"""
    response = client.get("/api/position/NON_EXISTENT_SAT")
    assert response.status_code == 404