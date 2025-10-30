from fastapi.testclient import TestClient
import traceback

# Import the app
import server

client = TestClient(server.app)

try:
    print('Calling /api/auth/login')
    r = client.post('/api/auth/login', json={'username': 'dlalhafizd@gmail.com', 'password': '#Roses2025'})
    print('status:', r.status_code)
    print('body:', r.text)
except Exception as e:
    print('Exception during login:')
    traceback.print_exc()

try:
    print('\nCalling /api/auth/forgot')
    r = client.post('/api/auth/forgot', json={'email': 'dlalhafizd@gmail.com'})
    print('status:', r.status_code)
    print('body:', r.text)
except Exception as e:
    print('Exception during forgot:')
    traceback.print_exc()
