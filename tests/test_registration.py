def payload(**kw):
 d={"full_name":"Ayesha Khan","email":"ayesha@example.com","password":"SecurePass123","target_score":180}; d.update(kw); return d
def test_valid_registration(client):
 r=client.post('/students',json=payload()); assert r.status_code==201; assert 'password' not in r.text
def test_duplicate_email(client):
 client.post('/students',json=payload()); assert client.post('/students',json=payload()).status_code==409
def test_invalid_email(client): assert client.post('/students',json=payload(email='bad')).status_code==422
def test_short_password(client): assert client.post('/students',json=payload(password='123')).status_code==422
def test_score_200_accepted(client): assert client.post('/students',json=payload(target_score=200)).status_code==201
def test_score_201_rejected(client): assert client.post('/students',json=payload(target_score=201)).status_code==422
def test_blank_name_rejected(client): assert client.post('/students',json=payload(full_name='   ')).status_code==422
def test_missing_student_404(client): assert client.get('/students/missing@example.com').status_code==404
