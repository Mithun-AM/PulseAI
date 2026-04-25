import socket
import os
from dotenv import load_dotenv

load_dotenv()

url = os.getenv('SUPABASE_URL', '')
if not url:
    print("Error: SUPABASE_URL not found in .env")
    exit(1)

# Strip protocol for ping/socket test
host = url.replace('https://', '').replace('http://', '').split('/')[0]

print(f"Testing connectivity to: {host}")
try:
    addr = socket.gethostbyname(host)
    print(f"DNS Success: {host} resolved to {addr}")
except socket.gaierror as e:
    print(f"DNS Failure: Could not resolve {host}. Error: {e}")
except Exception as e:
    print(f"General Error: {e}")
