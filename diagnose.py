
import os
import requests
from dotenv import load_dotenv

load_dotenv()

TOKEN=TOKEN = "EAAXwe2eqKz0BTEVAuBVS0jF4tHcSZA3SyBCDGN2iKBkMZBh8cZA0AogeJD5KMjAn9aEE8yfch8CZCwqtfyWZCCQrHrCkyuDPF0VASX145JYTp4H8RxFHRUgOGtju2ClokhBsdP6VYyOhvWxk2HwrcZB7YzlVvQUoRZCZAiBORYNtF9XBONZBUiwGHqnwQCSWBX3H4hgZDZD"
AD_ACCOUNT_ID = "act_1649184795618582"
API_VERSION = os.getenv("META_API_VERSION", "v27.0")

BASE_URL = f"https://graph.facebook.com/{API_VERSION}"

def test_endpoint(label, endpoint, params=None):
    print(f"\n{'=' * 60}")
    print(f"TEST: {label}")
    print("=" * 60)

    params = params or {}
    params["access_token"] = TOKEN

    try:
        response = requests.get(
            f"{BASE_URL}/{endpoint}",
            params=params,
            timeout=30
        )

        print("HTTP Status:", response.status_code)
        print("Response:")

        try:
            print(response.json())
        except ValueError:
            print(response.text)

    except requests.RequestException as e:
        print("Request failed:", e)


if not TOKEN:
    raise SystemExit("META_ACCESS_TOKEN missing in .env")

# Test 1: Token identity
test_endpoint(
    "Token / System User",
    "me",
    {"fields": "id,name"}
)

# Test 2: Accessible ad accounts
test_endpoint(
    "List accessible Ad Accounts",
    "me/adaccounts",
    {"fields": "id,name,account_status"}
)

# Test 3: Direct access to your ad account
if AD_ACCOUNT_ID:
    account_id = AD_ACCOUNT_ID.replace("act_", "")

    test_endpoint(
        "Specific Ad Account",
        f"act_{account_id}",
        {"fields": "id,name,account_status"}
    )
else:
    print("\nMETA_AD_ACCOUNT_ID not configured. Skipping account test.")
