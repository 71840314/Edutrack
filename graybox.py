import requests
import re

session = requests.Session()

def get_csrf(url):
    res = session.get(url)
    m = re.search(r'name="csrf_token" value="(.*?)"', res.text)
    return m.group(1) if m else None

print("--- TESTING IDOR (Authorization Bypass) ---")
csrf1 = get_csrf('http://localhost:5000/auth/login')
res_login = session.post('http://localhost:5000/auth/login', data={
    'username': 'prof_physique', 
    'password': 'Physique2024!',
    'csrf_token': csrf1
})
print('Login prof_physique. Current URL (should be dashboard):', res_login.url)

# Navigate to Edit Student 3 (Fatou Diallo) directly (IDOR check)
csrf2 = get_csrf('http://localhost:5000/eleves/3/modifier')
print('Got CSRF for student edit:', csrf2 is not None)

try_idor = session.post('http://localhost:5000/eleves/3/modifier', data={
    'nom': 'Diallo', 
    'prenom': 'Fatou IDOR', 
    'niveau': 'Collège',
    'matieres': [3], # Assuming Anglais is id 3
    'csrf_token': csrf2
})
print('IDOR Modification HTTP Code (200/302 = Success/Redirect, 403 = Blocked):', try_idor.status_code)

res_verify = session.get('http://localhost:5000/eleves/3')
if 'Fatou IDOR' in res_verify.text:
    print('=> VULNERABILITY CONFIRMED: Edited student successfully despite no subject match.\n')
else:
    print('=> IDOR FAILED: Name not updated.\n')


print("--- TESTING INTERNAL SERVER ERROR (SQL Config) ---")
session2 = requests.Session()
def get_csrf2(url):
    res = session2.get(url)
    m = re.search(r'name="csrf_token" value="(.*?)"', res.text)
    return m.group(1) if m else None

csrf3 = get_csrf2('http://localhost:5000/auth/login')
session2.post('http://localhost:5000/auth/login', data={
    'username': 'admin', 'password': 'admin', 'csrf_token': csrf3
}) 

csrf4 = get_csrf2('http://localhost:5000/notes/en-attente')
# Crash test
crash_test = session2.post('http://localhost:5000/notes/adjoints/1/toggle-auto', data={'csrf_token': csrf4})
print('SQL Crash Test HTTP Code:', crash_test.status_code)
if crash_test.status_code == 500:
    print("=> CRASH CONFIRMED: 500 Internal Server Error returned due to missing 'id' column.")
